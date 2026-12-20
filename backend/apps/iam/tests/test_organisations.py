"""W1.1: organisations, role kinds, delegation inside an organisation, header data."""

import importlib
import uuid
from io import StringIO

import pytest
from django.apps import apps as django_apps
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.iam import scoping
from apps.iam.enums import ScopeType
from apps.iam.models import (
    LoginEvent,
    Organisation,
    Role,
    User,
    UserRole,
    organisation_of_kind,
    role_fits,
)
from apps.iam.registry import DEFAULT_ROLES
from apps.iam.services import offices as office_svc
from apps.iam.services import organisations as org_svc
from apps.iam.services import profiles as profile_svc
from apps.iam.services import roles as role_svc
from apps.iam.services import users as user_svc
from apps.iam.services._common import AssignmentInput
from apps.iam.testing import organisation_for_role

pytestmark = pytest.mark.django_db
U, R, ORG = "/api/v1/iam/users/", "/api/v1/iam/roles/", "/api/v1/iam/organisations/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def rid(code):
    return Role.objects.get(code=code).pk


def maker(code):
    org, _ = Organisation.objects.get_or_create(
        code=code, defaults={"kind": "MANUFACTURER", "name_bn": code, "name_en": code}
    )
    return org


def staff(django_user_model, email, org, *roles):
    user = django_user_model.objects.create_user(email, None, user_type="STAFF", organisation=org)
    for code in roles:
        UserRole.objects.create(user=user, role=Role.objects.get(code=code))
    return user


@pytest.fixture
def world(make_actor, django_user_model, kc):
    dscc, police = organisation_of_kind("DSCC"), organisation_of_kind("POLICE")
    return {
        "super": make_actor("super_admin"),
        "dscc_admin": make_actor("dscc_admin"),
        "police_admin": make_actor("police_admin"),
        "mfr_a": make_actor("manufacturer_admin", organisation=maker("MFR-A")),
        "mfr_b": make_actor("manufacturer_admin", organisation=maker("MFR-B")),
        "dscc_user": staff(django_user_model, "d1@dscc.local", dscc, "data_entry_operator"),
        "police_user": staff(django_user_model, "p1@dscc.local", police, "police_inspector"),
    }


# ------------------------------------------------------------------ roles and kinds


def test_default_roles_carry_their_kind_and_the_admins_are_flagged(rbac):
    for d in DEFAULT_ROLES:
        row = Role.objects.get(code=d.code)
        assert (row.organisation_kind, row.is_org_admin) == (d.kind, d.is_org_admin)
    assert Role.objects.get(code="super_admin").organisation_kind == "SYSTEM"
    assert {r.code for r in Role.objects.filter(is_org_admin=True)} == {
        "dscc_admin",
        "police_admin",
        "manufacturer_admin",
    }
    for old in ("reviewer", "approver", "operator", "inspector", "admin", "police"):
        assert not Role.objects.filter(code=old).exists()  # Revision R codes are gone


def test_role_fits_rule():
    assert role_fits("DSCC", "DSCC") and role_fits("SYSTEM", "DSCC")
    assert not role_fits("SYSTEM", "POLICE") and not role_fits("POLICE", "DSCC")
    assert not role_fits("DSCC", "CITIZEN") and not role_fits("MANUFACTURER", "POLICE")


@pytest.mark.parametrize("org_kind", ["DSCC", "POLICE", "MANUFACTURER", "CITIZEN"])
@pytest.mark.parametrize(
    "role_code",
    ["dscc_admin", "cro", "police_inspector", "police_admin", "manufacturer_user", "super_admin"],
)
def test_the_database_grants_a_role_only_to_its_kind(rbac, django_user_model, org_kind, role_code):
    org = maker("MFR-X") if org_kind == "MANUFACTURER" else organisation_of_kind(org_kind)
    user = django_user_model.objects.create_user(
        f"{org_kind}.{role_code}@x.local", None, user_type="STAFF", organisation=org
    )
    role = Role.objects.get(code=role_code)
    if role_fits(role.organisation_kind, org_kind):
        UserRole.objects.create(user=user, role=role)
    else:
        with pytest.raises(IntegrityError), transaction.atomic():
            UserRole.objects.create(user=user, role=role)


