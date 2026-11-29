"""The seeded administrators: created once, role admin with every permission, safe to repeat."""

import pytest
from django.core.management import call_command

from apps.iam import keycloak_admin
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import Permission, Role, User, UserRole
from apps.iam.registry import DSCC_EXCLUDED

pytestmark = pytest.mark.django_db


@pytest.fixture
def kc(monkeypatch):
    calls: dict[str, list[str]] = {"created": [], "emails": []}
    ids = iter(range(1, 100))

    def create(**kw):
        calls["created"].append(kw["email"])
        return f"kc-{next(ids)}"

    def send(*a, **k):
        calls["emails"].append(a[0])

    monkeypatch.setattr(keycloak_admin, "find_user_by_email", lambda e: None)
    monkeypatch.setattr(keycloak_admin, "create_user", create)
    monkeypatch.setattr(keycloak_admin, "execute_actions_email", send)
    return calls


def test_the_default_list_is_created_with_the_admin_role_and_every_permission(kc, monkeypatch):
    monkeypatch.delenv("SEED_ADMIN_EMAILS", raising=False)
    call_command("seed_admins")
    for email in ("shiblyahmed28@gmail.com", "sis.sumon@gmail.com"):
        user = User.objects.get(email=email)
        assert user.user_type == "STAFF" and (user.keycloak_sub or "").startswith("kc-")
        held = set(UserRole.objects.filter(user=user).values_list("role__code", flat=True))
        assert {
            "dscc_admin",
            "cro",
            "verification_officer",
        } <= held
        # police roles cannot be held by DSCC users (W1.1): the administrators reach those steps
        # through the administrator override
        assert not held & {"police_inspector", "police_countersigner", "case_officer"}
        assert set(UserRole.objects.filter(user=user).values_list("scope_type", flat=True)) == {
            "ALL"
        }
    assert Role.objects.get(code="dscc_admin").permissions.count() == Permission.objects.filter(
        is_active=True
    ).count() - len(DSCC_EXCLUDED)
    assert sorted(kc["created"]) == ["shiblyahmed28@gmail.com", "sis.sumon@gmail.com"]


def test_running_again_changes_nothing_and_an_existing_user_gains_the_role(kc, monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAILS", "Someone@Example.com")
    User.objects.create_user("someone@example.com", None, user_type="STAFF")
    call_command("seed_admins")
    call_command("seed_admins")
    assert (
        UserRole.objects.filter(user__email="someone@example.com", role__code="dscc_admin").count()
        == 1
    )
    assert User.objects.filter(email="someone@example.com").count() == 1


def test_an_empty_list_creates_nobody_and_keycloak_down_is_not_fatal(kc, monkeypatch):
    monkeypatch.setenv("SEED_ADMIN_EMAILS", "")
    call_command("seed_admins")
    assert not User.objects.filter(email__icontains="gmail").exists()

    def down(email):
        raise KeycloakAdminError("down")

    monkeypatch.setattr(keycloak_admin, "find_user_by_email", down)
    monkeypatch.setenv("SEED_ADMIN_EMAILS", "late@example.com")
    call_command("seed_admins")  # the Django side is still made; run again when Keycloak is up
    assert UserRole.objects.filter(user__email="late@example.com", role__code="dscc_admin").exists()


def test_granting_the_roles_is_audited(kc, monkeypatch):
    from apps.core.models import AuditLog

    monkeypatch.setenv("SEED_ADMIN_EMAILS", "audited@example.com")
    call_command("seed_admins")
    rows = AuditLog.objects.filter(entity="iam.user_role", after__via="seed_admins")
    assert rows.filter(after__role="dscc_admin").count() == 1 and rows.count() >= 2
    before = rows.count()
    call_command("seed_admins")
    assert (
        AuditLog.objects.filter(entity="iam.user_role", after__via="seed_admins").count() == before
    )


def test_a_reused_login_loses_the_citizen_mark(kc, monkeypatch):
    """ADR-W-033: a login that becomes staff must be asked for the authenticator code."""
    unmarked: list[str] = []
    monkeypatch.setenv("SEED_ADMIN_EMAILS", "reused@example.com")
    monkeypatch.setattr(keycloak_admin, "find_user_by_email", lambda e: {"id": "kc-left"})
    monkeypatch.setattr(keycloak_admin, "unmark_citizen", unmarked.append)
    call_command("seed_admins")
    assert unmarked == ["kc-left"]
