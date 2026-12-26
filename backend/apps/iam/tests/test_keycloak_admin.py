from typing import Any

import pytest
import requests
from django.test import override_settings

from apps.iam import keycloak_admin
from apps.iam.keycloak_admin import KeycloakAdminError


class _Resp:
    def __init__(self, status=200, data=None, headers=None):
        self.status_code = status
        self._data = data if data is not None else {}
        self.headers = headers or {}

    def json(self):
        return self._data


@pytest.fixture
def http(monkeypatch):
    calls: dict[str, Any] = {"token": 0, "requests": []}

    def post(url, data=None, timeout=None):
        calls["token"] += 1
        return _Resp(200, {"access_token": f"tok-{calls['token']}", "expires_in": 300})

    def request(method, url, headers=None, timeout=None, **kw):
        calls["requests"].append((method, url, headers["Authorization"], kw))
        handler = calls.get("handler")
        return handler(method, url) if handler else _Resp(200, [])

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests, "request", request)
    return calls


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="s3cret")
def test_token_is_cached_across_calls(http):
    keycloak_admin.find_user_by_email("a@example.com")
    keycloak_admin.find_user_by_email("b@example.com")
    assert http["token"] == 1
    assert http["requests"][0][2] == "Bearer tok-1"


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="s3cret")
def test_expired_token_is_refreshed_once_on_401(http):
    seen = {"n": 0}

    def handler(method, url):
        seen["n"] += 1
        return _Resp(401) if seen["n"] == 1 else _Resp(200, [])

    http["handler"] = handler
    assert keycloak_admin.find_user_by_email("a@example.com") is None
    assert http["token"] == 2


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="s3cret")
def test_create_user_returns_id_from_location_and_sends_password_flags(http):
    http["handler"] = lambda m, u: _Resp(
        201, headers={"Location": "http://kc/admin/realms/dscc/users/abc-123"}
    )
    uid = keycloak_admin.create_user(
        email="x@example.com", password="placeholder-pw", required_actions=["CONFIGURE_TOTP"]
    )
    assert uid == "abc-123"
    body = http["requests"][-1][3]["json"]
    assert body["username"] == "x@example.com" and body["requiredActions"] == ["CONFIGURE_TOTP"]
    assert body["attributes"] == {"locale": ["bn"]}  # B-105: the first email is in Bangla
    assert body["credentials"] == [
        {"type": "password", "value": "placeholder-pw", "temporary": False}
    ]
    keycloak_admin.create_user(email="y@example.com", temporary_password="placeholder-tmp")
    assert http["requests"][-1][3]["json"]["credentials"][0]["temporary"] is True


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="s3cret")
def test_errors_are_safe_and_typed(http):
    http["handler"] = lambda m, u: _Resp(500, {"secret": "internal"})
    with pytest.raises(KeycloakAdminError) as exc:
        keycloak_admin.find_user_by_email("a@example.com")
    assert exc.value.status == 500 and "internal" not in str(exc.value)


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="")
def test_missing_secret_fails_closed(http):
    with pytest.raises(KeycloakAdminError):
        keycloak_admin.find_user_by_email("a@example.com")


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="s3cret")
def test_unreachable_keycloak(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "post", boom)
    with pytest.raises(KeycloakAdminError):
        keycloak_admin.find_user_by_email("a@example.com")


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="s3cret")
def test_assign_role_uses_available_roles_then_maps(http):
    def handler(method, url):
        if method == "GET" and url.endswith("/role-mappings/realm"):
            return _Resp(200, [])
        if method == "GET" and url.endswith("/available"):
            return _Resp(
                200, [{"id": "role-1", "name": "mfa-exempt-e2e"}, {"id": "r2", "name": "x"}]
            )
        return _Resp(204)

    http["handler"] = handler
    keycloak_admin.assign_realm_role("u1", "mfa-exempt-e2e")
    assert http["requests"][-1][0] == "POST"
    assert http["requests"][-1][3]["json"] == [{"id": "role-1", "name": "mfa-exempt-e2e"}]


@override_settings(KEYCLOAK_ADMIN_CLIENT_SECRET="s3cret")
def test_assign_role_is_idempotent_and_reports_unknown_roles(http):
    http["handler"] = lambda m, u: _Resp(200, [{"id": "role-1", "name": "mfa-exempt-e2e"}])
    keycloak_admin.assign_realm_role("u1", "mfa-exempt-e2e")
    assert all(call[0] == "GET" for call in http["requests"])  # already assigned: no POST

    def none_available(method, url):
        return _Resp(200, [])

    http["handler"] = none_available
    with pytest.raises(KeycloakAdminError, match="not found"):
        keycloak_admin.assign_realm_role("u1", "does-not-exist")


@pytest.mark.parametrize(
    ("actions", "credentials", "staff"),
    [
        ([], [{"type": "password"}], False),
        ([], [{"type": "password"}, {"type": "otp"}], True),
        (["CONFIGURE_TOTP"], [], True),
        (["UPDATE_PASSWORD"], [], True),
    ],
)
def test_which_logins_look_like_staff(http, actions, credentials, staff):
    http["handler"] = lambda m, u: _Resp(
        200, credentials if u.endswith("/credentials") else {"requiredActions": actions}
    )
    assert keycloak_admin.looks_like_staff_login("u1") is staff