def test_moving_a_user_or_changing_a_role_kind_under_live_assignments_is_refused(
    world, django_user_model
):
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=world["police_user"].pk).update(
            organisation=organisation_of_kind("DSCC")
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        Role.objects.filter(code="police_inspector").update(organisation_kind="DSCC")


def test_every_user_has_an_organisation(django_user_model):
    staff_user = django_user_model.objects.create_user("s@x.local", None, user_type="STAFF")
    citizen = django_user_model.objects.create_user("c@x.local", None, user_type="CITIZEN")
    assert staff_user.organisation.kind == "DSCC" and citizen.organisation.kind == "CITIZEN"
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=staff_user.pk).update(organisation=None)


# ------------------------------------------------------------------ delegation (services)


def create(actor, **kw):
    kw.setdefault("email", "new.person@example.com")
    kw.setdefault("full_name_bn", "নতুন")
    return user_svc.create_staff_user(actor=actor, **kw)


def test_a_police_admin_creates_police_users_only(world):
    police = organisation_of_kind("POLICE")
    result = create(world["police_admin"], roles=[AssignmentInput(rid("police_inspector"))])
    assert result.user.organisation == police
    assert result.user.role_assignments.get().role.code == "police_inspector"
    with pytest.raises(BusinessRuleError) as e:  # a DSCC user: refused (403)
        create(
            world["police_admin"],
            email="x@example.com",
            organisation_id=organisation_of_kind("DSCC").pk,
        )
    assert e.value.code == "ORG_FORBIDDEN" and e.value.status_code == 403
    with pytest.raises(BusinessRuleError) as e:  # a DSCC role for a police user
        create(world["police_admin"], email="y@example.com", roles=[AssignmentInput(rid("cro"))])
    assert e.value.code in {"ORG_FORBIDDEN", "ROLE_KIND_MISMATCH"}


def test_a_dscc_role_cannot_be_given_to_a_police_user_even_by_the_super_admin(world, kc):
    with pytest.raises(BusinessRuleError) as e:
        create(
            world["super"],
            organisation_id=organisation_of_kind("POLICE").pk,
            roles=[AssignmentInput(rid("cro"))],
        )
    assert e.value.code == "ROLE_KIND_MISMATCH"
    with pytest.raises(BusinessRuleError) as e:
        user_svc.add_assignment(
            actor=world["super"], user=world["police_user"], item=AssignmentInput(rid("cro"))
        )
    assert e.value.code == "ROLE_KIND_MISMATCH"


def test_the_super_admin_creates_users_in_any_organisation(world):
    for org in (organisation_of_kind("DSCC"), organisation_of_kind("POLICE"), maker("MFR-A")):
        created = create(
            world["super"], email=f"{org.code.lower()}@example.com", organisation_id=org.pk
        )
        assert created.user.organisation == org


def test_a_manufacturer_admin_stays_inside_its_own_manufacturer(world, django_user_model):
    mine = staff(django_user_model, "m1@x.local", maker("MFR-A"), "manufacturer_user")
    theirs = staff(django_user_model, "m2@x.local", maker("MFR-B"), "manufacturer_user")
    me = world["mfr_a"]
    user_svc.update_user(actor=me, user=mine, changes={"rank_en": "Engineer"})
    mine.refresh_from_db()
    assert mine.rank_en == "Engineer"
    for call in (
        lambda: user_svc.update_user(actor=me, user=theirs, changes={"phone": "1"}),
        lambda: user_svc.set_active(actor=me, user=theirs, active=False, reason="x"),
        lambda: user_svc.add_assignment(
            actor=me, user=theirs, item=AssignmentInput(rid("manufacturer_user"))
        ),
        lambda: create(me, email="z@example.com", organisation_id=maker("MFR-B").pk),
    ):
        with pytest.raises(BusinessRuleError) as e:
            call()
        assert e.value.code == "ORG_FORBIDDEN"


def test_org_admins_cannot_touch_other_organisations_users(world):
    for admin, target in (
        (world["police_admin"], world["dscc_user"]),
        (world["dscc_admin"], world["police_user"]),
    ):
        with pytest.raises(BusinessRuleError) as e:
            user_svc.update_user(actor=admin, user=target, changes={"phone": "0"})
        assert e.value.code == "ORG_FORBIDDEN"


# ------------------------------------------------------------------ delegation (API)


