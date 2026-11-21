import pytest
from django.core.management import call_command
from django.utils import timezone


@pytest.fixture(autouse=True)
def _rules(db):
    """Rules (MIN_AGE, SLA, NID limit) and the working calendar (holidays move the SLA date)."""
    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "counter@dscc.local", "pw-12345-test", user_type="STAFF"
    )
