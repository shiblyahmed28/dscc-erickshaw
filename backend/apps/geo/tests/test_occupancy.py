"""W9.1: garage occupancy and the garages that can be picked."""

from datetime import timedelta

import pytest
from django.utils import timezone
from psycopg.types.range import Range

from apps.fleet.models import VehicleGarage, open_period
from apps.fleet.tests.factories import make_garage, make_row_vehicle, make_ward, make_zone
from apps.geo import selectors as geo_selectors
from apps.geo.enums import GarageStatus

pytestmark = pytest.mark.django_db


def test_garage_occupied_count_and_over_capacity():
    zone = make_zone()
    ward = make_ward(1, zone)
    garage = make_garage(ward, capacity=2)
    assert garage.occupied_count() == 0
    assert garage.over_capacity is False

    today = timezone.localdate()
    for _ in range(2):
        v = make_row_vehicle()
        VehicleGarage.objects.create(
            vehicle=v,
            garage=garage,
            is_primary=True,
            period=open_period(today),
        )
    garage.refresh_from_db()
    assert garage.occupied_count() == 2
    assert garage.over_capacity is True

    v3 = make_row_vehicle()
    VehicleGarage.objects.create(
        vehicle=v3,
        garage=garage,
        is_primary=True,
        period=open_period(today),
    )
    assert garage.occupied_count() == 3
    assert garage.over_capacity is True


def test_garage_over_capacity_false_when_capacity_zero():
    zone = make_zone()
    ward = make_ward(1, zone)
    garage = make_garage(ward, capacity=0)
    today = timezone.localdate()
    v = make_row_vehicle()
    VehicleGarage.objects.create(
        vehicle=v,
        garage=garage,
        is_primary=True,
        period=open_period(today),
    )
    assert garage.occupied_count() == 1
    assert garage.over_capacity is False


def test_garage_occupancy_excludes_ended_links():
    zone = make_zone()
    ward = make_ward(1, zone)
    garage = make_garage(ward, capacity=1)
    today = timezone.localdate()
    v = make_row_vehicle()
    VehicleGarage.objects.create(
        vehicle=v,
        garage=garage,
        is_primary=True,
        period=Range(today - timedelta(days=10), today - timedelta(days=5), "[)"),
    )
    assert garage.occupied_count() == 0
    assert garage.over_capacity is False


def test_only_an_approved_licensed_garage_can_be_picked():
    """The list behind the garage options of a registration: approved and licensed only, each in
    the operating zone of its ward (Rule 9(2))."""
    zone = make_zone(code="Z9")
    ward = make_ward(1, zone)
    approved = make_garage(ward, status=GarageStatus.APPROVED)
    for status in (GarageStatus.PENDING, GarageStatus.CLOSED, GarageStatus.SUSPENDED):
        make_garage(ward, status=status)
    make_garage(ward, status=GarageStatus.APPROVED, licensed=False)

    rows = list(geo_selectors.pickable_garages())
    assert [g.pk for g in rows] == [approved.pk]
    assert rows[0].ward.op_zone.code == "Z9"