def test_user_lists_are_limited_to_the_own_organisation_and_foreign_ones_are_404(world):
    police_list = api(world["police_admin"]).get(U).json()
    emails = {u["email"] for u in police_list["results"]}
    assert world["police_user"].email in emails and world["dscc_user"].email not in emails
    foreign = f"{U}{world['dscc_user'].pk}/"
    assert api(world["police_admin"]).get(foreign).status_code == 404
    assert (
        api(world["police_admin"]).patch(foreign, {"phone": "1"}, format="json").status_code == 404
    )
    assert api(world["police_admin"]).get(f"{foreign}roles/").status_code == 404
    body = {"role_id": str(rid("police_inspector"))}
    assert (
        api(world["police_admin"]).post(f"{foreign}roles/", body, format="json").status_code == 404
    )
    dscc_list = api(world["dscc_admin"]).get(U).json()
    assert world["police_user"].email not in {u["email"] for u in dscc_list["results"]}
    everyone = api(world["super"]).get(U).json()
    assert {world["police_user"].email, world["dscc_user"].email} <= {
        u["email"] for u in everyone["results"]
    }


def test_creating_through_the_api_defaults_to_the_own_organisation(world):
    resp = api(world["police_admin"]).post(
        U,
        {
            "email": "api.police@example.com",
            "full_name_bn": "পুলিশ",
            "rank_bn": "ইন্সপেক্টর",
            "rank_en": "Inspector",
            "roles": [{"role_id": str(rid("police_countersigner"))}],
        },
        format="json",
    )
    assert resp.status_code == 201, resp.json()
    body = resp.json()
    assert body["organisation"]["code"] == "POLICE" and body["rank_en"] == "Inspector"
    refused = api(world["police_admin"]).post(
        U,
        {
            "email": "api.dscc@example.com",
            "full_name_bn": "ক",
            "organisation_id": str(organisation_of_kind("DSCC").pk),
        },
        format="json",
    )
    assert refused.status_code == 403 and refused.json()["code"] == "ORG_FORBIDDEN"


def test_role_lists_and_edits_are_limited_to_the_organisation_kind(world):
    codes = {r["code"] for r in api(world["police_admin"]).get(R).json()}
    assert "police_inspector" in codes and "cro" not in codes and "super_admin" not in codes
    dscc_codes = {r["code"] for r in api(world["dscc_admin"]).get(R).json()}
    assert "cro" in dscc_codes and "police_inspector" not in dscc_codes
    assert "super_admin" not in dscc_codes  # the system role is the super admin's alone
    cro = Role.objects.get(code="cro")
    resp = api(world["police_admin"]).patch(f"{R}{cro.pk}/", {"rank": 5}, format="json")
    assert resp.status_code == 404
    perms = api(world["police_admin"]).put(
        f"{R}{cro.pk}/permissions/", {"codes": ["page.dashboard"]}, format="json"
    )
    assert perms.status_code == 404


def test_a_custom_role_belongs_to_the_creators_kind_and_respects_the_ceiling(world):
    ok = api(world["police_admin"]).post(
        R,
        {
            "code": "police_desk",
            "name_bn": "ডেস্ক",
            "name_en": "Desk",
            "permissions": ["page.dashboard"],
        },
        format="json",
    )
    assert ok.status_code == 201, ok.json()
    assert ok.json()["organisation_kind"] == "POLICE"
    too_much = api(world["police_admin"]).post(
        R,
        {
            "code": "police_greedy",
            "name_bn": "ক",
            "name_en": "x",
            "permissions": ["settings.fees_manage"],
        },
        format="json",
    )
    assert too_much.status_code == 422 and too_much.json()["code"] == "PERMISSION_CEILING"
    spoof = api(world["police_admin"]).post(
        R,
        {"code": "police_spoof", "name_bn": "ক", "name_en": "x", "organisation_kind": "DSCC"},
        format="json",
    )
    assert spoof.status_code == 403
    sup = api(world["super"]).post(
        R,
        {"code": "dscc_extra", "name_bn": "ক", "name_en": "x", "organisation_kind": "POLICE"},
        format="json",
    )
    assert sup.status_code == 201 and sup.json()["organisation_kind"] == "POLICE"


def test_organisations_api(world):
    own = api(world["police_admin"]).get(ORG).json()
    assert [o["code"] for o in own] == ["POLICE"]
    allorgs = {o["code"] for o in api(world["super"]).get(ORG).json()}
    assert {"DSCC", "POLICE", "MFR-A", "MFR-B"} <= allorgs
    make = api(world["super"]).post(
        ORG,
        {"code": "MFR-NEW", "kind": "MANUFACTURER", "name_bn": "নতুন", "name_en": "New Co"},
        format="json",
    )
    assert make.status_code == 201
    not_super = api(world["dscc_admin"]).post(
        ORG,
        {"code": "MFR-ZZ", "kind": "MANUFACTURER", "name_bn": "ক", "name_en": "Z"},
        format="json",
    )
    assert not_super.status_code == 403  # holds org.manage but is not the super admin
    single = api(world["super"]).post(
        ORG, {"code": "POLICE-2", "kind": "POLICE", "name_bn": "ক", "name_en": "P2"}, format="json"
    )
    assert single.status_code == 409 and single.json()["code"] == "ORG_KIND_FIXED"
    police = organisation_of_kind("POLICE")
    off = org_svc.update_organisation
    with pytest.raises(ConflictError):
        off(actor=world["super"], organisation=police, changes={"is_active": False})
    assert AuditLog.objects.filter(entity="iam.organisation", action="CREATE").exists()


