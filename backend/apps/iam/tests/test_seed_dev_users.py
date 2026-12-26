from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from apps.iam import keycloak_admin
from apps.iam.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def kc(monkeypatch):
    state: dict[str, Any] = {"users": {}, "roles": [], "unmarked": []}

    def find(email):
        return state["users"].get(email)

    def create(**kw):
        state["users"][kw["email"]] = {"id": f"id-{len(state['users'])}"}
        state.setdefault("created", []).append(kw)
        return state["users"][kw["email"]]["id"]

    monkeypatch.setattr(keycloak_admin, "find_user_by_email", find)
    monkeypatch.setattr(keycloak_admin, "create_user", create)
    monkeypatch.setattr(
        keycloak_admin, "assign_realm_role", lambda uid, role: state["roles"].append((uid, role))
    )
    monkeypatch.setattr(keycloak_admin, "unmark_citizen", state["unmarked"].append)
    return state


@override_settings(DEBUG=False, DEV_SEED_PASSWORD="Long-Enough-Pw-1")
def test_refuses_outside_debug(kc):
    with pytest.raises(CommandError, match="DEBUG"):
        call_command("seed_dev_users")
    assert not kc["users"]


@override_settings(DEBUG=True, DEV_SEED_PASSWORD="short")
def test_requires_a_strong_seed_password(kc):
    with pytest.raises(CommandError, match="DEV_SEED_PASSWORD"):
        call_command("seed_dev_users")


@override_settings(DEBUG=True, DEV_SEED_PASSWORD="Long-Enough-Pw-1")
def test_creates_users_once_and_is_idempotent(kc):
    call_command("seed_dev_users")
    call_command("seed_dev_users")
    assert len(kc["created"]) == 15  # second run creates nothing new in Keycloak
    admin = User.objects.get(email="admin@dscc.local")
    assert admin.is_superuser and admin.is_staff and admin.keycloak_sub
    assert User.objects.get(email="citizen@example.com").user_type == "CITIZEN"
    assert not User.objects.get(email="officer@dscc.local").is_superuser
    by_email = {c["email"]: c for c in kc["created"]}
    assert by_email["admin@dscc.local"]["required_actions"] == ["CONFIGURE_TOTP"]
    assert by_email["e2e.officer@dscc.local"]["required_actions"] == []
    assert by_email["citizen@example.com"]["password"] is None  # passwordless
    # only the e2e users hold the exempt role (Police since X11, the second one since RD1.1);
    # ADR-W-033: citizen logins get the citizen role
    holders = {role: {uid for uid, r in kc["roles"] if r == role} for _, role in kc["roles"]}
    assert set(holders) == {"mfa-exempt-e2e", "citizen"}
    e2e = kc["users"]["e2e.officer@dscc.local"]["id"]
    e2e_police = kc["users"]["e2e.police@dscc.local"]["id"]
    e2e_second = kc["users"]["e2e.second@dscc.local"]["id"]
    assert holders["mfa-exempt-e2e"] == {e2e, e2e_police, e2e_second}
    citizens = {str(u.keycloak_sub) for u in User.objects.filter(user_type="CITIZEN")}
    assert holders["citizen"] == citizens
    # a reused staff login loses the citizen mark on the second run
    assert e2e in kc["unmarked"] and not citizens & set(kc["unmarked"])


@override_settings(DEBUG=True, DEV_SEED_PASSWORD="Long-Enough-Pw-1")
def test_dev_users_get_their_roles_once(kc):
    from apps.iam.models import Office, UserRole
    from apps.iam.selectors import effective_access

    call_command("seed_dev_users")
    call_command("seed_dev_users")
    roles = {
        u.email: list(u.role_assignments.values_list("role__code", "scope_type"))
        for u in User.objects.filter(user_type="STAFF")
    }
    assert roles == {
        "admin@dscc.local": [("super_admin", "ALL")],
        "officer@dscc.local": [("officer", "ALL")],
        "approver.z1@dscc.local": [("cro", "OP_ZONE")],
        "e2e.officer@dscc.local": [("dscc_admin", "ALL")],
        "e2e.second@dscc.local": [("dscc_admin", "ALL")],
        "e2e.police@dscc.local": [("police_admin", "ALL")],
        "operator@dscc.local": [("data_entry_operator", "OFFICE")],
        # the approval chain users (P3.2): all zones by default (ADR-X91); only
        # approver.z1@ is limited to a zone, the example of the optional limit
        "reviewer@dscc.local": [("officer", "ALL")],
        "inspector@dscc.local": [("police_inspector", "ALL")],
        "traffic@dscc.local": [("police_countersigner", "ALL")],
        "approver@dscc.local": [("cro", "ALL")],
        "police@dscc.local": [("police_viewer", "ALL")],
        "police.admin@dscc.local": [("police_admin", "ALL")],
        "manufacturer.admin@dscc.local": [("manufacturer_admin", "ALL")],
    }
    from apps.geo.models import OpZone

    z1 = OpZone.objects.get(code="Z1").pk
    assert UserRole.objects.get(user__email="approver.z1@dscc.local").scope_ids == [z1]
    for email in ("officer", "reviewer", "inspector", "traffic", "approver"):
        assert UserRole.objects.get(user__email=f"{email}@dscc.local").scope_ids == []
    hq = Office.objects.get(code="HQ").pk
    assert UserRole.objects.get(user__email="operator@dscc.local").scope_ids == [hq]
    assert effective_access(User.objects.get(email="e2e.officer@dscc.local")).has("user.manage")
    assert not effective_access(User.objects.get(email="operator@dscc.local")).has("user.manage")
    assert not User.objects.get(email="citizen@example.com").role_assignments.exists()

    # W1.1: every dev user belongs to the organisation of its role's kind
    orgs = {u.email: getattr(u.organisation, "code", None) for u in User.objects.all()}
    assert orgs["inspector@dscc.local"] == orgs["traffic@dscc.local"] == "POLICE"
    assert orgs["police@dscc.local"] == orgs["police.admin@dscc.local"] == "POLICE"
    assert orgs["reviewer@dscc.local"] == orgs["admin@dscc.local"] == "DSCC"
    assert orgs["manufacturer.admin@dscc.local"] == "MFR-SAMPLE"
    assert orgs["citizen@example.com"] == "CITIZEN"
