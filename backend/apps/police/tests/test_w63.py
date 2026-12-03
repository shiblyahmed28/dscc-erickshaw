# ruff: noqa: F811
"""W6.3: the police dashboard and the fitness map, cut by police division."""

from datetime import timedelta

import pytest
import time_machine
from rest_framework.test import APIClient

from apps.compliance import jobs, renewals
from apps.police import dashboard
from apps.police.models import InspectionPlace
from apps.police.tests.test_booking import (  # noqa: F401  (fixtures and helpers)
    division,
    officer,
    other_division,
    paid_app,
    place,
    route_world,
    seeds,
    slot_of,
)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w63 import end_of, fees, issued, renew  # noqa: F401

pytestmark = pytest.mark.django_db
DASH = "/api/v1/police/dashboard/"
MAP = "/api/v1/police/map/"


def client(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def booked(world, division, place, *, confirm=False, actor=None):
    """An application of ``division`` with a booking (waiting, or confirmed by the police)."""
    from apps.police import services

    app = paid_app(world, division)
    booking = services.request_booking(
        actor=world.actor, application=app, slot_id=slot_of(place, capacity=2).pk
    )
    if confirm:
        services.confirm(actor=actor, booking=booking)
    return app


# ------------------------------------------------------------------ permission and scope


def test_the_dashboard_is_for_police_staff_only(django_user_model, person, division):
    assert (
        client(officer(django_user_model, "police_inspector", division)).get(DASH).status_code
        == 200
    )
    assert (
        client(officer(django_user_model, "police_countersigner", division)).get(MAP).status_code
        == 200
    )
    assert client(person("cro")).get(DASH).status_code == 403
    assert client(person("cro")).get(MAP).status_code == 403
    assert APIClient().get(DASH).status_code in (401, 403)


def test_an_officer_sees_only_the_numbers_of_their_own_division(
    django_user_model, world, division, other_division
):
    inspector = officer(django_user_model, "police_inspector", division)
    other = officer(django_user_model, "police_inspector", other_division)
    everyone = officer(django_user_model, "police_inspector")  # ALL divisions
    booked(world, division, division.places.first())
    mine, theirs, all_ = (client(u).get(DASH).json() for u in (inspector, other, everyone))
    assert mine["bookings"]["waiting"] == 1 and mine["scope"]["all"] is False
    assert [d["code"] for d in mine["scope"]["divisions"]] == ["WARI"]
    assert (
        theirs["bookings"]["waiting"] == 0 and theirs["scope"]["divisions"][0]["code"] == "LALBAGH"
    )
    assert all_["bookings"]["waiting"] == 1 and all_["scope"]["all"] is True
    assert {row["code"] for row in all_["by_division"]} == {"MOTIJHEEL", "WARI", "LALBAGH", "RAMNA"}
    waiting = {row["code"]: row["waiting"] for row in all_["by_division"]}
    assert waiting["WARI"] == 1 and waiting["LALBAGH"] == 0
    assert [row["code"] for row in mine["by_division"]] == ["WARI"]


def test_bookings_inspections_countersign_queue_and_pass_rate(
    django_user_model, world, division, other_division, person
):
    from apps.compliance import services as fitness_services
    from apps.workflow.tests.test_engine import pass_fitness

    inspector = officer(django_user_model, "police_inspector", division)
    app = booked(world, division, division.places.first(), confirm=True, actor=inspector)
    pass_fitness(app, inspector)  # an inspection waiting for the countersign
    body = client(inspector).get(DASH).json()
    assert body["bookings"]["waiting"] == 0
    assert body["inspections"]["last_30_days"] == {"pass": 1, "fail": 0, "pass_rate": 1.0}
    assert body["countersign_queue"]["count"] == 1 and body["countersign_queue"]["oldest_since"]
    assert body["inspections"]["open"] == 0
    # another division sees none of it
    away = officer(django_user_model, "police_inspector", other_division)
    seen = client(away).get(DASH).json()
    assert seen["inspections"]["last_30_days"]["pass"] == 0
    assert (
        seen["countersign_queue"]["count"] == 0
        and seen["inspections"]["last_30_days"]["pass_rate"] is None
    )
    assert fitness_services  # the import documents what the helper drives


def test_cases_are_counted_on_the_dashboard(django_user_model, division):
    # X4.2: the W10 placeholder ``{"available": False}`` became the figures
    body = client(officer(django_user_model, "police_inspector", division)).get(DASH).json()
    assert body["cases"] == {
        "today": 0,
        "this_month": 0,
        "unpaid_fines": "0.00",
        "top_offences": [],
    }
    assert body["accidents_this_month"] == 0


# ------------------------------------------------------------------ fitness counts and map


def test_the_fleet_is_counted_by_fitness_state_and_pinned_to_its_garage(
    django_user_model, issued, division, other_division
):
    reg = issued["reg"]
    route_world(issued["world"], division)
    end = end_of(reg)
    mine = officer(django_user_model, "police_inspector", division)
    away = officer(django_user_model, "police_inspector", other_division)

    body = client(mine).get(DASH).json()["fitness"]
    assert body["VALID"] == 1 and body["EXPIRING"] == 0 and body["window_days"] == 60
    garages = client(mine).get(MAP).json()["garages"]
    assert (
        len(garages) == 1 and garages[0]["counts"]["VALID"] == 1 and garages[0]["worst"] == "VALID"
    )
    assert client(away).get(MAP).json()["garages"] == []  # not in their division

    with time_machine.travel(end - timedelta(days=20), tick=False):
        assert client(mine).get(DASH).json()["fitness"]["EXPIRING"] == 1
        pin = client(mine).get(MAP).json()["garages"][0]
        assert pin["worst"] == "EXPIRING" and pin["total"] == 1
    with time_machine.travel(end + timedelta(days=3), tick=False):
        jobs.expire_certificates()
        assert client(mine).get(DASH).json()["fitness"]["EXPIRED"] == 1
        assert client(mine).get(MAP).json()["garages"][0]["worst"] == "EXPIRED"
        only = client(mine).get(MAP + "?state=EXPIRED,EXPIRING").json()["garages"]
        assert len(only) == 1
        none = client(mine).get(MAP + "?state=VALID").json()["garages"]
        assert none == []  # the one vehicle is expired, so the VALID filter leaves nothing
        assert renewals.state_of(reg.vehicle_id).legal is False


def test_an_open_renewal_is_counted_for_its_division(django_user_model, issued, division):
    route_world(issued["world"], division)
    mine = officer(django_user_model, "police_inspector", division)
    with time_machine.travel(end_of(issued["reg"]) - timedelta(days=10), tick=False):
        app = renew(issued)
        from apps.police import services

        services.route(app, issued["world"].actor)
        assert client(mine).get(DASH).json()["renewals"]["open"] == 1
        from apps.workflow.models import Application

        Application.objects.filter(pk=app.pk).update(state="WITHDRAWN")  # a closed one is not open
        assert client(mine).get(DASH).json()["renewals"]["open"] == 0


def test_places_with_coordinates_are_on_the_map_and_a_place_needs_both_numbers(
    django_user_model, division, other_division
):
    admin = officer(django_user_model, "police_admin")
    place = division.places.first()
    c = client(admin)
    half = c.patch(f"/api/v1/police/places/{place.pk}/", {"latitude": "23.7104"}, format="json")
    assert half.status_code == 400
    ok = c.patch(
        f"/api/v1/police/places/{place.pk}/",
        {"latitude": "23.710400", "longitude": "90.407100"},
        format="json",
    )
    assert ok.status_code == 200
    inspector = officer(django_user_model, "police_inspector", division)
    pts = client(inspector).get(MAP).json()["places"]
    assert [(p["lat"], p["lon"]) for p in pts] == [(23.7104, 90.4071)]
    away = officer(django_user_model, "police_inspector", other_division)
    assert client(away).get(MAP).json()["places"] == []
    InspectionPlace.objects.filter(pk=place.pk).update(is_active=False)
    assert client(inspector).get(MAP).json()["places"] == []


def test_the_map_lists_each_division_of_the_scope(django_user_model, division):
    inspector = officer(django_user_model, "police_inspector", division)
    shapes = client(inspector).get(MAP).json()["divisions"]
    assert [s["code"] for s in shapes] == ["WARI"]
    everyone = client(officer(django_user_model, "police_inspector")).get(MAP).json()
    assert len(everyone["divisions"]) == 4 and everyone["window_days"] == 60
    assert dashboard.division_scope(inspector) == [str(division.pk)]
