# ruff: noqa: F811  (fixtures are imported and used by name)
"""X5.4: another vehicle with the same chassis or motor number freezes the chassis at submission."""

import pytest

from apps.core.models import EventLog
from apps.fleet.models import ChassisMaster, Vehicle

from .. import approvals, services
from .test_chassis_selection import a_chassis, pick, submit, walk
from .test_engine import masters, open_task, person, world  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db


def test_a_vehicle_with_the_same_motor_number_freezes_the_chassis(world):
    from apps.fleet.tests.factories import make_row_vehicle

    chassis = a_chassis(world, "DUP-1001", "DUP-M1001")
    other = make_row_vehicle()
    Vehicle.objects.filter(pk=other.pk).update(motor_no="DUPM1001", status="REGISTERED")
    app = submit(world, pick(chassis))
    chassis.refresh_from_db()
    assert app.vehicle is None and "DUPLICATE_MOTOR" in app.flags
    assert chassis.frozen_at is not None and chassis.freeze_reason == "DUPLICATE_SERIAL"
    assert chassis.status == "AVAILABLE"
    event = EventLog.objects.get(code="chassis.suspicious_attempt")
    assert event.payload == {"chassis": str(chassis.pk), "reason": "DUPLICATE_SERIAL"}


def test_the_draft_a_rejected_application_left_does_not_freeze_its_own_chassis(
    world, person, django_capture_on_commit_callbacks
):
    chassis = a_chassis(world, "DUP-2001", "DUP-M2001")
    app, officer = walk(
        world, person, django_capture_on_commit_callbacks, pick(chassis), last=False
    )
    approvals.reject(
        actor=officer,
        task=open_task(app, "cro"),
        reason_bn="কারণ " * 6,
        reason_en="Not acceptable, too many issues found.",
    )
    services.submit_application(
        actor=world.actor, application=world.fill(world.draft(), vehicle=pick(chassis))
    )
    assert ChassisMaster.objects.get(pk=chassis.pk).frozen_at is None


def test_a_frozen_chassis_fails_the_chassis_check(world):
    from apps.fleet import protection

    from .. import checks

    chassis = a_chassis(world, "DUP-3001", "DUP-M3001")
    app = submit(world, pick(chassis))
    protection.freeze(chassis_id=chassis.pk, reason="DUPLICATE_SERIAL")
    app.vehicle.refresh_from_db()
    result, detail = checks._chassis_free(app)
    assert result == "FAIL" and detail["reason"] == "frozen"
