# ruff: noqa: F811
"""Audit X1 (X1.2 gaps): no future-dated garage links through the API; the vehicle page moves a
vehicle only to an approved garage; ending one application never closes another's place; a typed
garage is validated at the step (never a 500); a rounded map pin does not move a garage; a
citizen's garage refusal is neutral."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.fleet.models import VehicleGarage
from apps.fleet.tests.factories import make_garage, make_row_vehicle
from apps.geo import place_services
from apps.geo.enums import GarageStatus
from apps.workflow import services, steps, transitions
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application
from apps.workflow.tests import factories as f
from apps.workflow.tests.test_engine import masters, person, submitted, world  # noqa: F401
from apps.workflow.tests.test_x12_garage import a_place, garage_of, open_links

pytestmark = pytest.mark.django_db


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def assign(user, vehicle, garage, **extra):
    return api(user).post(
        f"/api/v1/fleet/vehicles/{vehicle.pk}/assign-garage/",
        {"garage": str(garage.pk), **extra},
        format="json",
    )


def test_the_api_ignores_a_start_date_so_capacity_counts_the_new_link(world, person):
    admin = person("dscc_admin", scope="ALL")
    garage = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=1)
    first, second = make_row_vehicle(op_zone=world.zone), make_row_vehicle(op_zone=world.zone)
    later = (timezone.localdate() + timedelta(days=400)).isoformat()
    assert assign(admin, first, garage, start=later).status_code == 200
    link = VehicleGarage.objects.get(vehicle=first)
    assert link.period.lower == timezone.localdate()
    res = assign(admin, second, garage, start=later)
    assert res.status_code == 422 and res.json()["code"] == "GARAGE_AT_CAPACITY"


@pytest.mark.parametrize("status", [GarageStatus.PENDING, "INACTIVE"])
def test_the_vehicle_page_moves_a_vehicle_only_to_an_approved_garage(world, person, status):
    admin = person("dscc_admin", scope="ALL")
    if status == "INACTIVE":
        garage = make_garage(world.ward, status=GarageStatus.APPROVED, is_active=False)
    else:
        garage = make_garage(world.ward, status=status)
    vehicle = make_row_vehicle(op_zone=world.zone)
    res = assign(admin, vehicle, garage)
    assert res.status_code == 422 and res.json()["code"] == "GARAGE_NOT_USABLE", res.content
    assert not VehicleGarage.objects.filter(vehicle=vehicle).exists()


def test_ending_one_application_keeps_the_place_of_another_open_one(world):
    first = submitted(world)
    garage = garage_of(first)
    other = Application.objects.create(
        type="NEW", vehicle=first.vehicle, op_zone=world.zone, state=S.DRAFT, channel="COUNTER"
    )
    transitions.set_state(other, S.WITHDRAWN, actor=world.actor, note="duplicate")
    assert open_links(first).filter(garage=garage).exists()
    # and when the last open application on the vehicle ends, the place is freed as before
    services.withdraw_draft(
        actor=world.actor, application=first, reason="not wanted", allowed=(first.state,)
    )
    assert not open_links(first).exists()


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("capacity", "abc"),
        ("capacity", -1),
        ("charging_licence_valid_to", "x"),
        ("name_en", "N" * 400),
        ("charging_licence_no", "L" * 90),
        ("area", "not-an-id"),
    ],
)
def test_a_bad_typed_garage_is_a_step_error_never_a_crash(world, key, value):
    app = world.draft()
    data = f.zone_garage(world.zone)
    data["garage"] = {"mode": "new", "garage": {**data["garage"].get("garage", {}), key: value}}
    if "name_bn" not in data["garage"]["garage"]:
        point = world.ward.boundary.point_on_surface
        data["garage"]["garage"] = {
            "name_bn": "গ্যারেজ", "name_en": "G", "lon": point.x, "lat": point.y, key: value
        }  # fmt: skip
    _, result = services.save_step(
        actor=world.actor, application=app, step="zone_garage", data=data
    )
    assert f"garage.{key}" in [e["field"] for e in result.errors], result.errors


def test_a_rounded_pin_does_not_move_the_garage(world):
    garage = a_place(world.actor, world.ward)
    lon, lat = round(garage.location.x, 6), round(garage.location.y, 6)
    ward = garage.ward
    garage.ward_overridden = True
    garage.save(update_fields=["ward_overridden"])
    changed = place_services.update_place(
        actor=world.actor, obj=garage, kind="garage", lon=lon, lat=lat
    )
    assert changed.ward_overridden is True and changed.ward == ward


@pytest.mark.parametrize("state", ["PENDING", "FULL", "UNKNOWN"])
def test_a_citizen_garage_refusal_is_neutral(world, state):
    from apps.fleet import services as fleet_services

    if state == "UNKNOWN":
        garage_id = "00000000-0000-0000-0000-000000000000"
    elif state == "FULL":
        full = make_garage(world.ward, status=GarageStatus.APPROVED, capacity=1)
        fleet_services.assign_garage(
            actor=world.actor, vehicle=make_row_vehicle(), garage_id=full.pk
        )
        garage_id = str(full.pk)
    else:
        garage_id = str(make_garage(world.ward, status=GarageStatus.PENDING).pk)
    app = world.draft()
    app.channel = "ONLINE"
    data = f.zone_garage(world.zone, garage={"mode": "existing", "garage_id": garage_id})
    result = steps.validate_zone_garage(app, data)
    codes = {e["code"] for e in result.errors if e["field"].startswith("garage")}
    assert codes == {steps.NEUTRAL_REFUSAL}


def test_two_new_drivers_with_one_nid_are_refused_at_the_step(world):
    from apps.person.tests.factories import fake_nid

    nid = fake_nid()
    driver = {
        "name_bn": "চালক", "name_en": "DRIVER", "date_of_birth": "1990-01-01", "gender": "MALE",
        "nid": nid,
    }  # fmt: skip
    result = steps.validate_drivers(
        world.draft(),
        {
            "drivers": [
                {"shift": "DAY", "who": "new", "person": dict(driver)},
                {"shift": "NIGHT", "who": "new", "person": dict(driver)},
            ]
        },
    )
    assert "DRIVER_DUPLICATE" in [e["code"] for e in result.errors], result.errors
