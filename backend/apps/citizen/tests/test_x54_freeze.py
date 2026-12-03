# ruff: noqa: F811  (fixtures are imported and used by name)
"""X5.4: after repeated wrong codes the citizen still hears exactly the same thing."""

import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.core.models import EventLog

from .test_application import citizen, start  # noqa: F401  (fixtures)
from .test_x22_chassis_claim import check, sold

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


@override_settings(CHASSIS_LOOKUP_RATE="100/min")
def test_five_wrong_codes_freeze_and_the_right_code_answers_like_a_wrong_one(citizen, world):
    chassis = sold(world, "FRZ-1001", "FRZ-M1001")
    wrong = [check(citizen, "FRZ-1001", "WRONG-CODE") for _ in range(5)]
    right = check(citizen, "FRZ-1001", "SALE-4711")
    unknown = check(citizen, "FRZ-9999", "SALE-4711")
    answers = [*wrong, right, unknown]
    assert {r.status_code for r in answers} == {200}
    assert len({str(r.json()) for r in answers}) == 1
    chassis.refresh_from_db()
    assert chassis.frozen_at is not None
    assert EventLog.objects.filter(code="chassis.suspicious_attempt").count() == 1
