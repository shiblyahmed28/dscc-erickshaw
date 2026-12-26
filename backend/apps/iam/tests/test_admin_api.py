import uuid
from datetime import UTC, datetime

import pytest
from rest_framework.test import APIClient

from apps.iam.models import LoginEvent, Office, Role, User

pytestmark = pytest.mark.django_db
U, R, OFF = "/api/v1/iam/users/", "/api/v1/iam/roles/", "/api/v1/iam/offices/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def admin(make_actor, kc):
    return make_actor("dscc_admin")


def rid(code):
    return str(Role.objects.get(code=code).pk)


# ---------------------------------------------------------------- permissions matrix


@pytest.mark.parametrize(
    ("method", "path", "needs"),
    [
        ("get", U, "page.users"),
        ("post", U, "user.manage"),
        ("get", R, "page.roles"),
        ("post", R, "role.manage"),
        ("get", "/api/v1/iam/permissions/", "page.roles"),
        ("get", OFF, "page.settings"),
        ("post", OFF, "settings.geo_manage"),
        ("get", "/api/v1/iam/login-events/", "audit.view"),
    ],
)
def test_each_endpoint_needs_its_code(make_actor, grant, method, path, needs, kc):
    user = make_actor("data_entry_operator")  # holds none of them
    assert getattr(api(user), method)(path, {}, format="json").status_code == 403
    grant(user, needs)
    assert getattr(api(user), method)(path, {}, format="json").status_code != 403


def test_anonymous_and_citizen_are_refused(api_client, django_user_model, grant):
    assert api_client.get(U).status_code == 401
    citizen = django_user_model.objects.create_user("c@example.com")
    grant(citizen, "page.users")
    citizen.user_type = (
        "CITIZEN"  # W1.1: citizens cannot hold roles: turn a staff user into one in memory
    )
    assert api(citizen).get(U).status_code == 403


# ---------------------------------------------------------------- users


def test_create_user_returns_the_password_once_and_no_store(admin, kc):
    resp = api(admin).post(
        U,
        {
            "email": "clerk1@example.com",
            "full_name_bn": "কেরানি",
            "roles": [{"role_id": rid("data_entry_operator"), "scope_type": "ALL"}],
        },
        format="json",
    )
    assert resp.status_code == 201, resp.content
    body = resp.json()
    assert len(body["temporary_password"]) == 16
    assert resp["Cache-Control"] == "no-store"
    assert (
        body["roles"][0]["role"]["code"] == "data_entry_operator"
        and body["roles"][0]["status"] == "ACTIVE"
    )
    detail = api(admin).get(f"{U}{body['id']}/").json()
    assert "temporary_password" not in detail


def test_create_user_validation_and_conflicts(admin, kc):
    assert api(admin).post(U, {"email": "bad"}, format="json").status_code == 400
    ok = {"email": "x@example.com", "full_name_bn": "ক"}
    assert api(admin).post(U, ok, format="json").status_code == 201
    dup = api(admin).post(U, ok, format="json")
    assert dup.status_code == 409 and dup.json()["code"] == "USER_EMAIL_EXISTS"
    bad_scope = {
        "email": "y@example.com",
        "full_name_bn": "ক",
        "roles": [
            {"role_id": rid("data_entry_operator"), "scope_type": "OP_ZONE", "scope_ids": []}
        ],
    }
    resp = api(admin).post(U, bad_scope, format="json")
    assert resp.status_code == 422 and resp.json()["code"] == "SCOPE_INVALID"
    assert resp.json()["message_bn"] and resp.json()["message_en"]


def test_keycloak_down_is_a_503_envelope(admin, kc):
    kc.fail.add("find_user_by_email")
    resp = api(admin).post(U, {"email": "x@example.com", "full_name_bn": "ক"}, format="json")
    assert resp.status_code == 503 and resp.json()["type"] == "server"


def test_list_search_and_filters(admin, make_actor, kc):
    clerk = make_actor("data_entry_operator", full_name_en="Rahim Clerk")
    other = make_actor("officer")
    hq = Office.objects.get(code="HQ")
    clerk.posting_office = hq
    clerk.save()
    other.is_active = False
    other.save()
    get = lambda q: {u["email"] for u in api(admin).get(U + q).json()["results"]}  # noqa: E731
    assert clerk.email in get("") and other.email in get("")
    assert get("?search=rahim") == {clerk.email}
    assert get(f"?role={rid('officer')}") == {other.email}
    assert get(f"?office={hq.pk}") == {clerk.email}
    assert other.email not in get("?is_active=true") and get("?is_active=false") == {other.email}


