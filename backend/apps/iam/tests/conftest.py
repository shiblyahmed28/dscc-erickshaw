import time
import uuid
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings
from django.test import override_settings
from rest_framework.test import APIClient

from apps.iam import keycloak_jwks

# the configured issuer: the Keycloak port comes from .env (X10.2)
ISSUER = f"{settings.KEYCLOAK_PUBLIC_URL}/realms/{settings.KEYCLOAK_REALM}"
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
    def client_for(token: str, **headers: str) -> APIClient:
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}", **headers)
        return client

    return client_for


@pytest.fixture(autouse=True)
def _staff_autoprovision_off():
    with override_settings(KEYCLOAK_AUTOPROVISION_STAFF=False):
        yield


class FakeKeycloak:
    """Records every Keycloak admin call; ``fail`` makes the named call raise."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple, dict]] = []
        self.fail: set[str] = set()
        self.existing: dict[str, dict] = {}
        self.staff_logins: set[str] = set()
        self._n = 0

    def _do(self, name, *args, **kw):
        from apps.iam.keycloak_admin import KeycloakAdminError

        self.calls.append((name, args, kw))
        if name in self.fail:
            raise KeycloakAdminError("boom", status=500)

    def names(self) -> list[str]:
        return [c[0] for c in self.calls]

    def call(self, name):
        return next(c for c in self.calls if c[0] == name)


@pytest.fixture
def kc(monkeypatch):
    from apps.iam import keycloak_admin as ka

    fake = FakeKeycloak()

    def find_user_by_email(email):
        fake._do("find_user_by_email", email)
        return fake.existing.get(email)

    def create_user(**kw):
        fake._do("create_user", **kw)
        fake._n += 1
        return f"kc-{fake._n}"

    for name in (
        "update_user",
        "change_email",
        "set_enabled",
        "set_email",
        "logout_user",
        "reset_password",
        "execute_actions_email",
        "delete_user",
        "mark_citizen",
        "unmark_citizen",
    ):
        monkeypatch.setattr(ka, name, lambda *a, _n=name, **k: fake._do(_n, *a, **k))
    monkeypatch.setattr(ka, "find_user_by_email", find_user_by_email)

    def looks_like_staff_login(user_id):
        fake._do("looks_like_staff_login", user_id)
        return user_id in fake.staff_logins

    monkeypatch.setattr(ka, "create_user", create_user)
    monkeypatch.setattr(ka, "looks_like_staff_login", looks_like_staff_login)
    return fake


@pytest.fixture
def rbac(db):
    from django.core.management import call_command

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    call_command("seed_offices", verbosity=0)


@pytest.fixture
def make_actor(rbac, django_user_model):
    """``make_actor("dscc_admin")``: an active staff user holding a seeded role (scope ALL)."""
    from apps.iam.models import Role, UserRole
    from apps.iam.testing import user_kwargs_for_role

    counter = {"n": 0}

    def make(role_code: str, **kw):
        counter["n"] += 1
        user = django_user_model.objects.create_user(
            f"{role_code}{counter['n']}@dscc.local",
            "pw-12345-test",
            user_type="STAFF",
            keycloak_sub=f"sub-{role_code}-{counter['n']}",
            **user_kwargs_for_role(role_code, **kw),
        )
        UserRole.objects.create(user=user, role=Role.objects.get(code=role_code))
        return user

    return make
