# ruff: noqa: F811  (fixtures are imported and used by name)
"""X1.1: S1 (a citizen step never reveals another person), S2 (a citizen cannot attach a vehicle
that is not theirs), the step throttle, and a draft whose drivers step was never saved."""

from typing import Any

import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.fleet.tests.factories import make_row_vehicle
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow.models import Application
from apps.workflow.tests import factories as f

from .conftest import api
from .test_application import C, citizen, fill, start  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def _no_leak(body, *secrets):
    text = str(body)
    for s in secrets:
        assert s not in text, s


def _neutral(errors):
    assert errors and all(e["code"] == "CITIZEN_NEUTRAL_REFUSAL" for e in errors), errors
    assert all("data" not in e for e in errors)


# ------------------------------------------------------------------ S1


def test_s1_a_new_driver_with_a_known_nid_gets_only_the_neutral_message(citizen, world):
    nid = fake_nid()
    other = make_person(world.actor, nid=nid, name_bn="গোপন মানুষ")
    app_id, _ = start(citizen)
    person = f.person_input(nid=nid, name_bn="চালক")
    r = api(citizen).put(
        f"{C}applications/{app_id}/steps/drivers/",
        {"drivers": [{"shift": "DAY", "who": "new", "person": person}]},
        format="json",
    )
    assert r.status_code == 200
    _neutral(r.json()["errors"])
    _no_leak(r.json(), str(other.pk), "গোপন মানুষ", "PERSON_EXISTS")


def test_s1_a_citizen_cannot_name_an_existing_person_by_id(citizen, world):
    other = make_person(world.actor, name_bn="অন্য কেউ")
    app_id, _ = start(citizen)
    r = api(citizen).put(
        f"{C}applications/{app_id}/steps/drivers/",
        {"drivers": [{"shift": "DAY", "who": "existing", "person_id": str(other.pk)}]},
        format="json",
    )
    _neutral(r.json()["errors"])
    _no_leak(r.json(), "অন্য কেউ", other.nid_last4 or "-")
    # an unknown id gives the same answer, so ids cannot be probed
    r2 = api(citizen).put(
        f"{C}applications/{app_id}/steps/drivers/",
        {
            "drivers": [
                {
                    "shift": "DAY",
                    "who": "existing",
                    "person_id": "00000000-0000-0000-0000-000000000001",
                }
            ]
        },
        format="json",
    )
    assert r2.json()["errors"] == r.json()["errors"]


def test_s1_the_citizen_may_name_their_own_person(citizen, world):
    app_id, _ = start(citizen)
    r = api(citizen).put(
        f"{C}applications/{app_id}/steps/drivers/",
        {"drivers": [{"shift": "DAY", "who": "existing", "person_id": str(citizen.person_id)}]},
        format="json",
    )
    assert r.json()["errors"] == []


def test_s1_staff_still_see_the_person_who_has_the_nid(world):
    from apps.workflow import services

    nid = fake_nid()
    other = make_person(world.actor, nid=nid, name_bn="জানা মানুষ")
    app = world.draft()
    _, result = services.save_step(
        actor=world.actor,
        application=app,
        step="drivers",
        data={"drivers": [{"shift": "DAY", "who": "new", "person": f.person_input(nid=nid)}]},
    )
    exists = [e for e in result.errors if e["code"] == "PERSON_EXISTS"]
    assert exists and exists[0]["data"]["person_id"] == str(other.pk)


# ------------------------------------------------------------------ S2


def test_s2_a_citizen_cannot_pick_an_existing_vehicle(citizen, world):
    vehicle = make_row_vehicle(op_zone=world.zone)
    app_id, _ = start(citizen)
    r = api(citizen).put(
        f"{C}applications/{app_id}/steps/vehicle/",
        {"mode": "existing", "vehicle_id": str(vehicle.pk)},
        format="json",
    )
    _neutral(r.json()["errors"])
    _no_leak(r.json(), vehicle.chassis_no, vehicle.motor_no)