def test_staff_profile_routes_are_organisation_scoped(world):
    """Review finding: profile, signature, photo and postings of another organisation are 404."""
    foreign = world["dscc_user"]
    c = api(world["police_admin"])
    base = f"{U}{foreign.pk}/"
    ref = {"file_id": str(uuid.uuid4())}
    assert c.get(f"{base}profile/").status_code == 404
    # a police admin lacks staff.manage_profiles, so writes stop at the permission (403)
    assert c.patch(f"{base}profile/", {"blood_group": "A+"}, format="json").status_code == 403
    assert c.put(f"{base}profile/signature/", ref, format="json").status_code == 403
    assert c.delete(f"{base}profile/signature/").status_code == 403
    assert c.put(f"{base}profile/photo/", ref, format="json").status_code == 403
    assert c.get(f"{base}postings/").status_code in (404, 405)
    # the DSCC administrator holds every permission but may not edit a police user's profile
    police = f"{U}{world['police_user'].pk}/profile/"
    assert api(world["dscc_admin"]).get(police).status_code == 404
    patch = api(world["dscc_admin"]).patch(police, {"blood_group": "A+"}, format="json")
    assert patch.status_code == 404
    assert api(world["super"]).get(police).status_code == 200
    assert api(world["police_admin"]).get(police).status_code == 200
    with pytest.raises(BusinessRuleError) as e:  # and the service refuses on its own
        profile_svc.update_profile(
            actor=world["dscc_admin"], user=world["police_user"], changes={"blood_group": "B+"}
        )
    assert e.value.code == "ORG_FORBIDDEN"


def test_login_events_are_limited_to_the_own_organisation(world):
    from django.utils import timezone

    from apps.iam.models import LoginEvent

    for user in (world["dscc_user"], world["police_user"]):
        LoginEvent.objects.create(user=user, at=timezone.now(), result="SUCCESS", source="API")
    LoginEvent.objects.create(user=None, at=timezone.now(), result="FAILURE", source="API")
    url = "/api/v1/iam/login-events/"
    seen = lambda who: {  # noqa: E731
        (e["user"] or {}).get("email") for e in api(world[who]).get(url).json()["results"]
    }
    # the super admin holds audit.view too; a DSCC admin never sees police users' logins
    assert world["police_user"].email in seen("super") and None in seen("super")
    assert world["police_user"].email not in seen("dscc_admin")
    assert None not in seen("dscc_admin") and world["dscc_user"].email in seen("dscc_admin")


def test_acting_on_users_needs_org_user_manage_and_manufacturer_roles_are_the_super_admins(
    world, grant, django_user_model
):
    clerk = django_user_model.objects.create_user("clerk@x.local", None, user_type="STAFF")
    grant(clerk, "page.users", "user.manage")  # user.manage alone is not delegation
    with pytest.raises(BusinessRuleError) as e:
        user_svc.update_user(actor=clerk, user=world["dscc_user"], changes={"phone": "1"})
    assert e.value.code == "ORG_FORBIDDEN"
    grant(clerk, "org.user_manage")
    user_svc.update_user(actor=clerk, user=world["dscc_user"], changes={"phone": "1"})
    # a manufacturer admin cannot create or edit the shared manufacturer roles
    mine = api(world["mfr_a"])
    created = mine.post(R, {"code": "mfr_custom", "name_bn": "ক", "name_en": "x"}, format="json")
    assert created.status_code == 403
    shared = Role.objects.get(code="manufacturer_user")
    assert mine.patch(f"{R}{shared.pk}/", {"rank": 99}, format="json").status_code == 403
    assert mine.put(f"{R}{shared.pk}/permissions/", {"codes": []}, format="json").status_code == 403


# ------------------------------------------------------------------ header data and scopes


