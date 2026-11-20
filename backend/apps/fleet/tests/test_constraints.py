"""The database is the last line of defence: these tests insert rows directly (no services) and
expect PostgreSQL itself to refuse the bad ones."""

from datetime import date

import pytest
from django.db import IntegrityError, transaction
from psycopg.types.range import Range

from apps.core.models import File
from apps.fleet.enums import AcquiredBy, PhotoView, Shift
from apps.fleet.models import (
    ApprovedModel,
    DriverAssignment,
    Manufacturer,
    Vehicle,
    VehicleGarage,
    VehicleOwnership,
    VehiclePhoto,
)
from apps.fleet.tests.factories import (
    make_driver,
    make_garage,
    make_row_vehicle,
    make_ward,
    make_zone,
)

pytestmark = pytest.mark.django_db


def refused(fn):
    """Run ``fn`` in a savepoint and expect the database to say no."""
    with pytest.raises(IntegrityError), transaction.atomic():
        fn()


def period(a, b=None):
    return Range(a, b, "[)")


D = date


# ------------------------------------------------------------------ ownership


def test_a_vehicle_has_one_owner_at_a_time(actor):
    v = make_row_vehicle()
    a, b = make_driver(actor), make_driver(actor)
    VehicleOwnership.objects.create(
        vehicle=v, person=a, period=period(D(2026, 1, 1), D(2026, 6, 1)), acquired_by=AcquiredBy.NEW
    )
    refused(
        lambda: VehicleOwnership.objects.create(
            vehicle=v, person=b, period=period(D(2026, 5, 1)), acquired_by=AcquiredBy.TRANSFER
        )
    )
    # starting exactly where the first period ends is fine (half-open ranges)
    VehicleOwnership.objects.create(
        vehicle=v, person=b, period=period(D(2026, 6, 1)), acquired_by=AcquiredBy.TRANSFER
    )
    # another vehicle may have the same owner at the same time
    VehicleOwnership.objects.create(
        vehicle=make_row_vehicle(),
        person=b,
        period=period(D(2026, 6, 1)),
        acquired_by=AcquiredBy.NEW,
    )


# ------------------------------------------------------------------ primary garage


def test_one_primary_garage_at_a_time_but_extra_links_may_overlap(actor):
    ward = make_ward(1, make_zone())
    v = make_row_vehicle()
    g1, g2 = make_garage(ward), make_garage(ward)
    VehicleGarage.objects.create(
        vehicle=v, garage=g1, period=period(D(2026, 1, 1)), is_primary=True
    )
    refused(
        lambda: VehicleGarage.objects.create(
            vehicle=v, garage=g2, period=period(D(2026, 2, 1)), is_primary=True
        )
    )
    VehicleGarage.objects.create(
        vehicle=v, garage=g2, period=period(D(2026, 2, 1)), is_primary=False
    )
    assert VehicleGarage.objects.filter(vehicle=v).count() == 2


# ------------------------------------------------------------------ driver assignments


def test_one_driver_per_vehicle_and_shift(actor):
    v = make_row_vehicle()
    a, b = make_driver(actor), make_driver(actor)
    DriverAssignment.objects.create(
        vehicle=v, driver_person=a, shift=Shift.DAY, period=period(D(2026, 1, 1))
    )
    refused(
        lambda: DriverAssignment.objects.create(
            vehicle=v, driver_person=b, shift=Shift.DAY, period=period(D(2026, 3, 1))
        )
    )
    DriverAssignment.objects.create(
        vehicle=v, driver_person=b, shift=Shift.NIGHT, period=period(D(2026, 3, 1))
    )


def test_a_driver_cannot_drive_two_vehicles_in_the_same_shift(actor):
    a = make_driver(actor)
    v1, v2 = make_row_vehicle(), make_row_vehicle()
    DriverAssignment.objects.create(
        vehicle=v1, driver_person=a, shift=Shift.DAY, period=period(D(2026, 1, 1), D(2026, 4, 1))
    )
    refused(
        lambda: DriverAssignment.objects.create(
            vehicle=v2, driver_person=a, shift=Shift.DAY, period=period(D(2026, 3, 1))
        )
    )
    # a different shift, or after the first one ended, is allowed
    DriverAssignment.objects.create(
        vehicle=v2, driver_person=a, shift=Shift.NIGHT, period=period(D(2026, 3, 1))
    )
    DriverAssignment.objects.create(
        vehicle=v2, driver_person=a, shift=Shift.DAY, period=period(D(2026, 4, 1))
    )


# ------------------------------------------------------------------ vehicles, models, photos


def test_chassis_and_motor_are_unique_and_capacity_is_two_or_four():
    make_row_vehicle(chassis_no="CH1", motor_no="MT1")
    refused(lambda: make_row_vehicle(chassis_no="CH1", motor_no="MT2"))
    refused(lambda: make_row_vehicle(chassis_no="CH2", motor_no="MT1"))
    refused(lambda: make_row_vehicle(passenger_capacity=3))
    assert Vehicle.objects.count() == 1


def test_model_capacity_and_uniqueness_per_manufacturer():
    m = Manufacturer.objects.create(name_bn="নমুনা", name_en="Sample Motors")
    ApprovedModel.objects.create(manufacturer=m, model_name="S1", passenger_capacity=4)
    refused(
        lambda: ApprovedModel.objects.create(manufacturer=m, model_name="S1", passenger_capacity=2)
    )
    refused(
        lambda: ApprovedModel.objects.create(manufacturer=m, model_name="S2", passenger_capacity=3)
    )
    other = Manufacturer.objects.create(name_bn="অন্য", name_en="Other Motors")
    ApprovedModel.objects.create(manufacturer=other, model_name="S1", passenger_capacity=2)


def test_only_one_current_photo_per_view_but_history_is_kept():
    v = make_row_vehicle()

    def file(n):
        return File.objects.create(
            bucket="b",
            object_key=f"v/{n}.jpg",
            original_name="a.jpg",
            mime_type="image/jpeg",
            size_bytes=1,
            sha256="0" * 64,
            purpose="VEHICLE_PHOTO",
        )

    VehiclePhoto.objects.create(vehicle=v, view=PhotoView.FRONT, file=file(1))
    refused(lambda: VehiclePhoto.objects.create(vehicle=v, view=PhotoView.FRONT, file=file(2)))
    VehiclePhoto.objects.create(vehicle=v, view=PhotoView.FRONT, file=file(3), is_current=False)
    VehiclePhoto.objects.create(vehicle=v, view=PhotoView.BACK, file=file(4))
    assert VehiclePhoto.objects.filter(vehicle=v).count() == 3
