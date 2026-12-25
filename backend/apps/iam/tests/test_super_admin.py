"""ADR-W-025: the super administrator can do everything — DSCC, Police, Manufacturer, Citizen."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.exceptions import ConflictError
from apps.core.models import AuditLog
from apps.fleet import services as fleet_services
from apps.fleet.tests.chassis_helpers import components, licence_model
from apps.iam import selectors, super_admin
from apps.iam.models import Permission, Role, User, UserRole
from apps.iam.services import users as user_services

pytestmark = pytest.mark.django_db
EMAIL = "admin@dscc.local"
ME = "/api/v1/iam/me/"


@pytest.fixture(autouse=True)
def seeded(db):
    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)


@pytest.fixture
def root(django_user_model):
    user = django_user_model.objects.create_user(EMAIL, "pw-12345-test", user_type="STAFF")
    assert super_admin.ensure() == "repaired"
    user.refresh_from_db()
    return user


def api(user, **headers) -> APIClient:
    c = APIClient(**headers)
    c.force_authenticate(user)
    return c


# ------------------------------------------------------------------ the guarantee


def test_the_designated_account_is_repaired_after_it_was_limited(root, django_user_model):
    assert super_admin.designated_email() == EMAIL
    assert super_admin.ensure() == "ok"
    role = Role.objects.get(code="super_admin")
    # ended role, switched off, wrong organisation, narrowed scope: everything is put right
    root.is_active = False
    root.save()
    UserRole.objects.filter(user=root, role=role).update(
        valid_to=timezone.localdate() - timedelta(days=3),
        scope_type="OP_ZONE",
        scope_ids=["00000000-0000-0000-0000-000000000001"],
    )
    assert not selectors.is_super_admin(root)
    assert super_admin.ensure() == "repaired"
    root.refresh_from_db()
    assert root.is_active and selectors.is_super_admin(root)
    grant = UserRole.objects.get(user=root, role=role)
    assert grant.scope_type == "ALL" and grant.valid_to is None
    assert AuditLog.objects.filter(entity="iam.user", after__super_admin="repaired").exists()


def test_nothing_is_made_up_for_a_missing_account_or_a_citizen_with_that_address(
    django_user_model,
):
    assert super_admin.ensure() == "missing"
    django_user_model.objects.create_user(EMAIL, "pw-12345-test", user_type="CITIZEN")
    assert super_admin.ensure() == "missing"
    assert not UserRole.objects.filter(role__code="super_admin").exists()


def test_the_seed_repairs_the_database_even_without_a_password(root, monkeypatch):
    UserRole.objects.filter(user=root, role__code="super_admin").delete()
    monkeypatch.delenv("SUPER_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("SUPER_ADMIN_PASSWORD", raising=False)
    call_command("seed_super_admin", verbosity=0)
    assert selectors.is_super_admin(root)


@override_settings(SUPER_ADMIN_EMAIL="boss@dscc.local")
def test_the_designated_address_comes_from_the_settings(django_user_model):
    django_user_model.objects.create_user("boss@dscc.local", "pw-12345-test", user_type="STAFF")
    assert super_admin.ensure() == "repaired"
    assert selectors.is_super_admin(User.objects.get(email="boss@dscc.local"))


def test_the_designated_account_cannot_be_disabled_or_limited_from_the_api(root, django_user_model):
    other = django_user_model.objects.create_user(
        "second@dscc.local", "pw-12345-test", user_type="STAFF", organisation=root.organisation
    )
    UserRole.objects.create(user=other, role=Role.objects.get(code="super_admin"))
    grant = UserRole.objects.get(user=root, role__code="super_admin")
    with pytest.raises(ConflictError) as e:
        user_services.set_active(actor=other, user=root, active=False)
    assert e.value.code == "SUPER_ADMIN_PROTECTED"
    with pytest.raises(ConflictError) as e:
        user_services.remove_assignment(actor=other, assignment=grant)
    assert e.value.code == "SUPER_ADMIN_PROTECTED"
    with pytest.raises(ConflictError) as e:
        user_services.update_assignment(
            actor=other, assignment=grant, changes={"valid_to": timezone.localdate()}
        )
    assert e.value.code == "SUPER_ADMIN_PROTECTED"
    root.refresh_from_db()
    assert root.is_active and selectors.is_super_admin(root)
    # another super admin is not protected by this rule
    user_services.set_active(actor=root, user=other, active=False)


# ------------------------------------------------------------------ everything: DSCC and Police


def test_the_super_admin_holds_every_permission_at_every_scope(root):
    access = selectors.effective_access(root)
    active = set(Permission.objects.filter(is_active=True).values_list("code", flat=True))
    assert active and access.permissions == active
    assert all(access.scopes_for(code)[0].type == "ALL" for code in active)
    for code in ("form.mark_legacy_paid", "payment.record_dscc", "payment.record_police"):
        assert access.has(code)  # DSCC and Police alike
    assert api(root).get(ME).json()["is_super_admin"] is True


def test_the_super_admin_may_take_the_money_of_both_payees_and_act_on_police_tasks(root):
    from apps.finance import payees
    from apps.finance.enums import PayeeCode
    from apps.finance.models import Payee

    for code in (PayeeCode.DSCC, PayeeCode.GOB_TREASURY):
        payee = Payee.objects.filter(code=code).first()
        if payee is not None:
            assert payees.may_record(root, payee)
    from apps.workflow import engine

    assert engine.is_admin(root)  # decides every task of every step, police included


# ------------------------------------------------------------------ Manufacturer


def _maker():
    from apps.fleet import services as fleet_services

    return fleet_services.create_manufacturer(
        actor=None,
        code="ACME",
        name_bn="একমি",
        name_en="Acme Motors",
        licence_no="L-ACME",
        licence_valid_to=timezone.localdate() + timedelta(days=200),
        seats=(2, 4),
    )


def test_the_super_admin_acts_as_a_manufacturer_they_name_and_nobody_else_can(
    root, django_user_model
):
    maker = _maker()
    portal = "/api/v1/fleet/portal/"
    # no manufacturer named: the portal asks which one
    asked = api(root).get(portal + "models/")
    assert asked.status_code == 422 and asked.json()["code"] == "ACT_AS_MANUFACTURER_REQUIRED"
    bad = api(root, HTTP_X_ACT_AS_MANUFACTURER="00000000-0000-0000-0000-000000000000").get(
        portal + "models/"
    )
    assert bad.status_code == 422
    c = api(root, HTTP_X_ACT_AS_MANUFACTURER=str(maker.pk))
    assert c.get(portal + "me/").json()["code"] == "ACME"
    model = fleet_services.create_model(
        actor=root, manufacturer_id=maker.pk, passenger_capacity=4, model_name="Z1"
    )
    licence_model(root, maker, model)  # X5.4: a chassis counts against a model licence
    assert [m["model_name"] for m in c.get(portal + "models/").json()] == ["Z1"]
    # a write through the portal (X5.3: models are applied for, so a chassis is added)
    parts = components(root, "SA", model="Z1")
    added = c.post(
        portal + "chassis/",
        {
            "chassis_no": "SA-0001",
            "motor_no": "SA-M001",
            "model": "Z1",
            "controller_no": parts["controller_no"],
            "speedometer_no": parts["speedometer_no"],
            "battery": parts["battery"],
            "plate_photo": str(parts["plate_photo"]),
        },
        format="json",
    )
    assert added.status_code == 201, added.content
    # the change is audited as the super admin's
    row = AuditLog.objects.filter(entity="iam.act_as_manufacturer", actor_user=root).first()
    assert row is not None and row.entity_id == str(maker.pk)
    # a DSCC officer with the header is still refused
    staff = django_user_model.objects.create_user(
        "dscc.staff@dscc.local", "pw-12345-test", user_type="STAFF", organisation=root.organisation
    )
    UserRole.objects.create(user=staff, role=Role.objects.get(code="dscc_admin"))
    refused = api(staff, HTTP_X_ACT_AS_MANUFACTURER=str(maker.pk)).get(portal + "models/")
    assert refused.status_code == 403


def test_the_pickers_are_for_the_super_admin_only(root, django_user_model):
    _maker()
    admin = django_user_model.objects.create_user(
        "dscc.admin@dscc.local", "pw-12345-test", user_type="STAFF", organisation=root.organisation
    )
    UserRole.objects.create(user=admin, role=Role.objects.get(code="dscc_admin"))
    citizen = django_user_model.objects.create_user(
        "rahim@example.com", "pw-12345-test", user_type="CITIZEN", full_name_en="Rahim"
    )
    makers = api(root).get("/api/v1/iam/act-as/manufacturers/")
    assert makers.status_code == 200 and [m["code"] for m in makers.json()] == ["ACME"]
    found = api(root).get("/api/v1/iam/act-as/citizens/", {"q": "rahim"}).json()
    assert [r["id"] for r in found] == [str(citizen.pk)]
    assert found[0]["contact"] == "rahim@example.com"
    # an account made with a mobile only shows the mobile, not its made-up address (X11, I-61)
    django_user_model.objects.create_user(
        "m8801712345678@mobile.dscc.invalid",
        "pw-12345-test",
        user_type="CITIZEN",
        full_name_en="Karim",
        phone="+8801712345678",
    )
    found = api(root).get("/api/v1/iam/act-as/citizens/", {"q": "karim"}).json()
    assert [r["contact"] for r in found] == ["+8801712345678"]
    for path in ("manufacturers/", "citizens/"):
        assert api(admin).get("/api/v1/iam/act-as/" + path).status_code == 403
        assert api(citizen).get("/api/v1/iam/act-as/" + path).status_code == 403


# ------------------------------------------------------------------ Citizen (the real token path)


def test_the_super_admin_signs_in_on_the_citizen_portal_and_acts_as_a_citizen(
    jwks, make_token, auth_client, root, django_user_model, settings
):
    root.keycloak_sub = "root-sub"
    root.save()
    citizen = django_user_model.objects.create_user(
        "citizen@example.com", "pw-12345-test", user_type="CITIZEN", keycloak_sub="cit-sub"
    )
    token = make_token(azp="citizen-portal", sub="root-sub", email=EMAIL)
    # the citizen client accepts the super admin (any other staff account is refused)
    me = auth_client(token).get(ME)
    assert me.status_code == 200 and me.json()["user_type"] == "STAFF"
    # on /citizen/ without naming a citizen the request stays the super admin's: not a citizen
    plain = auth_client(token).get("/api/v1/citizen/me/")
    assert plain.status_code == 403
    # naming a citizen: the request runs as that citizen
    as_citizen = auth_client(token, HTTP_X_ACT_AS_CITIZEN=str(citizen.pk)).get(
        "/api/v1/citizen/me/"
    )
    assert as_citizen.status_code == 200 and as_citizen.json()["email"] == "citizen@example.com"
    assert AuditLog.objects.filter(entity="iam.act_as_citizen", actor_user=root).exists()
    # the citizen endpoints of the modules too: the driving and garage forms need them (X11, I-41)
    for path in ("/api/v1/driving/citizen/options/", "/api/v1/garage/citizen/options/"):
        assert auth_client(token).get(path).status_code == 403
        assert (
            auth_client(token, HTTP_X_ACT_AS_CITIZEN=str(citizen.pk)).get(path).status_code == 200
        )
    # an unknown, malformed or staff target is refused
    for wanted in ("not-a-uuid", "00000000-0000-0000-0000-000000000000", str(root.pk)):
        bad = auth_client(token, HTTP_X_ACT_AS_CITIZEN=wanted).get("/api/v1/citizen/me/")
        assert bad.status_code == 403


def test_other_staff_cannot_use_the_citizen_portal_or_the_header(
    jwks, make_token, auth_client, django_user_model, root
):
    staff = django_user_model.objects.create_user(
        "dscc.admin@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        keycloak_sub="adm-sub",
        organisation=root.organisation,
    )
    UserRole.objects.create(user=staff, role=Role.objects.get(code="dscc_admin"))
    citizen = django_user_model.objects.create_user(
        "citizen@example.com", "pw-12345-test", user_type="CITIZEN", keycloak_sub="cit-sub"
    )
    refused = auth_client(make_token(azp="citizen-portal", sub="adm-sub")).get(ME)
    assert refused.status_code == 403 and refused.json()["code"] == "account_type_mismatch"
    # on the officer client the header does nothing for anybody but the super admin
    officer = make_token(sub="adm-sub")
    res = auth_client(officer, HTTP_X_ACT_AS_CITIZEN=str(citizen.pk)).get("/api/v1/citizen/me/")
    assert res.status_code == 403


def test_a_citizen_sending_the_header_stays_themselves(
    jwks, make_token, auth_client, django_user_model
):
    mine = django_user_model.objects.create_user(
        "me@example.com", "pw-12345-test", user_type="CITIZEN", keycloak_sub="me-sub"
    )
    other = django_user_model.objects.create_user(
        "other@example.com", "pw-12345-test", user_type="CITIZEN", keycloak_sub="other-sub"
    )
    token = make_token(azp="citizen-portal", sub="me-sub")
    res = auth_client(token, HTTP_X_ACT_AS_CITIZEN=str(other.pk)).get("/api/v1/citizen/me/")
    assert res.status_code == 200 and res.json()["email"] == mine.email


def test_the_super_admin_reads_the_manufacturer_models_page_as_the_manufacturer(root):
    """The models page (``/officer/manufacturer/models``) reads the chassis portal **and** the
    licence-application portal; the super admin acting as a manufacturer opens both (the browser
    sends the header to both since the fix of 2026-12-09)."""
    maker = _maker()
    overview = "/api/v1/manufacturing/portal/applications/overview/"
    asked = api(root).get(overview)
    assert asked.status_code == 422 and asked.json()["code"] == "ACT_AS_MANUFACTURER_REQUIRED"
    acting = api(root, HTTP_X_ACT_AS_MANUFACTURER=str(maker.pk)).get(overview)
    assert acting.status_code == 200, acting.content
    models = api(root, HTTP_X_ACT_AS_MANUFACTURER=str(maker.pk)).get("/api/v1/fleet/portal/models/")
    assert models.status_code == 200


def test_acting_as_a_locked_citizen_says_why(
    jwks, make_token, auth_client, root, django_user_model
):
    root.keycloak_sub = "root-sub"
    root.save()
    citizen = django_user_model.objects.create_user(
        "locked@example.com", "pw-12345-test", user_type="CITIZEN", is_active=False
    )
    token = make_token(azp="citizen-portal", sub="root-sub", email=EMAIL)
    refused = auth_client(token, HTTP_X_ACT_AS_CITIZEN=str(citizen.pk)).get("/api/v1/citizen/me/")
    assert refused.status_code == 403
    assert refused.json()["code"] == "ACT_AS_CITIZEN_UNAVAILABLE"