def test_me_returns_the_header_data(world, django_user_model):
    user = staff(
        django_user_model, "head@x.local", organisation_of_kind("POLICE"), "police_inspector"
    )
    user.rank_bn, user.rank_en = "ইন্সপেক্টর", "Inspector"
    user.designation_en = "Traffic inspector"
    user.save()
    body = api(user).get("/api/v1/iam/me/").json()
    assert body["organisation"]["code"] == "POLICE" and body["organisation"]["kind"] == "POLICE"
    assert body["organisation"]["logo_url"] is None
    assert body["rank_en"] == "Inspector" and body["designation_en"] == "Traffic inspector"
    assert [r["code"] for r in body["roles"]] == ["police_inspector"]
    assert body["unit"] is None


def test_scope_types_for_manufacturers_and_police_divisions(world):
    a, b = maker("MFR-A"), maker("MFR-B")
    assert scoping.validate_ids(ScopeType.MANUFACTURER, [a.pk, b.pk])
    assert not scoping.validate_ids(ScopeType.MANUFACTURER, [uuid.uuid4()])
    assert not scoping.validate_ids(ScopeType.MANUFACTURER, [organisation_of_kind("POLICE").pk])
    # no police division table yet (W6.1): fail closed
    assert not scoping.validate_ids(ScopeType.POLICE_DIVISION, [uuid.uuid4()])


def test_the_organisation_filter_of_scoped_querysets(world):
    qs = User.objects.filter(user_type="STAFF")
    own = scoping.organisation_queryset(qs, world["police_admin"], "organisation_id")
    assert {u.organisation.kind for u in own} == {"POLICE"}
    assert (
        scoping.organisation_queryset(qs, world["super"], "organisation_id").count() == qs.count()
    )
    dscc_sees = scoping.organisation_queryset(qs, world["dscc_admin"], "organisation_id")
    assert dscc_sees.count() == qs.count()  # DSCC oversees every organisation's data


# ------------------------------------------------------------------ audit coverage walker

WRITE_SERVICES = {
    user_svc: {
        "create_staff_user",
        "create_company_admin",  # X5.2: the first login of a licensed company
        "update_user",
        "set_active",
        "reset_password",
        "resend_setup",
        "add_assignment",
        "update_assignment",
        "remove_assignment",
    },
    role_svc: {"create_role", "update_role", "delete_role", "set_role_permissions"},
    org_svc: {"create_organisation", "update_organisation", "create_manufacturer_organisation"},
    office_svc: {"create_office", "update_office"},
    # photo and signature need uploaded files: covered by test_staff_profile.py
    profile_svc: {
        "update_profile",
        "add_posting",
        "set_photo",
        "set_signature",
        "clear_signature",
    },
}


def test_every_admin_write_service_is_covered_by_the_walker():
    """A new public function in an admin service module must be added to the walker below (and so
    to its audit check), or be a pure read."""
    reads = {"role_permission_codes", "assert_not_last_holder"}
    for module, covered in WRITE_SERVICES.items():
        public = {
            n
            for n, f in vars(module).items()
            if callable(f)
            and not n.startswith("_")
            and getattr(f, "__module__", "") == module.__name__
            and "actor" in getattr(getattr(f, "__code__", None), "co_varnames", ())
        }
        assert public - covered - reads == set(), (module.__name__, public - covered)


