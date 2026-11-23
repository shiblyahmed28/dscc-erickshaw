"""Vehicles: manufacturers, approved models, vehicles, photos, ownership, garage links and driver
assignments, registrations, QR tokens and Blue Books (P3.4).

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
    LIVE_REGISTRATION_STATUSES,
    AcquiredBy,
    ManufacturerStatus,
    ModelStatus,
    PhotoView,
    QrTargetType,
    RegistrationStatus,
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


class Registration(BaseModel):
    """The legal registration / licence of a vehicle (Rule 4(4), Schedule III). Created only by the
    issuance service; history is never deleted, status changes are logged."""

    registration_no = models.CharField(max_length=30, unique=True)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="registrations")
    owner_person = models.ForeignKey(
        "person.Person", on_delete=models.PROTECT, related_name="registrations"
    )  # the owner at issue
    op_zone = models.ForeignKey(
        "geo.OpZone", on_delete=models.PROTECT, related_name="registrations"
    )
    # a plain id: fleet sits below workflow
    application_id = models.UUIDField(null=True, blank=True, db_index=True)
    area_code_bn = models.CharField(max_length=4)  # copy of the zone's code at issue
    area_code_en = models.CharField(max_length=4)
    plate_serial = models.PositiveIntegerField()
    plate_no_bn = models.CharField(max_length=40, unique=True)
    plate_no_en = models.CharField(max_length=40, unique=True)
    first_registered_on = models.DateField()
    valid_from = models.DateField()
    valid_until = models.DateField()
    economic_life_end = models.DateField()
    status = models.CharField(
        max_length=10, choices=RegistrationStatus.choices, default=RegistrationStatus.ACTIVE
    )
    status_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["area_code_bn", "plate_serial"], name="fleet_registration_plate_unique"
            ),
            models.UniqueConstraint(
                fields=["vehicle"],
                condition=Q(status__in=LIVE_REGISTRATION_STATUSES),
                name="fleet_registration_one_live_per_vehicle",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__gt=models.F("valid_from")),
                name="fleet_registration_valid_range",
            ),
        ]

    def __str__(self) -> str:
        return self.registration_no


class RegistrationStatusHistory(BaseModel):
    """Append-only log of every status change (including the first, ``from_status`` empty)."""

    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, related_name="status_history"
    )
    from_status = models.CharField(max_length=10, blank=True)
    to_status = models.CharField(max_length=10, choices=RegistrationStatus.choices)
    reason = models.TextField(blank=True)
    case_id = models.UUIDField(null=True, blank=True)
    actor = models.ForeignKey("iam.User", null=True, on_delete=models.PROTECT, related_name="+")
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["at", "created_at"]


class QrToken(BaseModel):
    """The opaque token printed as a QR code (R2.2). ``target_type`` VEHICLE (the plate: a
    registration) or OWNER (the card: a person); ``target_id`` is that vehicle's or person's id.
    One live token per target; re-issuing revokes the old one."""

    registration = models.ForeignKey(
        Registration, null=True, blank=True, on_delete=models.PROTECT, related_name="qr_tokens"
    )
    target_type = models.CharField(
        max_length=8, choices=QrTargetType.choices, default=QrTargetType.VEHICLE
    )
    target_id = models.UUIDField(null=True, db_index=True)
    token = models.CharField(max_length=32, unique=True)
    signature = models.TextField(blank=True, default="")  # retired in R2.2, kept for old rows
    issued_at = models.DateTimeField(default=timezone.now)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoke_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-issued_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration"],
                condition=Q(revoked_at__isnull=True),
                name="fleet_qr_one_live_per_registration",
            ),
            models.UniqueConstraint(
                fields=["target_type", "target_id"],
                condition=Q(revoked_at__isnull=True),
                name="fleet_qr_one_live_per_target",
            ),
        ]


class BlueBook(BaseModel):
    """What was printed in a Blue Book. ``snapshot`` keeps exactly those values; a re-issue adds a
    new row and points the old one at it with ``superseded_by``."""

    registration = models.ForeignKey(
        Registration, on_delete=models.PROTECT, related_name="blue_books"
    )
    blue_book_no = models.CharField(max_length=30, unique=True)
    garage = models.ForeignKey(
        "geo.Garage", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    snapshot = models.JSONField()
    issued_on = models.DateField()
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    plate_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    plate_sheet_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    superseded_by = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="supersedes"
    )

    class Meta:
        ordering = ["-issued_on", "-created_at"]
