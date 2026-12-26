# ruff: noqa: F811  (fixtures are imported and used by name)
"""M7.1-3: an inspector's chassis tap in the app is the inspection's chip check, freeze and all."""

import pytest
from rest_framework.test import APIClient

from apps.compliance.tests.conftest import _rules  # noqa: F401
from apps.compliance.tests.test_fitness import (  # noqa: F401  (fixtures)
    case,
    fees_on,
    object_store,
    seeded,
)
from apps.compliance.tests.test_x54_parts import chassis  # noqa: F401
from apps.compliance.tests.test_x132_chip import _keys, chip, ready, spare  # noqa: F401
from apps.fleet.models import ChassisMaster
from apps.tags import chips, simulator
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db


def tap(user, insp, url):
    c = APIClient()
    c.force_authenticate(user)
    r = c.post(
        f"/api/v1/mobile/vehicles/{insp.vehicle_id}/tags/",
        {"step": "chassis", "url": url},
        format="json",
    )
    assert r.status_code == 200, r.data
    return r.data


def recorded(insp):
    insp.refresh_from_db()
    return (insp.verification or {}).get(chips.VERIFICATION_KEY)


def test_a_foreign_chip_freezes_the_chassis(case, chassis, chip):
    insp = ready(case)
    data = tap(case["police_inspector"], insp, simulator.tap(spare(case)))
    assert data["level"]["code"] == "FAILED"
    assert "চেসিস স্থগিত" in data["steps"][1]["text_bn"]
    assert recorded(insp)["outcome"] == "FAIL"
    assert ChassisMaster.objects.get(pk=chassis.pk).frozen_at is not None


def test_the_right_chip_is_recorded_as_a_pass_and_a_later_tap_is_a_road_check(case, chassis, chip):
    insp = ready(case)
    data = tap(case["police_inspector"], insp, simulator.tap(chip))
    assert data["steps"][1]["status"]["code"] == "PASS"
    first = recorded(insp)
    assert first["outcome"] == "PASS"
    again = tap(case["police_inspector"], insp, simulator.tap(chip))
    assert again["steps"][1]["status"]["code"] == "PASS" and recorded(insp) == first


def test_another_inspectors_tap_does_not_touch_the_inspection(case, chassis, chip, person):
    insp = ready(case)
    tap(person("cro"), insp, simulator.tap(spare(case)))
    assert recorded(insp) is None
    assert ChassisMaster.objects.get(pk=chassis.pk).frozen_at is None
