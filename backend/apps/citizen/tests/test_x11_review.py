# ruff: noqa: F811  (fixtures are imported and used by name)
"""Regression tests for the independent review of X1.1 (Refs: X1.1 review)."""

from typing import Any

import pytest
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.fleet.models import VehicleOwnership, open_period
from apps.fleet.tests.factories import make_row_vehicle
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow import services, steps
from apps.workflow.models import Application
from apps.workflow.tests import factories as f
from apps.workflow.tests.test_chassis_selection import a_chassis

from .conftest import api
from .test_application import C, citizen, fill, start  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def put_step(user, app_id, step, body):
    return api(user).put(f"{C}applications/{app_id}/steps/{step}/", body, format="json")


def driver(shift="DAY", **over: Any):
    return {"shift": shift, "who": "new", "person": f.person_input(nid=fake_nid(), **over)}


# H1 -------------------------------------------------------------------------------------------


def test_h1_a_body_without_the_drivers_key_keeps_the_saved_drivers(citizen):
    app_id, _ = start(citizen)
    saved = put_step(citizen, app_id, "drivers", {"drivers": [{"shift": "DAY", "who": "owner"}]})
    assert saved.json()["errors"] == []
    assert put_step(citizen, app_id, "drivers", {}).status_code == 200
    stored = Application.objects.get(pk=app_id).form_data["drivers"]["drivers"]
    assert [(d["shift"], d["who"]) for d in stored] == [("DAY", "owner")]


def test_h1_a_counter_draft_keeps_them_too(world):
    app = world.draft()
    app, _first = services.save_step(
        actor=world.actor, application=app, step="drivers", data=f.drivers_two()
    )
    before = app.form_data["drivers"]["drivers"]
    assert before
    app, _ = services.save_step(actor=world.actor, application=app, step="drivers", data={})
    assert [(d["shift"], d["who"]) for d in app.form_data["drivers"]["drivers"]] == [
        (d["shift"], d["who"]) for d in before
    ]


# H2 -------------------------------------------------------------------------------------------


def test_h2_the_citizen_chassis_search_needs_the_whole_number_and_shows_little(citizen, world):
    a_chassis(world, "SRCH-1001", "SM-1001")
    c = api(citizen)
    for term in ("srch", "SRCH-100", "SM-1001", "1001"):
        assert c.get(C + "chassis/", {"q": term}).json()["results"] == [], term
    [row] = c.get(C + "chassis/", {"q": "srch-1001"}).json()["results"]
    assert row["chassis_no"] == "SRCH1001" and row["selectable"]
    assert row["motor_no"] == "" and row["reason"] == ""


def test_h2_a_blocked_chassis_is_invisible_to_a_citizen(citizen, world):
    from apps.fleet import chassis_services as cs

    one = a_chassis(world, "BLK-1001", "BM-1001")
    cs.block_chassis(actor=world.actor, chassis=one, reason="x")
    assert api(citizen).get(C + "chassis/", {"q": "BLK1001"}).json()["results"] == []


# H3 -------------------------------------------------------------------------------------------


def test_h3_picking_a_chassis_that_cannot_be_used_says_nothing_about_it(citizen, world):
    from apps.fleet import chassis_services as cs

    blocked = a_chassis(world, "BLK-2002", "BM-2002")
    cs.block_chassis(actor=world.actor, chassis=blocked, reason="x")
    app_id, _ = start(citizen)
    answers = []
    for chassis_id in (str(blocked.pk), "00000000-0000-0000-0000-000000000001"):
        r = put_step(
            citizen,
            app_id,
            "vehicle",
            {"mode": "new", "chassis_master_id": chassis_id, "vehicle": {}},
        )
        assert [e["code"] for e in r.json()["errors"]] == ["CITIZEN_NEUTRAL_REFUSAL"]
        assert "BLK2002" not in str(r.json()) and "BM2002" not in str(r.json())
        answers.append(r.json()["errors"])
    assert answers[0] == answers[1]


def test_h3_a_duplicate_number_never_reveals_the_other_vehicle(citizen, world):
    other = make_row_vehicle(op_zone=world.zone)
    app_id, _ = start(citizen)
    body = f.vehicle_new(world.model.pk, chassis_no=other.chassis_no, motor_no=other.motor_no)
    r = put_step(citizen, app_id, "vehicle", body)
    text = str(r.json())
    assert str(other.pk) not in text and "DUPLICATE_CHASSIS" not in text
    stored = Application.objects.get(pk=app_id).form_data["vehicle"]
    assert stored["duplicate_vehicle_ids"] == [str(other.pk)]  # officers still see it
    detail = api(citizen).get(f"{C}applications/{app_id}/")
    assert str(other.pk) not in str(detail.json()) and "DUPLICATE_" not in str(detail.json())


def test_h3_a_manual_number_from_the_master_is_refused_neutrally(citizen, world):
    one = a_chassis(world, "MAN-3003", "MM-3003")
    app_id, _ = start(citizen)
    body = f.vehicle_new(world.model.pk, chassis_no=one.chassis_no, motor_no="OTHER-1")
    r = put_step(citizen, app_id, "vehicle", body)
    codes = [e["code"] for e in r.json()["errors"]]
    assert "CHASSIS_IN_MASTER" not in codes and "CITIZEN_NEUTRAL_REFUSAL" in codes


# M2 (M1, the compose pass-through, is checked with `docker compose config`: the backend
# container does not mount the compose files) -------------------------------------------