def test_s2_submit_refuses_a_foreign_vehicle_saved_before_the_fix(citizen, world):
    vehicle = make_row_vehicle(op_zone=world.zone)
    c = api(citizen)
    app_id, _ = start(citizen)
    fill(c, app_id, world, citizen)
    app = Application.objects.get(pk=app_id)
    form = dict(app.form_data)
    form["vehicle"] = {"mode": "existing", "vehicle_id": str(vehicle.pk)}
    Application.objects.filter(pk=app_id).update(form_data=form)
    r = c.post(f"{C}applications/{app_id}/submit/")
    assert r.status_code == 422
    _no_leak(r.json(), vehicle.chassis_no)
    # the submit check itself is neutral for a citizen too (a step re-check runs first above)
    from apps.core.exceptions import BusinessRuleError
    from apps.workflow import services

    with pytest.raises(BusinessRuleError) as e:
        services._check_vehicle_belongs(app, vehicle, app.applicant_person)
    assert e.value.code == "CITIZEN_NEUTRAL_REFUSAL"


def test_s2_the_counter_may_use_the_owners_own_vehicle_but_not_someone_elses(world):
    from apps.fleet.models import VehicleOwnership, open_period
    from apps.workflow import services

    owner = make_person(world.actor, name_bn="মালিক")
    stranger = make_person(world.actor, name_bn="অপরিচিত")
    mine = make_row_vehicle(op_zone=world.zone)
    VehicleOwnership.objects.create(
        vehicle=mine, person=owner, period=open_period(), acquired_by="MIGRATION"
    )
    theirs = make_row_vehicle(op_zone=world.zone)
    VehicleOwnership.objects.create(
        vehicle=theirs, person=stranger, period=open_period(), acquired_by="MIGRATION"
    )
    app = world.draft("REGULARISE")
    services.save_step(
        actor=world.actor,
        application=app,
        step="owner",
        data={"mode": "existing", "person_id": str(owner.pk)},
    )
    app.refresh_from_db()
    _, ok = services.save_step(
        actor=world.actor,
        application=app,
        step="vehicle",
        data={"mode": "existing", "vehicle_id": str(mine.pk)},
    )
    assert ok.errors == []
    _, bad = services.save_step(
        actor=world.actor,
        application=app,
        step="vehicle",
        data={"mode": "existing", "vehicle_id": str(theirs.pk)},
    )
    assert [e["code"] for e in bad.errors] == ["VEHICLE_NOT_OWNERS"]
    from apps.core.exceptions import BusinessRuleError

    with pytest.raises(BusinessRuleError) as e:
        services._check_vehicle_belongs(app, theirs, owner)
    assert e.value.code == "VEHICLE_NOT_OWNERS"


# ------------------------------------------------------------------ throttle


@override_settings(CITIZEN_STEP_RATE="3/min")
def test_the_step_call_is_throttled_with_a_neutral_429(citizen):
    app_id, _ = start(citizen)
    c = api(citizen)
    codes = [
        c.put(
            f"{C}applications/{app_id}/steps/drivers/", {"drivers": []}, format="json"
        ).status_code
        for _ in range(4)
    ]
    assert codes == [200, 200, 200, 429]
    last = c.put(f"{C}applications/{app_id}/steps/drivers/", {"drivers": []}, format="json")
    assert last.json()["code"] == "throttled"


def test_the_default_throttles_are_set_from_settings():
    from django.conf import settings

    rf: dict[str, Any] = settings.REST_FRAMEWORK
    assert rf["DEFAULT_THROTTLE_CLASSES"]
    assert rf["DEFAULT_THROTTLE_RATES"]["user"] == settings.API_RATE_USER
    assert rf["DEFAULT_THROTTLE_RATES"]["anon"] == settings.API_RATE_ANON


# ------------------------------------------------------------------ missing drivers key


def test_a_drivers_step_without_the_key_is_no_change_and_submit_works(citizen, world):
    c = api(citizen)
    app_id, _ = start(citizen)
    fill(c, app_id, world, citizen)
    r = c.put(f"{C}applications/{app_id}/steps/drivers/", {}, format="json")
    assert r.status_code == 200 and r.json()["errors"] == []
    app = Application.objects.get(pk=app_id)
    form = dict(app.form_data)
    form.pop("drivers", None)
    Application.objects.filter(pk=app_id).update(form_data=form)
    done = c.post(f"{C}applications/{app_id}/submit/")
    assert done.status_code == 200, done.content
