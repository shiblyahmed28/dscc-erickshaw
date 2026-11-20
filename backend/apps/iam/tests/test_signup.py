from typing import Any

import pytest
from django.core.cache import cache

from apps.iam import keycloak_admin
from apps.iam.enums import UserType
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import User

pytestmark = pytest.mark.django_db
URL = "/api/v1/public/citizen-signup/"


@pytest.fixture
def kc(monkeypatch):
    state: dict[str, Any] = {"users": {}, "created": 0, "next": 0}

    def find(email):
        return state["users"].get(email)

    def create(**kwargs):
        state["created"] += 1
        state["next"] += 1
        uid = f"kc-{state['next']}"
        state["users"][kwargs["email"]] = {"id": uid}
        state["last_create"] = kwargs
        return uid

    monkeypatch.setattr(keycloak_admin, "find_user_by_email", find)
    monkeypatch.setattr(keycloak_admin, "create_user", create)
    return state


def _post(client, **overrides):
    body = {"email": "New.Citizen@Example.com", "full_name_bn": "নতুন নাগরিক", **overrides}
    return client.post(URL, body, format="json")


def test_signup_creates_keycloak_and_django_citizen(api_client, kc):
    resp = _post(api_client)
    assert resp.status_code == 202
    assert resp.json() == {"login_hint": "new.citizen@example.com"}
    user = User.objects.get(email="new.citizen@example.com")
    assert user.user_type == UserType.CITIZEN
    assert user.keycloak_sub == "kc-1"
    assert user.full_name_bn == "নতুন নাগরিক"
    assert not user.has_usable_password()
    assert kc["last_create"]["email_verified"] is False  # proven later by the emailed code


def test_signup_is_idempotent_and_reveals_nothing(api_client, kc):
    first = _post(api_client)
    second = _post(api_client)
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    assert kc["created"] == 1
    assert User.objects.filter(email="new.citizen@example.com").count() == 1


def test_signup_for_existing_staff_address_changes_nothing_and_looks_the_same(api_client, kc):
    staff = User.objects.create_user("officer@dscc.local", "pw-12345-test", full_name_en="Officer")
    resp = _post(api_client, email="officer@dscc.local")
    assert resp.status_code == 202
    staff.refresh_from_db()
    assert staff.user_type == UserType.STAFF and staff.full_name_en == "Officer"


def test_signup_validation(api_client, kc):
    assert _post(api_client, email="not-an-email").status_code == 400
    resp = api_client.post(URL, {"email": "a@example.com"}, format="json")
    assert resp.status_code == 400 and resp.json()["type"] == "validation"
    assert kc["created"] == 0


def test_signup_throttled_per_email(api_client, kc):
    for _ in range(3):
        assert _post(api_client).status_code == 202
    resp = _post(api_client)
    assert resp.status_code == 429
    assert resp.json()["code"] == "throttled"
    # another address is unaffected by the per-email limit
    assert _post(api_client, email="other@example.com").status_code == 202


def test_signup_throttled_per_ip(api_client, kc):
    cache.clear()
    for i in range(20):
        assert _post(api_client, email=f"user{i}@example.com").status_code == 202
    assert _post(api_client, email="one-more@example.com").status_code == 429


def test_signup_keycloak_failure_is_503_without_leaking(api_client, monkeypatch):
    def boom(email):
        raise KeycloakAdminError("secret internal detail: token abc", status=500)

    monkeypatch.setattr(keycloak_admin, "find_user_by_email", boom)
    resp = _post(api_client)
    assert resp.status_code == 503
    body = resp.json()
    assert body["type"] == "server" and body["code"] == "service_unavailable"
    assert "secret internal detail" not in resp.content.decode()
    assert not User.objects.filter(email="new.citizen@example.com").exists()