def test_every_admin_write_leaves_an_audit_row(world, django_user_model, kc):
    sup = world["super"]

    def count():
        return AuditLog.objects.count()

    steps = []
    made = {}

    def new_user():
        made["u"] = create(sup, email="walk@example.com").user

    steps.append(new_user)
    steps.append(lambda: user_svc.update_user(actor=sup, user=made["u"], changes={"phone": "7"}))
    steps.append(
        lambda: user_svc.set_active(actor=sup, user=made["u"], active=False, reason="walk")
    )
    steps.append(lambda: user_svc.set_active(actor=sup, user=made["u"], active=True))
    steps.append(lambda: user_svc.reset_password(actor=sup, user=made["u"]))
    steps.append(lambda: user_svc.resend_setup(actor=sup, user=made["u"]))

    def add():
        made["a"] = user_svc.add_assignment(
            actor=sup, user=made["u"], item=AssignmentInput(rid("cro"))
        )

    steps.append(add)
    steps.append(
        lambda: user_svc.update_assignment(
            actor=sup, assignment=made["a"], changes={"valid_to": None}
        )
    )
    steps.append(lambda: user_svc.remove_assignment(actor=sup, assignment=made["a"]))

    def role():
        made["r"] = role_svc.create_role(actor=sup, code="walk_role", name_bn="ক", name_en="w")

    steps.append(role)
    steps.append(lambda: role_svc.update_role(actor=sup, role=made["r"], changes={"rank": 3}))
    steps.append(
        lambda: role_svc.set_role_permissions(actor=sup, role=made["r"], codes=["page.dashboard"])
    )
    steps.append(lambda: role_svc.delete_role(actor=sup, role=made["r"]))

    def org():
        made["o"] = org_svc.create_organisation(
            actor=sup,
            data={"code": "MFR-WALK", "kind": "MANUFACTURER", "name_bn": "ক", "name_en": "w"},
        )

    steps.append(org)
    steps.append(
        lambda: org_svc.update_organisation(
            actor=sup, organisation=made["o"], changes={"name_en": "Walked"}
        )
    )
    steps.append(
        lambda: profile_svc.update_profile(actor=sup, user=made["u"], changes={"blood_group": "A+"})
    )

    def posting():
        from datetime import date

        office = office_svc.create_office(
            actor=sup,
            data={"code": "WALK-OFF", "name_bn": "ক", "name_en": "w", "office_type": "COUNTER"},
        )
        made["off"] = office
        profile_svc.add_posting(
            actor=sup, user=made["u"], office_id=office.pk, from_date=date(2026, 1, 1)
        )

    steps.append(posting)
    steps.append(
        lambda: office_svc.update_office(
            actor=sup, office=made["off"], changes={"name_en": "Walked office"}
        )
    )
    steps.append(
        lambda: user_svc.create_company_admin(
            actor=sup, organisation=made["o"], email="walk.co@example.com", full_name="Walk Co"
        )
    )
    for step in steps:
        before = count()
        step()
        assert count() > before, step


# ------------------------------------------------------------------ super admin from .env


def test_seed_super_admin_creates_and_updates_without_printing_the_password(
    monkeypatch, kc, rbac, settings
):
    settings.DEMO_KEEP_PASSWORDS = False  # an install may set it in .env (X18 B-003)
    secret = "Sup3r-Secret-Pass!"
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "Boss@Example.com")
    monkeypatch.setenv("SUPER_ADMIN_PASSWORD", secret)
    out = StringIO()
    call_command("seed_super_admin", stdout=out)
    user = User.objects.get(email="boss@example.com")
    assert user.is_superuser and user.organisation is not None
    assert user.organisation.kind == "DSCC"
    assert user.role_assignments.get().role.code == "super_admin"
    _, _, kw = kc.call("create_user")
    # X10.4 (ADR-X97): the password is temporary and an existing account keeps its own
    assert kw["temporary_password"] == secret and kw["password"] is None
    assert kw["required_actions"] == ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]
    kc.existing["boss@example.com"] = {"id": "kc-existing"}
    out2 = StringIO()
    call_command("seed_super_admin", stdout=out2)
    assert "reset_password" not in kc.names()
    assert secret not in out.getvalue() + out2.getvalue()
    audit_text = " ".join(str(r.after) for r in AuditLog.objects.all())
    assert secret not in audit_text and user.role_assignments.count() == 1