def test_citizens_are_not_in_the_staff_list(admin, django_user_model):
    django_user_model.objects.create_user("cit@example.com", user_type="CITIZEN")
    emails = {u["email"] for u in api(admin).get(U).json()["results"]}
    assert "cit@example.com" not in emails


def test_update_enable_disable_reset_resend(admin, make_actor, kc):
    clerk = make_actor("data_entry_operator")
    c = api(admin)
    resp = c.patch(
        f"{U}{clerk.pk}/", {"job_role": "Clerk", "full_name_en": "Clerk One"}, format="json"
    )
    assert resp.status_code == 200 and resp.json()["job_role"] == "Clerk"
    assert (
        c.post(f"{U}{clerk.pk}/disable/", {}, format="json").status_code == 400
    )  # reason required
    off = c.post(f"{U}{clerk.pk}/disable/", {"reason": "left"}, format="json")
    assert off.status_code == 200 and off.json()["is_active"] is False
    on = c.post(f"{U}{clerk.pk}/enable/", {}, format="json")
    assert on.json()["is_active"] is True
    pw = c.post(f"{U}{clerk.pk}/reset-password/", {}, format="json")
    assert pw.status_code == 200 and len(pw.json()["temporary_password"]) == 16
    assert pw["Cache-Control"] == "no-store"
    link = c.post(f"{U}{clerk.pk}/reset-password/", {"mode": "email_link"}, format="json")
    assert link.json() == {"temporary_password": None}
    assert c.post(f"{U}{clerk.pk}/resend-setup/").status_code == 204


def test_reset_password_has_its_own_permission(make_actor, grant, kc):
    clerk = make_actor("data_entry_operator")
    helper = make_actor("data_entry_operator")
    grant(helper, "page.users", "user.manage", "org.user_manage")
    assert api(helper).post(f"{U}{clerk.pk}/reset-password/", {}, format="json").status_code == 403
    grant(helper, "user.reset_password")
    assert api(helper).post(f"{U}{clerk.pk}/reset-password/", {}, format="json").status_code == 200


def test_guard_rails_surface_as_409(admin, make_actor, kc):
    resp = api(admin).post(f"{U}{admin.pk}/disable/", {"reason": "oops"}, format="json")
    assert resp.status_code == 409 and resp.json()["code"] == "SELF_DISABLE"
    assert resp.json()["type"] == "conflict"


def test_unknown_user_is_404(admin):
    assert api(admin).get(f"{U}{uuid.uuid4()}/").status_code == 404


def test_user_roles_endpoints(admin, make_actor, kc):
    clerk = make_actor("data_entry_operator")
    c = api(admin)
    base = f"{U}{clerk.pk}/roles/"
    assert len(c.get(base).json()) == 1
    added = c.post(
        base,
        {
            "role_id": rid("officer"),
            "scope_type": "OFFICE",
            "scope_ids": [str(Office.objects.get(code="HQ").pk)],
        },
        format="json",
    )
    assert added.status_code == 201 and added.json()["scope_type"] == "OFFICE"
    one = f"{base}{added.json()['id']}/"
    patched = c.patch(one, {"valid_to": "2099-01-01"}, format="json")
    assert patched.status_code == 200 and patched.json()["valid_to"] == "2099-01-01"
    ended = c.delete(one)
    assert ended.status_code == 200 and ended.json()["status"] == "ENDED"
    assert len(c.get(base).json()) == 2  # history is kept
    assert c.patch(f"{base}{uuid.uuid4()}/", {}, format="json").status_code == 404
    assert c.get(f"{U}{uuid.uuid4()}/roles/").status_code == 404


# ---------------------------------------------------------------- roles & permissions


def test_role_list_has_counts_and_is_ordered_by_rank(admin, make_actor):
    make_actor("data_entry_operator")
    rows = api(admin).get(R).json()
    # a DSCC administrator sees the DSCC roles only (W1.1); the super admin sees every kind
    assert [r["code"] for r in rows][:2] == ["dscc_admin", "cro"]
    assert "super_admin" not in {r["code"] for r in rows}
    assert api(make_actor("super_admin")).get(R).json()[0]["code"] == "super_admin"
    operator = next(r for r in rows if r["code"] == "data_entry_operator")
    assert (
        operator["user_count"] == 1 and operator["permission_count"] > 5 and operator["is_system"]
    )


