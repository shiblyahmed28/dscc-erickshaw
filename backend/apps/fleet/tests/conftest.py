import pytest
from django.core.management import call_command


@pytest.fixture(autouse=True)
def _rules(db):
    """MIN_AGE / MIN_DRIVER_AGE come from the rule table."""
    call_command("seed_rules", verbosity=0)


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "fleet@dscc.local", "pw-12345-test", user_type="STAFF"
    )
