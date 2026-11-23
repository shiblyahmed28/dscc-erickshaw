from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from apps.iam import keycloak_admin
from apps.iam.models import Role, User

pytestmark = pytest.mark.django_db


@pytest.fixture
def kc(monkeypatch):
    state: dict[str, Any] = {"users": {}, "roles": []}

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
    assert len(kc["created"]) == 12  # second run creates nothing new in Keycloak
    admin = User.objects.get(email="admin@dscc.local")
    assert admin.is_superuser and admin.is_staff and admin.keycloak_sub
    assert User.objects.get(email="citizen@example.com").user_type == "CITIZEN"
    assert not User.objects.get(email="officer@dscc.local").is_superuser
    by_email = {c["email"]: c for c in kc["created"]}
    assert by_email["admin@dscc.local"]["required_actions"] == ["CONFIGURE_TOTP"]
    assert by_email["e2e.officer@dscc.local"]["required_actions"] == []
    assert by_email["citizen@example.com"]["password"] is None  # passwordless
    assert [
        r for _, r in kc["roles"] if r == "mfa-exempt-e2e"
    ]  # only the e2e user holds the exempt role
    assert all(r == "mfa-exempt-e2e" for _, r in kc["roles"])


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
        "officer@dscc.local": [("officer", "OP_ZONE")],
        "approver.z1@dscc.local": [("approver", "OP_ZONE")],
        "e2e.officer@dscc.local": [("admin", "ALL")],
        "operator@dscc.local": [("operator", "OFFICE")],
        # the approval chain users (P3.2), all in zone Z3
        "reviewer@dscc.local": [("reviewer", "OP_ZONE")],
        "inspector@dscc.local": [("inspector", "OP_ZONE")],
        "traffic@dscc.local": [("traffic_countersigner", "OP_ZONE")],
        "approver@dscc.local": [("approver", "OP_ZONE")],
        "approver.senior@dscc.local": [("senior_approver", "OP_ZONE")],
        "police@dscc.local": [("police", "ALL")],
    }
    from apps.geo.models import OpZone

    z3 = OpZone.objects.get(code="Z3").pk
    z1 = OpZone.objects.get(code="Z1").pk
    assert UserRole.objects.get(user__email="officer@dscc.local").scope_ids == [z3]
    assert UserRole.objects.get(user__email="approver.z1@dscc.local").scope_ids == [z1]
    for email in ("reviewer", "inspector", "traffic", "approver", "approver.senior"):
        assert UserRole.objects.get(user__email=f"{email}@dscc.local").scope_ids == [z3]
    senior = Role.objects.get(code="senior_approver")
    assert senior.rank > Role.objects.get(code="approver").rank and not senior.is_system
    hq = Office.objects.get(code="HQ").pk
    assert UserRole.objects.get(user__email="operator@dscc.local").scope_ids == [hq]
    assert effective_access(User.objects.get(email="e2e.officer@dscc.local")).has("user.manage")
    assert not effective_access(User.objects.get(email="operator@dscc.local")).has("user.manage")
    assert not User.objects.get(email="citizen@example.com").role_assignments.exists()
