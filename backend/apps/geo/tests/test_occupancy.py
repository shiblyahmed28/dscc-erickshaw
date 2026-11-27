"""W9.1: garage occupancy, zone derivation, approved-only list."""

from datetime import timedelta

import pytest
from django.utils import timezone
from psycopg.types.range import Range

from apps.fleet.models import VehicleGarage, open_period
from apps.fleet.tests.factories import make_garage, make_row_vehicle, make_ward, make_zone
from apps.geo.enums import GarageStatus
from apps.geo.models import Garage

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


def test_garage_zone_comes_from_its_ward():
    """Rule 9(2): the operating zone is the garage's ward's zone."""
    zone = make_zone(code="Z9")
    ward = make_ward(1, zone)
    garage = make_garage(ward)
    assert garage.ward.op_zone.code == "Z9"


def test_approved_only_list():
    """Only APPROVED garages appear (as the Form-1 garage-options API does)."""
    zone = make_zone()
    ward = make_ward(1, zone)
    approved = make_garage(ward, status=GarageStatus.APPROVED)
    make_garage(ward, status=GarageStatus.PENDING)
    make_garage(ward, status=GarageStatus.CLOSED)
    make_garage(ward, status=GarageStatus.SUSPENDED)

    approved_only = Garage.objects.filter(status=GarageStatus.APPROVED, is_active=True)
    ids = {str(g.pk) for g in approved_only}
    assert str(approved.pk) in ids
    assert (
        Garage.objects.exclude(pk=approved.pk)
        .filter(
            status__in=[GarageStatus.PENDING, GarageStatus.CLOSED, GarageStatus.SUSPENDED],
        )
        .count()
        == 3
    )
