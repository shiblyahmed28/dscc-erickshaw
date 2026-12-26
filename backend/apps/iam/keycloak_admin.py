"""Thin wrapper over the Keycloak Admin REST API using the `backend-admin` service account.

Raises KeycloakAdminError with a safe message (no tokens, secrets or response bodies).
"""

import logging
import re
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

TIMEOUT = 5
TOKEN_CACHE_KEY = "keycloak:admin-token"  # noqa: S105 (cache key name, not a secret)


# Keycloak 26 refuses a first or last name with these signs (400, found by X18 G-002 against the
# real server: brackets, slash, ampersand, angle brackets) or over 255 characters.
_NAME_FORBIDDEN = re.compile(r"[<>&\"$%!#?§;*~/\\|^=\[\]{}()\x00-\x1f\x7f]")


def clean_name(value: str) -> str:
    """The name as Keycloak accepts it. Only the copy sent to Keycloak is cleaned; the person's
    own record keeps the name as typed."""
    return re.sub(r"\s+", " ", _NAME_FORBIDDEN.sub(" ", value)).strip()[:255]


class KeycloakAdminError(Exception):
    """Admin API call failed. `status` is the HTTP status when there was a response, `code` the
    short reason Keycloak gave (for example ``invalidPasswordHistoryMessage``)."""

    def __init__(self, message: str, *, status: int | None = None, code: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


# the realm's passwordHistory refuses a password the account has had before
PASSWORD_USED_BEFORE = "invalidPasswordHistoryMessage"  # noqa: S105 (an error code)


def _reason(response: requests.Response) -> str:
    try:
        return str(response.json().get("error", ""))
    except ValueError, AttributeError:
        return ""


def _realm_url() -> str:
    return f"{settings.KEYCLOAK_URL}/admin/realms/{settings.KEYCLOAK_REALM}"


def _token() -> str:
    cached = cache.get(TOKEN_CACHE_KEY)
    if cached:
        return str(cached)
    if not settings.KEYCLOAK_ADMIN_CLIENT_SECRET:
        raise KeycloakAdminError("Admin client is not configured.")
    try:
        resp = requests.post(
            f"{settings.KEYCLOAK_URL}/realms/{settings.KEYCLOAK_REALM}/protocol/openid-connect/token",
            data={
                "grant_type": "client_credentials",
                "client_id": settings.KEYCLOAK_ADMIN_CLIENT_ID,
                "client_secret": settings.KEYCLOAK_ADMIN_CLIENT_SECRET,
            },
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise KeycloakAdminError("Keycloak is unreachable.") from exc
    if resp.status_code != 200:
        raise KeycloakAdminError("Admin token request failed.", status=resp.status_code)
    data = resp.json()
    token = str(data["access_token"])
    cache.set(TOKEN_CACHE_KEY, token, max(int(data.get("expires_in", 60)) - 30, 10))
    return token


def _request(method: str, path: str, **kwargs: Any) -> requests.Response:
    url = f"{_realm_url()}{path}"
    for attempt in (1, 2):
        try:
            resp = requests.request(
                method,
                url,
                headers={"Authorization": f"Bearer {_token()}"},
                timeout=TIMEOUT,
                **kwargs,
            )
        except requests.RequestException as exc:
            raise KeycloakAdminError("Keycloak is unreachable.") from exc
        if resp.status_code == 401 and attempt == 1:
            cache.delete(TOKEN_CACHE_KEY)  # expired/rotated token: fetch a new one once
            continue
        if resp.status_code >= 400:
            logger.warning("Keycloak admin %s %s -> %s", method, path, resp.status_code)
            raise KeycloakAdminError(
                "Keycloak admin request failed.", status=resp.status_code, code=_reason(resp)
            )
        return resp
    raise KeycloakAdminError("Keycloak admin request failed.")  # pragma: no cover


# The realm role that exempts a login from the authenticator code (infra/keycloak, ADR-W-033).
CITIZEN_ROLE = "citizen"
STAFF_SETUP_ACTIONS = {"CONFIGURE_TOTP", "UPDATE_PASSWORD"}


def find_user_by_username(username: str) -> dict[str, Any] | None:
    resp = _request("GET", "/users", params={"username": username, "exact": "true", "max": 2})
    users: list[dict[str, Any]] = resp.json()
    return users[0] if users else None


def find_user_by_email(email: str) -> dict[str, Any] | None:
    resp = _request("GET", "/users", params={"email": email, "exact": "true", "max": 2})
    users: list[dict[str, Any]] = resp.json()
    return users[0] if users else None


DEFAULT_LOCALE = "bn"


def create_user(
    *,
    email: str = "",
    username: str | None = None,
    first_name: str = "",
    last_name: str = "",
    enabled: bool = True,
    email_verified: bool = False,
    required_actions: list[str] | None = None,
    temporary_password: str | None = None,
    password: str | None = None,
) -> str:
    """Create a user and return its Keycloak id.

    `password` is permanent; `temporary_password` forces a change at first login.
    """
    if not (username or email):
        raise KeycloakAdminError("A user needs a username or an email.")
    body: dict[str, Any] = {
        "username": username or email,
        "firstName": clean_name(first_name),
        "lastName": clean_name(last_name),
        "enabled": enabled,
        "emailVerified": email_verified,
        "requiredActions": required_actions or [],
        # the language of the first email and page (B-105); a person changes it on the page
        "attributes": {"locale": [DEFAULT_LOCALE]},
    }
    if email:
        body["email"] = email
    secret, temporary = (temporary_password, True) if temporary_password else (password, False)
    if secret:
        body["credentials"] = [{"type": "password", "value": secret, "temporary": temporary}]
    resp = _request("POST", "/users", json=body)
    location = resp.headers.get("Location", "")
    user_id = location.rstrip("/").rsplit("/", 1)[-1]
    if not user_id:
        raise KeycloakAdminError("Keycloak did not return the new user id.")
    return user_id


def set_required_actions(user_id: str, actions: list[str]) -> None:
    _request("PUT", f"/users/{user_id}", json={"requiredActions": actions})


def update_user(
    user_id: str,
    *,
    first_name: str | None = None,
    last_name: str | None = None,
    enabled: bool | None = None,
) -> None:
    """Partial update (only the given fields change)."""
    body: dict[str, Any] = {}
    if first_name is not None:
        body["firstName"] = clean_name(first_name)
    if last_name is not None:
        body["lastName"] = clean_name(last_name)
    if enabled is not None:
        body["enabled"] = enabled
    _request("PUT", f"/users/{user_id}", json=body)


def get_user(user_id: str) -> dict[str, Any] | None:
    """The Keycloak user (username, email, enabled, emailVerified, requiredActions), or ``None``
    when it does not exist any more."""
    try:
        resp = _request("GET", f"/users/{user_id}")
    except KeycloakAdminError as exc:
        if exc.status == 404:
            return None
        raise
    body: dict[str, Any] = resp.json()
    return body


def update_login(
    user_id: str,
    *,
    username: str | None = None,
    email: str | None = None,
    email_verified: bool | None = None,
    first_name: str | None = None,
) -> None:
    """One partial update of the sign-in data (X9.3): only the given fields change, so the
    username, the e-mail and its verified mark move together or not at all."""
    body: dict[str, Any] = {}
    if username is not None:
        body["username"] = username
    if email is not None:
        body["email"] = email
    if email_verified is not None:
        body["emailVerified"] = email_verified
    if first_name is not None:
        body["firstName"] = clean_name(first_name)
    if body:
        _request("PUT", f"/users/{user_id}", json=body)


def set_email(user_id: str, email: str, *, verified: bool = True) -> None:
    """Add or change the email only; the username (a mobile number, say) stays."""
    _request("PUT", f"/users/{user_id}", json={"email": email, "emailVerified": verified})


def change_email(user_id: str, email: str) -> None:
    """New email address, not yet verified (the caller then sends the VERIFY_EMAIL link)."""
    _request(
        "PUT",
        f"/users/{user_id}",
        json={"email": email, "username": email, "emailVerified": False},
    )


def set_enabled(user_id: str, enabled: bool) -> None:
    update_user(user_id, enabled=enabled)


def logout_user(user_id: str) -> None:
    """Revoke every session of the user (refresh tokens stop working)."""
    _request("POST", f"/users/{user_id}/logout")


def reset_password(user_id: str, password: str, *, temporary: bool = True) -> None:
    _request(
        "PUT",
        f"/users/{user_id}/reset-password",
        json={"type": "password", "value": password, "temporary": temporary},
    )


def set_password_unless_used(user_id: str, password: str, *, temporary: bool) -> bool:
    """``reset_password`` for the seeds, which give the same password again and again: ``False``
    when the realm refuses it because the account has had it before. A password that should be
    permanent then only has the forced change lifted (X10.6)."""
    try:
        reset_password(user_id, password, temporary=temporary)
    except KeycloakAdminError as exc:
        if exc.code != PASSWORD_USED_BEFORE:
            raise
        if not temporary:
            lift_password_change(user_id)
        return False
    return True


def lift_password_change(user_id: str) -> None:
    """Stop Keycloak asking for a new password at the next sign-in."""
    actions = (get_user(user_id) or {}).get("requiredActions") or []
    if "UPDATE_PASSWORD" in actions:
        set_required_actions(user_id, [a for a in actions if a != "UPDATE_PASSWORD"])


def execute_actions_email(
    user_id: str,
    actions: list[str],
    *,
    lifespan_seconds: int = 72 * 3600,
    client_id: str | None = None,
    redirect_uri: str | None = None,
) -> None:
    """Email the user a link that performs the required actions (set password, enrol TOTP)."""
    params: dict[str, Any] = {"lifespan": lifespan_seconds}
    if client_id and redirect_uri:
        params.update({"client_id": client_id, "redirect_uri": redirect_uri})
    _request("PUT", f"/users/{user_id}/execute-actions-email", params=params, json=actions)


def delete_user(user_id: str) -> None:
    """Remove a user (used only to undo a half-finished create)."""
    _request("DELETE", f"/users/{user_id}")


def set_email_verified(user_id: str, verified: bool = True) -> None:
    _request("PUT", f"/users/{user_id}", json={"emailVerified": verified})


def assign_realm_role(user_id: str, role_name: str) -> None:
    """Assign a realm role. Idempotent.

    The role is looked up through the user's own role mappings (covered by manage-users), because
    reading realm roles directly would need the broader `view-realm` permission.
    """
    current = _request("GET", f"/users/{user_id}/role-mappings/realm").json()
    if any(r.get("name") == role_name for r in current):
        return
    available = _request("GET", f"/users/{user_id}/role-mappings/realm/available").json()
    role = next((r for r in available if r.get("name") == role_name), None)
    if role is None:
        raise KeycloakAdminError(f"Realm role '{role_name}' not found.")
    _request(
        "POST",
        f"/users/{user_id}/role-mappings/realm",
        json=[{"id": role["id"], "name": role["name"]}],
    )


def remove_realm_role(user_id: str, role_name: str) -> None:
    """Take a realm role away. Idempotent."""
    current = _request("GET", f"/users/{user_id}/role-mappings/realm").json()
    role = next((r for r in current if r.get("name") == role_name), None)
    if role is not None:
        _request(
            "DELETE",
            f"/users/{user_id}/role-mappings/realm",
            json=[{"id": role["id"], "name": role["name"]}],
        )


def mark_citizen(user_id: str) -> None:
    """Let this login sign in without an authenticator code (ADR-W-033). Only for citizens."""
    assign_realm_role(user_id, CITIZEN_ROLE)


def unmark_citizen(user_id: str) -> None:
    """A login that becomes (or may be) staff must be asked for the code again."""
    remove_realm_role(user_id, CITIZEN_ROLE)


def looks_like_staff_login(user_id: str) -> bool:
    """True when the login has, or is waiting to set up, a staff sign-in (an authenticator or one
    of the setup actions staff accounts are created with). Such a login is never marked citizen."""
    user: dict[str, Any] = _request("GET", f"/users/{user_id}").json()
    if STAFF_SETUP_ACTIONS & set(user.get("requiredActions") or []):
        return True
    credentials = _request("GET", f"/users/{user_id}/credentials").json()
    return any(c.get("type") == "otp" for c in credentials)


def list_events(
    *, types: list[str], date_from: str, max_results: int = 500
) -> list[dict[str, Any]]:
    """User events since `date_from` (YYYY-MM-DD), newest first (Keycloak order)."""
    resp = _request(
        "GET",
        "/events",
        params={"type": types, "dateFrom": date_from, "max": max_results},
    )
    events: list[dict[str, Any]] = resp.json()
    return events
