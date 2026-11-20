"""Vehicles: manufacturers, approved models, vehicles, photos, ownership, garage links and driver
assignments (registration, QR and Blue Book arrive in P3.4).

Periods are ``daterange`` ``[start, end)`` with an open end for "current"; the exclusion constraints
that keep them from overlapping are raw SQL in migrations 0002 (AGENTS.md §6).
"""

from datetime import date
from typing import Any

from django.contrib.postgres.fields import DateRangeField
from django.db import models
from django.db.models import Q
from django.utils import timezone
from psycopg.types.range import Range

from apps.core.models import BaseModel, MasterModel

from .enums import (
    AcquiredBy,
    ManufacturerStatus,
    ModelStatus,
    PhotoView,
    Shift,
    VehicleStatus,
)


def open_period(start: date | None = None) -> Range[date]:
    """``[start, ∞)``; ``start`` defaults to today (Asia/Dhaka)."""
    return Range(start or timezone.localdate(), None, "[)")


class Manufacturer(MasterModel):
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    licence_no = models.CharField(max_length=60, blank=True)
    licence_valid_to = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    status = models.CharField(
        max_length=10, choices=ManufacturerStatus.choices, default=ManufacturerStatus.ACTIVE
    )
    is_sample = models.BooleanField(default=False)

    class Meta:
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en


class ApprovedModel(BaseModel):
    manufacturer = models.ForeignKey(Manufacturer, on_delete=models.PROTECT, related_name="models")
    model_name = models.CharField(max_length=100)
    passenger_capacity = models.PositiveSmallIntegerField()
    buet_ref = models.CharField(max_length=120, blank=True)
    approved_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=ModelStatus.choices, default=ModelStatus.APPROVED
    )
    is_sample = models.BooleanField(default=False)

    class Meta:
        ordering = ["manufacturer__name_en", "model_name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(passenger_capacity__in=[2, 4]), name="fleet_model_capacity_2_or_4"
            ),
            models.UniqueConstraint(
                fields=["manufacturer", "model_name"], name="fleet_model_unique_per_maker"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.manufacturer} {self.model_name}"


class Vehicle(BaseModel):
    """One physical e-rickshaw. Chassis and motor numbers are stored normalised and are unique
    across every vehicle ever recorded, cancelled ones included (BUSINESS_RULES §9)."""

    chassis_no = models.CharField(max_length=50, unique=True)
    motor_no = models.CharField(max_length=50, unique=True)
    controller_no = models.CharField(max_length=50, blank=True)
    chassis_no_raw = models.CharField(max_length=60, blank=True)
    motor_no_raw = models.CharField(max_length=60, blank=True)
    op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="vehicles"
    )
    model = models.ForeignKey(
        ApprovedModel, null=True, blank=True, on_delete=models.PROTECT, related_name="vehicles"
    )
    manufacturer_name_text = models.CharField(max_length=150, blank=True)
    passenger_capacity = models.PositiveSmallIntegerField()
    body_colour = models.CharField(max_length=50, blank=True)
    manufacture_year = models.PositiveSmallIntegerField(null=True, blank=True)
    insurance_policy_no = models.CharField(max_length=60, blank=True)  # Rule 4(14)
    battery_type = models.CharField(max_length=60, blank=True)
    battery_count = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(
        max_length=12, choices=VehicleStatus.choices, default=VehicleStatus.DRAFT
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(passenger_capacity__in=[2, 4]), name="fleet_vehicle_capacity_2_or_4"
            ),
        ]

    def __str__(self) -> str:
        return self.chassis_no


class VehiclePhoto(BaseModel):
    """History is kept: a replacement flips ``is_current`` from the old row to the new one."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="photos")
    view = models.CharField(max_length=12, choices=PhotoView.choices)
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    taken_at = models.DateTimeField(default=timezone.now)
    is_current = models.BooleanField(default=True)

    class Meta:
        ordering = ["view", "-taken_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle", "view"],
                condition=Q(is_current=True),
                name="fleet_photo_one_current_per_view",
            )
        ]


class VehicleOwnership(BaseModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="ownerships")
    person = models.ForeignKey(
        "person.Person", on_delete=models.PROTECT, related_name="vehicle_ownerships"
    )
    period = DateRangeField()
    acquired_by = models.CharField(max_length=12, choices=AcquiredBy.choices)
    # string id until workflow_application exists (P2.3)
    application_id = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class VehicleGarage(BaseModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="garage_links")
    garage = models.ForeignKey("geo.Garage", on_delete=models.PROTECT, related_name="vehicle_links")
    period = DateRangeField()
    is_primary = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class DriverAssignment(BaseModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="assignments")
    driver_person = models.ForeignKey(
        "person.Person", on_delete=models.PROTECT, related_name="driver_assignments"
    )
    shift = models.CharField(max_length=6, choices=Shift.choices)
    period = DateRangeField()
    assigned_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    ended_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def is_active_on(self, on: date) -> bool:
        period: Any = self.period
        return bool(period.lower <= on and (period.upper is None or on < period.upper))
