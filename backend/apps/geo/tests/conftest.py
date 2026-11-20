import pytest
from django.core.management import call_command


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "geo@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def seeded(db):
    """Rules (for the slow-area speed) and the full sample geography."""
    call_command("seed_rules", verbosity=0)
    call_command("seed_geo", verbosity=0)
