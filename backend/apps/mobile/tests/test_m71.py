# ruff: noqa: F811  (fixtures are imported and used by name)
"""M7.1: the officer app's taps of a plate and a chassis chip."""

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from apps.core.models import EventLog
from apps.fleet.models import ChassisMaster
from apps.tags import plates, simulator
from apps.tags.enums import TagKind
from apps.tags.tests.test_plates import (  # noqa: F401  (fixtures)
    arrive,
    chassis_chip_of,
    desk,
    fees,
    issued,
    tags,
)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db


def client(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def officer(person):
    return person("cro")


@pytest.fixture
def smart(issued, desk, tags):
    """A registration whose plate has its tags; its vehicle has no chassis chip yet."""
    order = plates.create_order(actor=desk, registration=issued)
    arrive(desk, order)
    return issued


def base(reg) -> str:
    return f"/api/v1/mobile/vehicles/{reg.vehicle_id}/tags/"


def send(user, reg, step, url):
    return client(user).post(base(reg), {"step": step, "url": url}, format="json")


def simulated(user, reg, step, kind="good") -> str:
    r = client(user).post(base(reg) + "simulate/", {"step": step, "tap": kind}, format="json")
    assert r.status_code == 200, r.data
    return str(r.data["url"])


def steps(data) -> dict[str, str]:
    return {s["key"]: s["status"]["code"] for s in data["steps"]}


def test_the_plate_then_the_chip_raise_the_level(smart, desk, officer):
    chassis_chip_of(smart, desk)
    first = client(officer).get(base(smart)).data
    assert first["level"]["code"] == "QR_ONLY"
    assert steps(first) == {"plate": "WAITING", "chassis": "WAITING"}

    plate = send(officer, smart, "plate", simulated(officer, smart, "plate"))
    assert plate.status_code == 200, plate.data
    assert plate.data["level"]["code"] == "PLATE"
    both = send(officer, smart, "chassis", simulated(officer, smart, "chassis"))
    assert both.data["level"]["code"] == "VEHICLE"
    assert steps(both.data) == {"plate": "PASS", "chassis": "PASS"}
    # opening the screen again starts a new check
    assert client(officer).get(base(smart)).data["level"]["code"] == "QR_ONLY"


def test_a_vehicle_without_a_chip_says_so(smart, officer):
    data = client(officer).get(base(smart)).data
    assert steps(data)["chassis"] == "NONE" and data["steps"][1]["can_tap"] is False
    done = send(officer, smart, "plate", simulated(officer, smart, "plate")).data
    assert done["level"]["code"] == "PLATE_NO_CHIP"


def test_the_same_tap_again_proves_nothing_and_keeps_what_was_found(smart, officer):
    url = simulated(officer, smart, "plate")
    assert send(officer, smart, "plate", url).data["level"]["code"] == "PLATE_NO_CHIP"
    again = send(officer, smart, "plate", url).data
    assert steps(again)["plate"] == "RETRY"
    assert "একই ট্যাপ আবার" in again["steps"][0]["text_bn"]
    assert again["level"]["code"] == "PLATE_NO_CHIP"


def test_another_vehicles_chip_is_a_mismatch_and_alerts(
    smart, desk, officer, django_capture_on_commit_callbacks
):
    chassis_chip_of(smart, desk)
    other = simulator.make_batch(actor=desk, kind=TagKind.CHASSIS_CHIP, quantity=1).tags.get()
    with django_capture_on_commit_callbacks(execute=True):
        data = send(officer, smart, "chassis", simulator.tap(other)).data
    assert data["level"]["code"] == "FAILED" and steps(data)["chassis"] == "FAIL"
    assert data["steps"][1]["text_bn"]
    assert EventLog.objects.filter(code="chassis.chip_mismatch").exists()
    # at the roadside nothing is frozen; the inspection does that
    assert not ChassisMaster.objects.filter(frozen_at__isnull=False).exists()


def test_only_with_the_right_and_only_a_vehicle_the_officer_may_open(smart, person, officer):
    assert client(person("report_viewer")).get(base(smart)).status_code == 403
    missing = "/api/v1/mobile/vehicles/00000000-0000-0000-0000-000000000000/tags/"
    assert client(officer).get(missing).status_code == 404
    assert APIClient().get(base(smart)).status_code == 401


def test_the_profile_offers_the_check_when_there_is_something_to_tap(issued, desk, tags, officer):
    profile = f"/api/v1/mobile/profile/vehicle/{issued.vehicle_id}/"
    assert client(officer).get(profile).data["actions"]["check_tags"] is False
    arrive(desk, plates.create_order(actor=desk, registration=issued))
    assert client(officer).get(profile).data["actions"]["check_tags"] is True


def test_an_old_plate_is_refused_and_a_wrong_step_too(issued, officer):
    r = send(officer, issued, "plate", "https://x.test/t/plate?k=1")
    assert r.status_code == 422 or r.status_code == 400, r.data
    assert r.data["code"] == "PLATE_NOT_SMART"
    assert send(officer, issued, "wheel", "https://x.test").status_code == 400


def test_no_simulator_where_it_is_switched_off(smart, officer):
    with override_settings(TAG_SIMULATOR_ENABLED=False):
        r = client(officer).post(
            base(smart) + "simulate/", {"step": "plate", "tap": "good"}, format="json"
        )
        assert r.data["code"] == "TAG_SIMULATOR_OFF"
        assert client(officer).get(base(smart)).data["simulator"] is False