def test_seed_super_admin_creates_nothing_without_settings_and_refuses_a_short_password(
    monkeypatch, kc, rbac
):
    monkeypatch.delenv("SUPER_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("SUPER_ADMIN_PASSWORD", raising=False)
    out = StringIO()
    call_command("seed_super_admin", stdout=out)
    # W-025: without a password nothing is created (Keycloak is not touched), but the designated
    # account would be repaired if it existed
    assert "missing" in out.getvalue() and not User.objects.filter(is_superuser=True).exists()
    monkeypatch.setenv("SUPER_ADMIN_EMAIL", "a@example.com")
    monkeypatch.setenv("SUPER_ADMIN_PASSWORD", "short")
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("seed_super_admin", stdout=StringIO())


# ------------------------------------------------------------------ the role mapping migration


def test_the_role_mapping_renames_roles_and_sorts_users_into_organisations(rbac, django_user_model):
    mig = importlib.import_module("apps.iam.migrations.0009_w11_role_mapping")
    new_codes = [v[0] for v in mig.ROLE_MAP.values()]
    Role.objects.filter(code__in=new_codes).delete()  # the seeds already hold the W roles
    old = {
        c: Role.objects.create(code=c, name_bn=c, name_en=c, rank=1)
        for c in ("reviewer", "inspector", "police", "admin")
    }
    dscc, police = organisation_of_kind("DSCC"), organisation_of_kind("POLICE")
    pure = django_user_model.objects.create_user("pure@x.local", None, organisation=dscc)
    mixed = django_user_model.objects.create_user("mixed@x.local", None, organisation=dscc)
    citizen = django_user_model.objects.create_user("cit@x.local", None, user_type="CITIZEN")
    for u, codes in ((pure, ["inspector", "police"]), (mixed, ["inspector", "reviewer"])):
        for c in codes:
            UserRole.objects.create(user=u, role=old[c])
    with connection.cursor() as cur:  # the data migration runs before the triggers exist
        cur.execute("SET LOCAL session_replication_role = replica")
    try:
        mig.forwards(django_apps, None)
    finally:
        with connection.cursor() as cur:
            cur.execute("SET LOCAL session_replication_role = DEFAULT")
    assert {r.code for r in Role.objects.filter(pk__in=[r.pk for r in old.values()])} == {
        "verification_officer",
        "police_inspector",
        "police_viewer",
        "dscc_admin",
    }
    assert Role.objects.get(code="police_inspector").organisation_kind == "POLICE"
    pure.refresh_from_db(), mixed.refresh_from_db(), citizen.refresh_from_db()
    assert pure.organisation == police and citizen.organisation.kind == "CITIZEN"
    assert mixed.organisation == dscc
    assert [a.role.code for a in mixed.role_assignments.all()] == ["verification_officer"]


def test_organisation_for_role_helper(rbac):
    assert organisation_for_role("police_viewer").kind == "POLICE"
    assert organisation_for_role("super_admin").kind == "DSCC"
    assert organisation_for_role("manufacturer_user").kind == "MANUFACTURER"


def test_granting_a_role_applies_the_permission_ceiling_and_offices_are_dscc_only(world, kc):
    from apps.iam.models import Permission, RolePermission

    # a role a police admin may grant by kind but whose permissions it does not hold
    inspector = Role.objects.get(code="police_inspector")
    extra = Permission.objects.get(code="settings.fees_manage")
    RolePermission.objects.create(role=inspector, permission=extra)
    with pytest.raises(BusinessRuleError) as e:
        user_svc.add_assignment(
            actor=world["police_admin"],
            user=world["police_user"],
            item=AssignmentInput(inspector.pk),
        )
    assert e.value.code == "PERMISSION_CEILING"
    user_svc.add_assignment(  # the super admin holds everything
        actor=world["super"], user=world["police_user"], item=AssignmentInput(inspector.pk)
    )
    offices = "/api/v1/iam/offices/"
    assert api(world["police_admin"]).get(offices).json() == []
    assert api(world["mfr_a"]).get(offices).json() == []
    assert len(api(world["dscc_admin"]).get(offices).json()) >= 1


# ------------------------------------------------------------------ X3.4: committee accounts


def committee_user(world, actor_key: str, email: str, role: str = "committee_member"):
    return create(
        world[actor_key],
        email=email,
        organisation_id=organisation_of_kind("COMMITTEE").pk,
        roles=[AssignmentInput(rid(role))],
    ).user


@pytest.mark.parametrize("actor", ["super", "dscc_admin"])
def test_the_super_and_dscc_admins_create_committee_accounts_and_grant_the_roles(world, actor):
    user = committee_user(world, actor, f"{actor}.member@lged.example.com")
    assert user.organisation.kind == "COMMITTEE"
    admin = world[actor]
    user_svc.add_assignment(actor=admin, user=user, item=AssignmentInput(rid("committee_chair")))
    user_svc.update_user(actor=admin, user=user, changes={"rank_en": "Professor"})
    assert {a.role.code for a in user.role_assignments.all()} == {
        "committee_member",
        "committee_chair",
    }
    # a Committee account holds committee roles and nothing else
    with pytest.raises(BusinessRuleError) as e:
        user_svc.add_assignment(actor=admin, user=user, item=AssignmentInput(rid("cro")))
    assert e.value.code in {"ROLE_KIND_MISMATCH", "ORG_FORBIDDEN"}
    # and a DSCC user may be given a committee seat
    user_svc.add_assignment(
        actor=admin, user=world["dscc_user"], item=AssignmentInput(rid("committee_member"))
    )


def test_nobody_else_manages_committee_accounts(world):
    user = committee_user(world, "super", "member@buet.example.com")
    police_admin = world["police_admin"]
    for call in (
        lambda: committee_user(world, "police_admin", "x@example.com"),
        lambda: user_svc.update_user(actor=police_admin, user=user, changes={"phone": "1"}),
        lambda: user_svc.update_user(actor=world["mfr_a"], user=user, changes={"phone": "1"}),
        # a DSCC user without the right to manage users
        lambda: user_svc.update_user(actor=world["dscc_user"], user=user, changes={"phone": "1"}),
    ):
        with pytest.raises(BusinessRuleError) as e:
            call()
        assert e.value.code == "ORG_FORBIDDEN"
    assert api(police_admin).get(f"{U}{user.pk}/").status_code == 404


def test_the_dscc_admin_sees_committee_accounts_and_roles_but_edits_no_committee_role(world):
    user = committee_user(world, "super", "member@dc.example.com")
    c = api(world["dscc_admin"])
    listed = {u["email"] for u in c.get(U).json()["results"]}
    assert user.email in listed and world["police_user"].email not in listed
    assert c.get(f"{U}{user.pk}/roles/").status_code == 200
    orgs = c.get("/api/v1/iam/organisations/").json()
    assert {o["kind"] for o in orgs} == {"DSCC", "COMMITTEE"}
    committee = next(o for o in orgs if o["kind"] == "COMMITTEE")
    renamed = c.patch(
        f"/api/v1/iam/organisations/{committee['id']}/", {"name_en": "X"}, format="json"
    )
    assert renamed.status_code == 403
    codes = {r["code"] for r in c.get(R).json()}
    assert {"committee_member", "committee_chair", "cro"} <= codes
    assert "police_inspector" not in codes and "super_admin" not in codes
    member = Role.objects.get(code="committee_member")
    assert c.get(f"{R}{member.pk}/permissions/").status_code == 200
    assert c.patch(f"{R}{member.pk}/", {"rank": 5}, format="json").status_code == 403
    put = c.put(f"{R}{member.pk}/permissions/", {"codes": ["page.audit"]}, format="json")
    assert put.status_code == 403
    police = api(world["police_admin"])
    assert "committee_member" not in {r["code"] for r in police.get(R).json()}
    assert {o["kind"] for o in police.get("/api/v1/iam/organisations/").json()} == {"POLICE"}


# ------------------------------------------------------------------ X3.4 independent review


def test_the_dscc_admin_handles_the_whole_committee_account(world, kc):
    user = committee_user(world, "super", "whole@lged.example.com")
    c = api(world["dscc_admin"])
    assert c.get(f"{U}{user.pk}/profile/").status_code == 200
    changed = c.patch(f"{U}{user.pk}/profile/", {"rank_en": "Professor"}, format="json")
    assert changed.status_code == 200, changed.content
    assert c.post(f"{U}{user.pk}/disable/", {"reason": "left"}, format="json").status_code == 200
    police = api(world["police_admin"])
    assert police.get(f"{U}{user.pk}/profile/").status_code == 404
    LoginEvent.objects.create(user=user, result="SUCCESS", at=timezone.now(), kc_event_id="x34")
    seen = c.get("/api/v1/iam/login-events/").json()["results"]
    assert str(user.pk) in {str(row["user"]["id"]) for row in seen if row["user"]}


def test_only_the_super_and_dscc_admins_give_change_or_end_a_committee_role(world):
    """A police user may hold a committee seat, but a police administrator handles no committee
    role, even one who sits on a committee and so holds the permissions."""
    seated = world["police_admin"]
    UserRole.objects.create(user=seated, role=Role.objects.get(code="committee_chair"))
    colleague = world["police_user"]
    with pytest.raises(BusinessRuleError) as e:
        user_svc.add_assignment(
            actor=seated, user=colleague, item=AssignmentInput(rid("committee_member"))
        )
    assert e.value.code == "ORG_FORBIDDEN"
    seat = user_svc.add_assignment(
        actor=world["super"], user=colleague, item=AssignmentInput(rid("committee_member"))
    )
    for call in (
        lambda: user_svc.update_assignment(
            actor=seated, assignment=seat, changes={"valid_to": None}
        ),
        lambda: user_svc.remove_assignment(actor=seated, assignment=seat),
    ):
        with pytest.raises(BusinessRuleError) as e:
            call()
        assert e.value.code == "ORG_FORBIDDEN"


def test_a_dscc_user_without_the_organisation_right_manages_no_committee_account(world, grant):
    user = committee_user(world, "super", "limited@buet.example.com")
    clerk = world["dscc_user"]
    grant(clerk, "page.users", "user.manage", "user.reset_password")
    for call in (
        lambda: user_svc.update_user(actor=clerk, user=user, changes={"phone": "1"}),
        lambda: user_svc.reset_password(actor=clerk, user=user),
        lambda: user_svc.set_active(actor=clerk, user=user, active=False, reason="x"),
    ):
        with pytest.raises(BusinessRuleError) as e:
            call()
        assert e.value.code == "ORG_FORBIDDEN"
