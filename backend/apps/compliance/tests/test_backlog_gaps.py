# ruff: noqa: F811
"""Backlog fixes of 2026-12-23: the renewal inspection of a dead registration, readings below zero,
and the end-of-life warning days taken from settings."""

from datetime import timedelta

import pytest
from django.core.management import call_command

from apps.compliance import jobs, services
from apps.compliance.serializers import ResultInput
from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.fleet.enums import RegistrationStatus
from apps.fleet.models import Registration
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_requests import issued  # noqa: F401

from .helpers import police_setting

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _seeds(masters):
    call_command("seed_fees", verbosity=0)
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)


def test_a_cancelled_registration_is_not_inspected_for_renewal(issued):
    reg = issued["reg"]
    services._check_registration_still_live(reg.vehicle)  # live: allowed
    Registration.objects.filter(pk=reg.pk).update(status=RegistrationStatus.CANCELLED)
    with pytest.raises(BusinessRuleError) as refused:
        services._check_registration_still_live(reg.vehicle)
    assert refused.value.code == "REGISTRATION_NOT_LIVE"


def test_a_measured_value_below_zero_is_refused():
    assert not ResultInput(data={"item": "HORN", "measured_value": "-1"}).is_valid()
    assert ResultInput(data={"item": "HORN", "measured_value": "0"}).is_valid()


def test_the_end_of_life_warning_days_come_from_the_setting(issued):
    reg = issued["reg"]
    police_setting("LIFE_WARNING_DAYS", [10])
    assert settings_store.get_value("LIFE_WARNING_DAYS") == [10]
    assert jobs.end_of_life(reg.economic_life_end - timedelta(days=30))["warned"] == 0
    assert jobs.end_of_life(reg.economic_life_end - timedelta(days=10))["warned"] == 1
