# ruff: noqa: F811  (fixtures are imported and used by name)
"""X5.4: the part numbers the manufacturer recorded are matched at the first inspection."""

import pytest

from apps.compliance import serials, services
from apps.compliance.models import FitnessCertificate
from apps.compliance.tests.helpers import all_parts_match
from apps.compliance.tests.test_fitness import (  # noqa: F401  (fixtures and helpers)
    case,
    fees_on,
    object_store,
    seeded,
)
from apps.compliance.tests.test_w62 import TICKS, _fill, _start
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.fleet.models import Battery, ChassisMaster
from apps.fleet.services import normalise_serial
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def chassis(case):
    """The application's vehicle, made from a chassis with all four part numbers."""
    vehicle = case["vehicle"]
    row = ChassisMaster.objects.get(vehicles__pk=vehicle.pk)
    row.controller_no = "CT-77"
    row.speedometer_no = "SP-77"
    row.save()
    Battery.objects.update_or_create(chassis=row, defaults={"serial_no": "BAT-77", "count": 1})
    assert normalise_serial(row.motor_no)
    return row


def ticked(case):
    insp = _start(case)
    _fill(case, insp)
    services.record_verification(
        actor=case["police_inspector"], inspection=insp, verification=TICKS
    )
    return insp


def answer(case, insp, matches):
    services.record_verification(
        actor=case["police_inspector"], inspection=insp, serial_matches=matches
    )


def test_each_recorded_number_is_listed_and_a_pass_needs_every_answer(case, chassis):
    insp = ticked(case)
    assert [(r["key"], r["matches"]) for r in serials.checks(insp)] == [
        ("motor", None),
        ("controller", None),
        ("battery", None),
        ("speedometer", None),
    ]
    answer(case, insp, {"motor": True, "controller": True, "battery": True})
    with pytest.raises(BusinessRuleError) as e:
        services.complete_inspection(actor=case["police_inspector"], inspection=insp)
    assert e.value.code == "INSPECTION_SERIALS_REQUIRED"
    answer(case, insp, {"speedometer": True})
    done = services.complete_inspection(actor=case["police_inspector"], inspection=insp)
    assert done.result == "PASS"
    assert not EventLog.objects.filter(code="chassis.mismatch").exists()


def test_a_number_that_does_not_match_fails_the_inspection_and_alerts(
    case, chassis, django_capture_on_commit_callbacks
):
    insp = ticked(case)
    answer(case, insp, {**all_parts_match(insp), "controller": False})
    with django_capture_on_commit_callbacks(execute=True):
        done = services.complete_inspection(actor=case["police_inspector"], inspection=insp)
    assert done.result == "FAIL" and "Controller serial does not match" in done.defects_summary
    assert not FitnessCertificate.objects.filter(inspection=done).exists()
    event = EventLog.objects.get(code="chassis.mismatch")
    assert event.payload["parts"] == ["controller"]
    assert event.payload["chassis"] == str(chassis.pk)


def test_only_a_recorded_part_can_be_answered(case, chassis):
    chassis.speedometer_no = ""
    chassis.save()
    insp = ticked(case)
    assert "speedometer" not in [r["key"] for r in serials.checks(insp)]
    with pytest.raises(BusinessRuleError):
        answer(case, insp, {"speedometer": True})


def test_the_defect_notice_never_shows_the_recorded_number(case, chassis, monkeypatch):
    from apps.core import pdf

    seen: list[dict] = []
    original = pdf.render

    def render(template, context, **kwargs):
        seen.append(context)
        return original(template, context, **kwargs)

    monkeypatch.setattr(pdf, "render", render)
    insp = ticked(case)
    answer(case, insp, {**all_parts_match(insp), "controller": False})
    services.complete_inspection(actor=case["police_inspector"], inspection=insp)
    notice = str(seen[-1]["failed"])
    assert "Controller serial does not match" in notice and "CT-77" not in notice