@pytest.mark.parametrize(
    ("view_name", "method"),
    [("ProfileView", "PATCH"), ("ApplicationListView", "GET")],
)
def test_m2_no_citizen_call_is_left_without_a_throttle(view_name, method):
    from types import SimpleNamespace

    from apps.citizen import views

    view = getattr(views, view_name)()
    view.request = SimpleNamespace(method=method)
    assert view.get_throttles(), view_name


@pytest.mark.parametrize(
    ("view_name", "method"), [("ProfileView", "PUT"), ("ApplicationListView", "POST")]
)
def test_m2_the_stricter_throttle_comes_on_top_of_the_default(view_name, method):
    from types import SimpleNamespace

    from apps.citizen import views

    view = getattr(views, view_name)()
    view.request = SimpleNamespace(method=method)
    assert len(view.get_throttles()) >= 2


# M3 -------------------------------------------------------------------------------------------


def test_m3_more_than_two_drivers_are_refused_before_any_nid_lookup(citizen, world, monkeypatch):
    seen: list[str] = []
    real = steps.person_selectors.get_by_nid_hash

    def spy(digest: str):
        seen.append(digest)
        return real(digest)

    monkeypatch.setattr(steps.person_selectors, "get_by_nid_hash", spy)
    app_id, _ = start(citizen)
    seen.clear()
    r = put_step(citizen, app_id, "drivers", {"drivers": [driver() for _ in range(4)]})
    assert "DRIVER_SHIFTS_INVALID" in [e["code"] for e in r.json()["errors"]]
    assert len(set(seen)) <= 2  # the response re-checks the saved two; no third NID is tried


@override_settings(CITIZEN_NID_TRY_RATE="2/hour")
def test_m3_steps_that_try_a_nid_have_their_own_tighter_limit(citizen):
    app_id, _ = start(citizen)
    codes = [
        put_step(citizen, app_id, "drivers", {"drivers": [driver()]}).status_code for _ in range(3)
    ]
    assert codes == [200, 200, 429]
    # a step that tries no NID is not counted against it
    own = put_step(citizen, app_id, "drivers", {"drivers": [{"shift": "DAY", "who": "owner"}]})
    assert own.status_code == 200


@override_settings(CITIZEN_NID_TRY_RATE="2/hour")
def test_x21_resending_the_saved_driver_nid_is_not_counted(citizen):
    """X2.1: the browser now gets the saved NID back in full and sends it again with every save
    of the step (a shift change); an unchanged NID tests nothing new, so it is not counted."""
    app_id, _ = start(citizen)
    first = put_step(citizen, app_id, "drivers", {"drivers": [driver()]})
    assert first.status_code == 200
    saved = first.json()["application"]["form_data"]["drivers"]["drivers"]
    assert saved[0]["person"]["nid"]  # shown in full (ADR-X12)
    for shift in ("NIGHT", "DAY", "NIGHT"):
        again = [{**saved[0], "shift": shift}]
        assert put_step(citizen, app_id, "drivers", {"drivers": again}).status_code == 200
    # a NID that is new still counts: one more is allowed, the next is refused
    codes = [
        put_step(citizen, app_id, "drivers", {"drivers": [driver()]}).status_code for _ in range(2)
    ]
    assert codes == [200, 429]


# M5 -------------------------------------------------------------------------------------------


def _counter_app_with_vehicle(world, owner, vehicle):
    app = world.fill(
        world.draft("REGULARISE"), owner={"mode": "existing", "person_id": str(owner.pk)}
    )
    app, result = services.save_step(
        actor=world.actor,
        application=app,
        step="vehicle",
        data={"mode": "existing", "vehicle_id": str(vehicle.pk)},
    )
    assert result.errors == []
    return app


def _owned(world, person):
    vehicle = make_row_vehicle(op_zone=world.zone)
    VehicleOwnership.objects.create(
        vehicle=vehicle, person=person, period=open_period(), acquired_by="MIGRATION"
    )
    return vehicle


def test_m5_submit_itself_refuses_a_vehicle_that_changed_hands(world, monkeypatch):
    owner = make_person(world.actor, name_bn="মালিক")
    stranger = make_person(world.actor, name_bn="অন্য")
    vehicle = _owned(world, owner)
    app = _counter_app_with_vehicle(world, owner, vehicle)
    stale = steps.evaluate(app)  # what the step checks said before the vehicle changed hands
    monkeypatch.setattr(services.steps, "evaluate", lambda a: stale)
    VehicleOwnership.objects.filter(vehicle=vehicle).delete()
    VehicleOwnership.objects.create(
        vehicle=vehicle, person=stranger, period=open_period(), acquired_by="MIGRATION"
    )
    with pytest.raises(BusinessRuleError) as e:
        services.submit_application(actor=world.actor, application=app)
    assert e.value.code == "VEHICLE_NOT_OWNERS"


# M6 -------------------------------------------------------------------------------------------


def test_m6_the_zone_used_figure_counts_only_registrations_on_the_way(world, citizen):
    from apps.workflow.enums import ApplicationState

    for n, type_ in enumerate(("NEW", "TRANSFER", "DRIVER_CHANGE", "FITNESS_RENEWAL")):
        Application.objects.create(
            application_no=f"APP-M6-{n}",
            type=type_,
            state=ApplicationState.UNDER_DSCC_VERIFICATION,
            op_zone=world.zone,
            created_at=timezone.now(),
        )
    [row] = api(citizen).get(C + "zones/").json()
    assert row["used"] == 1
