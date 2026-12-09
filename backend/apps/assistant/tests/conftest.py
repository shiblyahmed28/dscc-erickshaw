"""Fixtures shared by the assistant's tests: the masters (rules, fees, settings, calendar), a
citizen with a profile, and an officer in the world's zone."""

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

# the existing suites' fixtures, imported so the same worlds are used (not a parallel set)
from apps.citizen.tests.conftest import make_citizen  # noqa: F401
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401


@pytest.fixture(autouse=True)
def _assistant_masters(db):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_settings", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c
