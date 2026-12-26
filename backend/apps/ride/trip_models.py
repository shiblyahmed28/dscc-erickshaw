"""The trips of DSCC Ride (RD1.3, spec §5): the trip, its history, the offers to drivers and the
route as it was driven."""

from decimal import Decimal

from django.conf import settings
from django.contrib.gis.db import models as gis
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import BaseModel
from apps.geo.models import SRID, OpZone

from .account_models import RideAccount, RideDriver
from .enums import OfferAnswer, PaymentMethod, TripBy, TripState

# a trip in one of these states keeps its driver and its rider busy
BUSY = (
    TripState.REQUESTED,
    TripState.SEARCHING,
    TripState.ACCEPTED,
    TripState.ARRIVING,
    TripState.ARRIVED,
    TripState.ON_TRIP,
)
_BUSY = Q(state__in=[str(s) for s in BUSY])


class Trip(BaseModel):
    """One hire. ``state`` changes only in ``trips.move``. Never deleted (hard rule 6)."""

    rider = models.ForeignKey(RideAccount, on_delete=models.PROTECT, related_name="trips")
    driver = models.ForeignKey(
        RideDriver, null=True, blank=True, on_delete=models.PROTECT, related_name="trips"
    )
    vehicle = models.ForeignKey(
        "fleet.Vehicle", null=True, blank=True, on_delete=models.PROTECT, related_name="ride_trips"
    )
    quote = models.OneToOneField("ride.Quote", on_delete=models.PROTECT, related_name="trip")
    state = models.CharField(max_length=16, choices=TripState.choices)
    state_at = models.DateTimeField(default=timezone.now)
    party_size = models.PositiveSmallIntegerField(default=1)
    pickup = gis.PointField(srid=SRID)
    drop = gis.PointField(srid=SRID)
    pickup_label = models.CharField(max_length=200, blank=True)
    drop_label = models.CharField(max_length=200, blank=True)
    pickup_zone = models.ForeignKey(
        OpZone, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # a pre-booking: the time of the pickup, and the driver who took it beforehand
    scheduled_for = models.DateTimeField(null=True, blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    reminded_at = models.DateTimeField(null=True, blank=True)
    search_from = models.DateTimeField(null=True, blank=True)  # when this search began
    # the PIN the rider shows: only a keyed hash for checking, sealed for the rider's own screen
    pin_hash = models.CharField(max_length=64, blank=True)
    pin_sealed = models.TextField(blank=True)
    pin_tries = models.PositiveSmallIntegerField(default=0)
    accepted_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    fare_quoted = models.DecimalField(max_digits=12, decimal_places=2)
    fare_waiting = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    fare_final = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cancel_fee = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    cancel_reason = models.CharField(max_length=300, blank=True)
    payment_method = models.CharField(
        max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.CASH
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["state", "scheduled_for"], name="ride_trip_state_when"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["rider"], condition=_BUSY, name="ride_trip_one_per_rider"
            ),
            models.UniqueConstraint(
                fields=["driver"], condition=_BUSY, name="ride_trip_one_per_driver"
            ),
            models.UniqueConstraint(
                fields=["vehicle"], condition=_BUSY, name="ride_trip_one_per_vehicle"
            ),
            models.CheckConstraint(
                condition=~Q(state__in=["ACCEPTED", "ARRIVING", "ARRIVED", "ON_TRIP", "COMPLETED"])
                | Q(driver__isnull=False, vehicle__isnull=False),
                name="ride_trip_has_driver",
            ),
            models.CheckConstraint(
                condition=~Q(state="COMPLETED") | Q(fare_final__isnull=False),
                name="ride_trip_done_has_fare",
            ),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class TripEvent(models.Model):
    """The history of a trip: who moved it, when and from where. Only added to. ``id`` grows, so
    an app that was away asks for everything after the last one it saw."""

    id = models.BigAutoField(primary_key=True)
    trip = models.ForeignKey(Trip, on_delete=models.PROTECT, related_name="events")
    from_state = models.CharField(max_length=16, blank=True)
    to_state = models.CharField(max_length=16, choices=TripState.choices)
    by = models.CharField(max_length=6, choices=TripBy.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    note = models.CharField(max_length=300, blank=True)
    at = models.DateTimeField(default=timezone.now)
    location = gis.PointField(srid=SRID, null=True, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.from_state}>{self.to_state}"


class TripOffer(BaseModel):
    """A trip offered to a driver. One row per driver and search: nobody is asked twice."""

    trip = models.ForeignKey(Trip, on_delete=models.PROTECT, related_name="offers")
    driver = models.ForeignKey(RideDriver, on_delete=models.PROTECT, related_name="offers")
    vehicle = models.ForeignKey("fleet.Vehicle", on_delete=models.PROTECT, related_name="+")
    away_m = models.PositiveIntegerField()
    sent_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    answer = models.CharField(max_length=8, choices=OfferAnswer.choices, default=OfferAnswer.OPEN)
    answered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-sent_at"]
        constraints = [
            models.UniqueConstraint(fields=["trip", "driver"], name="ride_offer_once"),
            # one question at a time on a driver's telephone
            models.UniqueConstraint(
                fields=["driver"], condition=Q(answer="OPEN"), name="ride_offer_one_open"
            ),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class TripPoint(models.Model):
    """A crumb of the route, kept RIDE_ROUTE_RETENTION_DAYS days."""

    id = models.BigAutoField(primary_key=True)
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="points")
    location = gis.PointField(srid=SRID)
    at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return str(self.pk)
