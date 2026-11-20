"""JWKS fetching with a shared cache (Redis in dev/prod, locmem in tests)."""

import logging
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

CACHE_KEY = "keycloak:jwks"


def jwks_url() -> str:
    return f"{settings.KEYCLOAK_URL}/realms/{settings.KEYCLOAK_REALM}/protocol/openid-connect/certs"


def fetch_jwks() -> dict[str, Any]:
    """Network call, isolated so tests can patch it."""
    resp = requests.get(jwks_url(), timeout=5)
    resp.raise_for_status()
    data: dict[str, Any] = resp.json()
    return data


def get_jwks(*, force_refresh: bool = False) -> dict[str, Any]:
    """Cached JWKS; `force_refresh` is used once when a token carries an unknown `kid`."""
    if not force_refresh:
        cached = cache.get(CACHE_KEY)
        if cached:
            return dict(cached)
    jwks = fetch_jwks()
    cache.set(CACHE_KEY, jwks, settings.KEYCLOAK_JWKS_CACHE_SECONDS)
    return jwks
