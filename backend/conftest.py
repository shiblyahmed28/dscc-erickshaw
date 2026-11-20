import pytest
from django.core.cache import cache
from rest_framework.test import APIClient


@pytest.fixture(autouse=True)
def _clean_cache():
    """Rules, calendar and JWKS caches must never leak between tests."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user_factory(db):  # type: ignore[no-untyped-def]
    """Placeholder until P1.2 adds proper factories; creates a user with sane defaults."""
    from apps.iam.models import User

    counter = {"n": 0}

    def make(**kwargs):  # type: ignore[no-untyped-def]
        counter["n"] += 1
        kwargs.setdefault("email", f"user{counter['n']}@example.com")
        kwargs.setdefault("password", "pass-12345-test")
        return User.objects.create_user(**kwargs)

    return make
