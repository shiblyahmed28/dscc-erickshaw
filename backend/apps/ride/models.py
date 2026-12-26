"""DSCC Ride: the tariff versions, the service areas, the landmarks and the fare quotes (RD1.1)."""

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.contrib.gis.db import models as gis
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import BaseModel, MasterModel
from apps.geo.models import SRID, OpZone

from .enums import TariffStatus

ZERO = Decimal("0")


def _money(**kw: Any) -> models.DecimalField:
    return models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(ZERO)], **kw
    )


class Tariff(BaseModel):
    """One version of the fare table (spec §4). A draft may be edited; an approved version never:
    a new version replaces it from its own date and time."""

    version_no = models.PositiveIntegerField(unique=True)
    status = models.CharField(
        max_length=10, choices=TariffStatus.choices, default=TariffStatus.DRAFT
    )
    effective_from = models.DateTimeField()
    base_fare = _money()
    base_km = models.DecimalField(max_digits=6, decimal_places=2)
    per_km = _money()
    per_wait_min = _money(default=ZERO)
    free_wait_min = models.PositiveSmallIntegerField(default=0)
    min_fare = _money()
    booking_fee = _money(default=ZERO)
    prebook_fee = _money(default=ZERO)
    night_start = models.TimeField()
    night_end = models.TimeField()
    night_multiplier = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("1"))
    zone_multiplier = models.JSONField(default=dict, blank=True)  # {zone code: "1.10"}
    rounding = models.PositiveSmallIntegerField(default=1)
    cancel_fee_after_arrival = _money(default=ZERO)
    note = models.CharField(max_length=300, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-version_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["effective_from"],
                condition=Q(status="APPROVED"),
                name="ride_tariff_one_per_start",
            ),
            models.CheckConstraint(
                condition=Q(rounding__in=[1, 5, 10]), name="ride_tariff_rounding_known"
            ),
            models.CheckConstraint(
                condition=Q(night_multiplier__gte=1), name="ride_tariff_night_not_below_1"
            ),
            models.CheckConstraint(
                condition=~Q(status="APPROVED") | Q(approved_at__isnull=False),
                name="ride_tariff_approved_has_time",
            ),
        ]

    def __str__(self) -> str:
        return f"v{self.version_no}"


class ServiceArea(MasterModel):
    """Where a ride may start and end. An area has no operating zone: it covers several."""

    code = models.CharField(max_length=20, unique=True)
    name_bn = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    boundary = gis.MultiPolygonField(srid=SRID)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class Place(MasterModel):
    """A landmark people know: the fare box and the app list them. The zone follows the point."""

    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    location = gis.PointField(srid=SRID)
    zone = models.ForeignKey(
        OpZone, null=True, blank=True, on_delete=models.PROTECT, related_name="ride_places"
    )
    sort = models.PositiveIntegerField(default=100)

    class Meta:
        ordering = ["sort", "name_en"]
        constraints = [
            models.UniqueConstraint(fields=["name_en"], name="ride_place_name_en_unique"),
            models.UniqueConstraint(fields=["name_bn"], name="ride_place_name_bn_unique"),
        ]

    def __str__(self) -> str:
        return self.name_en


class Quote(BaseModel):
    """A fare told to a person of the app, with everything it was worked out from. It keeps the
    tariff version, so a later tariff never changes it."""

    tariff = models.ForeignKey(Tariff, on_delete=models.PROTECT, related_name="quotes")
    pickup = gis.PointField(srid=SRID)
    drop = gis.PointField(srid=SRID)
    pickup_zone = models.ForeignKey(
        OpZone, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    pickup_at = models.DateTimeField()
    party_size = models.PositiveSmallIntegerField(default=1)
    prebook = models.BooleanField(default=False)
    distance_m = models.PositiveIntegerField()
    duration_s = models.PositiveIntegerField()
    approximate = models.BooleanField(default=False)
    breakdown = models.JSONField()
    fare = models.DecimalField(max_digits=12, decimal_places=2)
    expires_at = models.DateTimeField()
    # the ride account it was made for (RD1.2 adds the accounts)
    created_for = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.fare} ({self.distance_m} m)"

    @property
    def is_valid(self) -> bool:
        return timezone.now() < self.expires_at


# RD1.2: the people of the app live in their own file; Django finds a model through this module
from .account_models import (  # noqa: E402
    DriverVehicleLink,
    EmergencyContact,
    RideAccount,
    RideDevice,
    RideDriver,
    RideRefreshToken,
)
from .trip_models import Trip, TripEvent, TripOffer, TripPoint  # noqa: E402

__all__ = [
    "DriverVehicleLink",
    "EmergencyContact",
    "Place",
    "Quote",
    "RideAccount",
    "RideDevice",
    "RideDriver",
    "RideRefreshToken",
    "ServiceArea",
    "Tariff",
    "Trip",
    "TripEvent",
    "TripOffer",
    "TripPoint",
]
