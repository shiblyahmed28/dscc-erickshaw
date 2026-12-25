# ruff: noqa: F811  (fixtures are imported and used by name)
"""X16: the part-number match and the chip check at the inspection are switches."""

import pytest

from apps.compliance import serials, services
from apps.compliance.tests.helpers import all_parts_match
from apps.compliance.tests.test_fitness import (  # noqa: F401  (fixtures and helpers)
    case,
    fees_on,
    object_store,
    seeded,
)
from apps.compliance.tests.test_x54_parts import answer, chassis, ticked  # noqa: F401
from apps.compliance.tests.test_x132_chip import _keys, chip, ready  # noqa: F401
from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db


def switch(key: str, on: bool) -> None:
    settings_store.save_current(key, on, group="chassis", actor=None, reason="test")


def test_with_the_serials_switch_off_the_inspection_page_is_given_no_parts_to_answer(case, chassis):
    """X16 (audit): the page decides what to ask from `serial_checks`; off, it asks for none."""
    from rest_framework.test import APIClient

    insp = ticked(case)
    client = APIClient()
    client.force_authenticate(case["police_inspector"])
    url = f"/api/v1/compliance/inspections/{insp.pk}/"
    assert client.get(url).json()["serial_checks"] != []
    switch("CHASSIS_PROTECT_INSPECTION_SERIALS", False)
    assert client.get(url).json()["serial_checks"] == []


def finish(case, insp):
    return services.complete_inspection(actor=case["police_inspector"], inspection=insp)


def test_with_the_serials_switch_off_unanswered_parts_do_not_block_a_pass(case, chassis):
    insp = ticked(case)
    with pytest.raises(BusinessRuleError) as e:  # on: every recorded part must be answered
        finish(case, insp)
    assert e.value.code == "INSPECTION_SERIALS_REQUIRED"
    switch("CHASSIS_PROTECT_INSPECTION_SERIALS", False)
    assert finish(case, insp).result == "PASS"


def test_with_the_serials_switch_off_a_differing_part_no_longer_fails_the_inspection(case, chassis):
    insp = ticked(case)
    answer(case, insp, {**all_parts_match(insp), "controller": False})
    switch("CHASSIS_PROTECT_INSPECTION_SERIALS", False)
    done = finish(case, insp)
    assert done.result == "PASS"
    assert not EventLog.objects.filter(code="chassis.mismatch").exists()


def test_with_the_chip_switch_off_a_chip_that_was_not_tapped_does_not_block(case, chassis, chip):
    insp = ready(case)
    with pytest.raises(BusinessRuleError) as e:
        finish(case, insp)
    assert e.value.code == "INSPECTION_CHIP_REQUIRED"
    switch("CHASSIS_PROTECT_CHIP", False)
    assert finish(case, insp).result == "PASS"


def test_with_the_chip_switch_off_a_chip_that_was_read_and_failed_still_fails_it(
    case, chassis, chip
):
    """A bad read is evidence, not a missing read: only the *requirement* is switched off."""
    from apps.compliance.tests.test_x132_chip import spare, tap

    insp = ready(case)
    other = spare(case)
    tap(case, insp, other)  # a chip of nothing here: the check fails and is recorded
    switch("CHASSIS_PROTECT_CHIP", False)
    assert finish(case, insp).result == "FAIL"


@pytest.fixture
def typed(case):
    """The applicant typed the chassis number: the master does not know it."""
    vehicle = case["vehicle"]
    vehicle.chassis_master = None
    vehicle.chassis_source = "MANUAL"
    vehicle.save()
    return vehicle


@pytest.mark.parametrize("switched_on", [True, False])
def test_a_typed_chassis_number_that_differs_fails_the_inspection(case, typed, switched_on):
    switch("CHASSIS_PROTECT_INSPECTION_SERIALS", switched_on)
    insp = ticked(case)
    assert [r["key"] for r in serials.required(insp)] == ["chassis_no"]
    with pytest.raises(BusinessRuleError) as e:  # the question must be answered
        finish(case, insp)
    assert e.value.code == "INSPECTION_SERIALS_REQUIRED"
    answer(case, insp, {"chassis_no": False})
    done = finish(case, insp)
    assert done.result == "FAIL"
    assert done.defects_summary == "Chassis number does not match the record"
    assert EventLog.objects.filter(code="chassis.mismatch").exists()


def test_a_typed_chassis_number_that_matches_passes(case, typed):
    insp = ticked(case)
    answer(case, insp, {"chassis_no": True})
    assert finish(case, insp).result == "PASS"


def test_with_the_chip_switch_off_the_page_still_offers_the_tap(case, chassis, chip):
    from apps.tags import chips

    insp = ready(case)
    assert chips.inspection_state(insp) == {"required": True, "present": True, "result": None}
    switch("CHASSIS_PROTECT_CHIP", False)
    assert chips.inspection_state(insp) == {"required": False, "present": True, "result": None}
