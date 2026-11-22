from typing import Any

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from apps.iam import keycloak_admin
from apps.iam.models import User, UserRole

pytestmark = pytest.mark.django_db
PW = "Temp-Password-Long-1"


@pytest.fixture
def kc(monkeypatch):
    state: dict[str, Any] = {"users": {}, "created": []}

    def create(**kw):
        state["users"][kw["email"]] = {"id": "kc-1"}
        state["created"].append(kw)
        return "kc-1"

    monkeypatch.setattr(keycloak_admin, "find_user_by_email", lambda e: state["users"].get(e))
    monkeypatch.setattr(keycloak_admin, "create_user", create)
    return state


@override_settings(DEBUG=False)
def test_creates_one_super_admin_with_a_temporary_password(kc, monkeypatch, capsys):
    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", "First.Admin@Example.org")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_NAME", "First Admin")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", PW)
    call_command("bootstrap_admin")
    user = User.objects.get(email="first.admin@example.org")
    assert user.is_superuser and user.keycloak_sub == "kc-1" and not user.has_usable_password()
    assert (
        UserRole.objects.filter(user=user, role__code="super_admin", scope_type="ALL").count() == 1
    )
    made = kc["created"][0]
    assert made["temporary_password"] == PW and made.get("password") is None
    assert set(made["required_actions"]) == {"UPDATE_PASSWORD", "CONFIGURE_TOTP"}
    assert PW not in capsys.readouterr().out  # never printed


@override_settings(DEBUG=False)
def test_a_second_run_changes_nothing(kc, monkeypatch):
    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", "a@example.org")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", PW)
    call_command("bootstrap_admin")
    call_command("bootstrap_admin")
    assert len(kc["created"]) == 1
    assert User.objects.filter(email="a@example.org").count() == 1
    assert UserRole.objects.filter(user__email="a@example.org").count() == 1


@override_settings(DEBUG=False)
def test_needs_an_email_and_a_long_password(kc, monkeypatch):
    monkeypatch.delenv("BOOTSTRAP_ADMIN_EMAIL", raising=False)
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", PW)
    with pytest.raises(CommandError, match="EMAIL"):
        call_command("bootstrap_admin")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_EMAIL", "b@example.org")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "short")
    with pytest.raises(CommandError, match="PASSWORD"):
        call_command("bootstrap_admin")
    assert not kc["created"] and not User.objects.filter(email="b@example.org").exists()
