import time
import uuid
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient

from apps.iam import keycloak_jwks

ISSUER = "http://localhost:8081/realms/dscc"
KID = "test-key-1"


class KeyPair:
    def __init__(self, kid: str = KID) -> None:
        self.kid = kid
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def jwk(self) -> dict[str, Any]:
        jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self.private.public_key(), as_dict=True)
        return {**jwk, "kid": self.kid, "alg": "RS256", "use": "sig"}

    def sign(self, claims: dict[str, Any], *, kid: str | None = None) -> str:
        return jwt.encode(claims, self.private, algorithm="RS256", headers={"kid": kid or self.kid})


@pytest.fixture(scope="session")
def keypair() -> KeyPair:
    return KeyPair()


@pytest.fixture(autouse=True)
def _clean_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def jwks(monkeypatch, keypair):
    """Patch the JWKS network call; returns a mutable state with a call counter."""
    state: dict[str, Any] = {"keys": [keypair.jwk()], "calls": 0}

    def fake_fetch():
        state["calls"] += 1
        return {"keys": list(state["keys"])}

    monkeypatch.setattr(keycloak_jwks, "fetch_jwks", fake_fetch)
    return state


@pytest.fixture
def make_token(keypair):
    def make(*, azp: str = "officer-portal", **overrides: Any) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": ISSUER,
            "aud": "dscc-api",
            "sub": str(uuid.uuid4()),
            "azp": azp,
            "email": "someone@example.com",
            "email_verified": True,
            "name": "Some One",
            "iat": now,
            "exp": now + 300,
        }
        kid = overrides.pop("_kid", None)
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}
        return keypair.sign(claims, kid=kid)

    return make


@pytest.fixture
def auth_client():
    def client_for(token: str) -> APIClient:
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    return client_for


@pytest.fixture(autouse=True)
def _staff_autoprovision_off():
    with override_settings(KEYCLOAK_AUTOPROVISION_STAFF=False):
        yield
