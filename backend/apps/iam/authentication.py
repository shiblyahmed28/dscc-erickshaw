"""Keycloak access-token authentication for DRF (ADR-003)."""

import logging
from typing import Any
from uuid import UUID

import jwt
import requests
from django.conf import settings
from rest_framework import authentication, exceptions

from . import services, super_admin
from .enums import UserType
from .keycloak_jwks import get_jwks
from .models import User
from .selectors import is_super_admin

logger = logging.getLogger(__name__)

ALGORITHMS = ["RS256"]


# every API a citizen calls: their own prefix and the citizen endpoints of the modules
CITIZEN_APIS = (
    "/api/v1/citizen/",
    "/api/v1/driving/citizen/",
    "/api/v1/garage/citizen/",
    "/api/v1/assistant/citizen/",
)


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True


def known_clients() -> set[str]:
    return {
        settings.KEYCLOAK_OFFICER_CLIENT_ID,
        settings.KEYCLOAK_OFFICER_LONG_CLIENT_ID,
        settings.KEYCLOAK_MOBILE_CLIENT_ID,
        settings.KEYCLOAK_CITIZEN_CLIENT_ID,
        settings.KEYCLOAK_CITIZEN_MOBILE_CLIENT_ID,
        settings.KEYCLOAK_FIELD_CLIENT_ID,
    }


def issuer() -> str:
    return f"{settings.KEYCLOAK_PUBLIC_URL}/realms/{settings.KEYCLOAK_REALM}"


def accepted_issuers() -> list[str]:
    """The realm's public address, plus the development extras (never in production)."""
    return [issuer(), *settings.KEYCLOAK_EXTRA_ISSUERS]


def _signing_key(token: str) -> Any:
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as exc:
        raise exceptions.AuthenticationFailed("Malformed token.") from exc
    if not kid:
        raise exceptions.AuthenticationFailed("Token has no key id.")
    try:
        for refresh in (False, True):  # an unknown kid triggers exactly one JWKS refetch
            for jwk in get_jwks(force_refresh=refresh).get("keys", []):
                if jwk.get("kid") == kid:
                    return jwt.PyJWK(jwk).key
    except (requests.RequestException, ValueError, jwt.PyJWTError) as exc:
        logger.warning("JWKS unavailable: %s", exc)
        raise exceptions.AuthenticationFailed("Cannot verify token right now.") from exc
    raise exceptions.AuthenticationFailed("Unknown signing key.")


def decode_token(token: str) -> dict[str, Any]:
    """Verify signature (RS256), iss, aud, exp, nbf and azp. Raises AuthenticationFailed."""
    key = _signing_key(token)
    try:
        claims: dict[str, Any] = jwt.decode(
            token,
            key,
            algorithms=ALGORITHMS,
            audience=settings.KEYCLOAK_API_AUDIENCE,
            issuer=accepted_issuers(),
            options={"require": ["exp", "iss", "aud", "sub"]},
            leeway=5,
        )
    except jwt.ExpiredSignatureError as exc:
        raise exceptions.AuthenticationFailed("Token expired.") from exc
    except jwt.PyJWTError as exc:
        raise exceptions.AuthenticationFailed("Invalid token.") from exc
    if claims.get("azp") not in known_clients():
        raise exceptions.AuthenticationFailed("Token was not issued for this system's client.")
    return claims


class KeycloakJWTAuthentication(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate_header(self, request: Any) -> str:
        return f'Bearer realm="{settings.KEYCLOAK_REALM}"'

    def authenticate(self, request: Any) -> tuple[User, dict[str, Any]] | None:
        header = authentication.get_authorization_header(request).split()
        if not header or header[0].lower() != self.keyword.lower().encode():
            return None
        if len(header) != 2:
            raise exceptions.AuthenticationFailed("Invalid Authorization header.")
        try:
            token = header[1].decode()
        except UnicodeError as exc:
            raise exceptions.AuthenticationFailed("Invalid Authorization header.") from exc

        claims = decode_token(token)
        user = services.resolve_user_from_claims(claims)
        request.auth_claims = claims
        return self._act_as_citizen(request, user), claims

    @staticmethod
    def _act_as_citizen(request: Any, user: User) -> User:
        """The super admin may use the Citizen Portal API as a citizen they name (header
        ``X-Act-As-Citizen``): the request then runs as that citizen, audited. Anybody else sends
        the header in vain."""
        if not str(request.path).startswith(CITIZEN_APIS):
            return user
        wanted = super_admin.requested(request, super_admin.HEADER_CITIZEN)
        if not wanted or user.user_type != UserType.STAFF or not is_super_admin(user):
            return user
        target = (
            User.objects.filter(pk=wanted, user_type=UserType.CITIZEN, is_active=True).first()
            if _is_uuid(wanted)
            else None
        )
        if target is None:
            # local: core.exceptions loads DRF, whose settings load this module
            from apps.core.exceptions import BusinessRuleError

            # only a super admin reaches this line, so the reason may be named
            raise BusinessRuleError.from_code("ACT_AS_CITIZEN_UNAVAILABLE", status=403)
        super_admin.audit_act_as(user, request, kind="citizen", target_id=target.pk)
        return target