def test_role_crud_and_matrix(admin, kc):
    c = api(admin)
    created = c.post(
        R,
        {
            "code": "zone_clerk",
            "name_bn": "জোন কেরানি",
            "name_en": "Zone clerk",
            "copy_from": rid("data_entry_operator"),
        },
        format="json",
    )
    assert created.status_code == 201, created.content
    role_id = created.json()["id"]
    assert created.json()["is_system"] is False and created.json()["permission_count"] > 5
    codes = c.get(f"{R}{role_id}/permissions/").json()["codes"]
    assert "payment.record_counter" in codes
    assert "page.approvals" not in codes  # added below
    new = sorted((set(codes) - {"payment.record_counter"}) | {"page.approvals"})
    put = c.put(f"{R}{role_id}/permissions/", {"codes": new}, format="json")
    assert put.status_code == 200
    assert put.json()["added"] == ["page.approvals"] and put.json()["removed"] == [
        "payment.record_counter"
    ]
    assert (
        c.put(f"{R}{role_id}/permissions/", {"codes": ["no.such"]}, format="json").json()["code"]
        == "PERMISSION_UNKNOWN"
    )
    assert c.patch(f"{R}{role_id}/", {"rank": 15}, format="json").json()["rank"] == 15
    assert c.delete(f"{R}{role_id}/").status_code == 204
    assert c.get(f"{R}{role_id}/").status_code == 404


def test_role_api_refusals(admin, kc, make_actor):
    c = api(admin)
    assert (
        c.post(
            R, {"code": "data_entry_operator", "name_bn": "ক", "name_en": "x"}, format="json"
        ).status_code
        == 409
    )
    assert (
        c.post(R, {"code": "BAD", "name_bn": "ক", "name_en": "x"}, format="json").status_code == 422
    )
    assert c.delete(f"{R}{rid('data_entry_operator')}/").status_code == 409
    # the super admin role is invisible to a DSCC administrator (404, W1.1); the super admin sees
    # that its permissions are locked (409)
    assert (
        c.put(f"{R}{rid('super_admin')}/permissions/", {"codes": []}, format="json").status_code
        == 404
    )
    assert (
        api(make_actor("super_admin"))
        .put(f"{R}{rid('super_admin')}/permissions/", {"codes": []}, format="json")
        .status_code
        == 409
    )
    assert c.get(f"/api/v1/iam/roles/{uuid.uuid4()}/permissions/").status_code == 404


def test_permission_catalogue(admin):
    body = api(admin).get("/api/v1/iam/permissions/").json()
    # X1.3: + case.view, registration.suspend_for_case; X2.1: - person.view_full_nid,
    # person.view_mobile (the only FIELD permissions, ADR-X01); X2.5: + settings.dscc.city;
    # X2.6: + settings.dscc.nid_limits; X3.1: + page.licences, licence.suspend,
    # licence.reinstate, licence.cancel; X3.3: + page.appointments, appointment.schedule,
    # appointment.manage_places, page.checklists, checklist.fill, checklist.manage_templates;
    # X3.4: + page.committee, committee.vote, committee.decide, committee.secretary,
    # committee.manage; X4.1: - case.action_suspend, case.action_fine (never enforced);
    # X4.2: + accident.manage; X5.2: + manufacturer.issue_licence; X6.1: + settings.dscc.driving;
    # X8.2: + notification.sms_log_view (the SMS log);
    # X9.1 H.4 (4): + settings.dscc.chassis, settings.dscc.refund (the two settings groups that
    # moved to the module that uses them)
    # 153 + the eight citizen-account permissions of X9.3 (one page, seven actions)
    # + assistant.view_log of X10.5 (assistant.use already existed)
    # + tags.view, tags.manage_batches, tags.block, tags.verify of X13.1 and settings.dscc.tags
    # + tags.allocate and tags.install of X13.2 (the manufacturers' chassis chips)
    # + tags.plate_desk of X13.3 (the smart plate desk)
    # + tags.manage_readers, page.watch and watch.manage of X13.4 (UHF readers, watch list)
    # + card.reprint_defect of X17 (the super administrator re-prints a defective card)
    # + homepage.manage and homepage.publish of X10.8 (Homepage management)
    # + page.driving_exam (B-045: the examiner's page, apart from appointment.schedule)
    # + the eight of RD1.1 (ride.*) and settings.dscc.ride
    assert len(body) == 189 and {p["kind"] for p in body} == {"PAGE", "ACTION", "REPORT"}
    assert all(p["name_bn"] and p["name_en"] for p in body)


# ---------------------------------------------------------------- offices, login events


def test_offices_crud(admin):
    c = api(admin)
    assert len(c.get(OFF).json()) == 5
    made = c.post(
        OFF,
        {"code": "WARD-9", "name_bn": "ওয়ার্ড ৯", "name_en": "Ward 9", "office_type": "WARD"},
        format="json",
    )
    assert made.status_code == 201 and made.json()["is_sample"] is False
    pk = made.json()["id"]
    edited = c.patch(
        f"{OFF}{pk}/", {"phone": "0200000000", "is_active": False, "code": "IGNORED"}, format="json"
    )
    assert edited.json()["phone"] == "0200000000" and edited.json()["code"] == "WARD-9"
    assert (
        c.post(
            OFF,
            {"code": "WARD-9", "name_bn": "ক", "name_en": "x", "office_type": "WARD"},
            format="json",
        ).status_code
        == 400  # the unique-code check of the serializer answers first
    )
    assert (
        c.post(
            OFF,
            {"code": "bad code", "name_bn": "ক", "name_en": "x", "office_type": "WARD"},
            format="json",
        ).status_code
        == 422
    )
    assert (
        c.post(
            OFF,
            {"code": "X1", "name_bn": "ক", "name_en": "x", "office_type": "NOPE"},
            format="json",
        ).status_code
        == 400
    )


def test_login_events_list_and_filters(admin, make_actor):
    clerk = make_actor("data_entry_operator")
    LoginEvent.objects.create(
        user=clerk,
        at=datetime(2026, 11, 1, 5, tzinfo=UTC),
        result="SUCCESS",
        ip="10.0.0.1",
        kc_event_id="a",
    )
    LoginEvent.objects.create(
        user=None, at=datetime(2026, 11, 3, 5, tzinfo=UTC), result="FAILURE", kc_event_id="b"
    )
    from apps.iam.models import Permission

    assert Permission.objects.filter(code="audit.view").exists()
    # W1.1: a DSCC administrator sees the logins of DSCC users only; events of unknown users
    # (the FAILURE below) are the super admin's
    c = api(make_actor("super_admin"))
    get = lambda q: [e["result"] for e in c.get("/api/v1/iam/login-events/" + q).json()["results"]]  # noqa: E731
    assert get("") == ["FAILURE", "SUCCESS"]
    assert get("?result=SUCCESS") == ["SUCCESS"]
    assert get(f"?user={clerk.pk}") == ["SUCCESS"]
    assert get("?date_from=2026-11-02") == ["FAILURE"]
    assert get("?date_to=2026-11-02") == ["SUCCESS"]
    assert get(f"?email={clerk.email[:5]}") == ["SUCCESS"]
    first = c.get("/api/v1/iam/login-events/").json()["results"][1]
    assert first["user"]["email"] == clerk.email and first["ip"] == "10.0.0.1"


def test_users_who_can_open_the_user_list_can_read_offices_to_pick_one(make_actor, grant):
    clerk = make_actor("data_entry_operator")
    assert api(clerk).get(OFF).status_code == 403
    grant(clerk, "page.users")  # not page.settings
    assert api(clerk).get(OFF).status_code == 200
    assert api(clerk).post(OFF, {}, format="json").status_code == 403  # writes stay restricted


def test_scope_ids_must_exist_for_their_type(admin, make_actor, kc):
    clerk = make_actor("data_entry_operator")
    base = f"{U}{clerk.pk}/roles/"
    ghost = str(uuid.uuid4())
    for scope_type in ("OFFICE", "OP_ZONE", "WARD"):
        resp = api(admin).post(
            base,
            {"role_id": rid("officer"), "scope_type": scope_type, "scope_ids": [ghost]},
            format="json",
        )
        assert resp.status_code == 422 and resp.json()["code"] == "SCOPE_INVALID", scope_type
    hq, other = Office.objects.get(code="HQ"), Office.objects.get(code="ZONAL-1")
    ok = api(admin).post(
        base,
        {
            "role_id": rid("officer"),
            "scope_type": "OFFICE",
            "scope_ids": [str(hq.pk), str(other.pk)],
        },
        format="json",
    )
    assert ok.status_code == 201
    other.is_active = False
    other.save()  # an inactive office is no valid scope target any more
    again = api(admin).post(
        base,
        {"role_id": rid("officer"), "scope_type": "OFFICE", "scope_ids": [str(other.pk)]},
        format="json",
    )
    assert again.status_code == 422


def test_an_officers_phone_is_a_mobile_number_or_empty(admin, kc):
    """Messages go to it as SMS: "12345" was accepted and no SMS could arrive (B-138)."""
    body = {"email": "p@example.com", "full_name_bn": "ক", "phone": "12345"}
    resp = api(admin).post(U, body, format="json")
    assert resp.status_code == 400 and "phone" in resp.content.decode()
    made = api(admin).post(U, {**body, "phone": "০১৭১২৩৪৫৬৭৮"}, format="json")
    assert made.status_code == 201, made.content
    user = User.objects.get(email="p@example.com")
    assert user.phone == "01712345678"
    assert api(admin).patch(f"{U}{user.pk}/", {"phone": "1"}, format="json").status_code == 400
    assert api(admin).patch(f"{U}{user.pk}/", {"phone": ""}, format="json").status_code == 200
    user.refresh_from_db()
    assert user.phone == ""
