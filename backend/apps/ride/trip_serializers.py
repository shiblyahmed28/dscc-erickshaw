"""What each side sees of a trip. The other's mobile number only from acceptance to the end of the
ride (spec §6), the PIN only on the rider's own screen and only until the ride begins."""

from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.core import settings_store

from . import live, routing, trips
from .enums import OfferAnswer, PaymentMethod, TripState
from .serializers import RidePointSerializer
from .trip_models import Trip, TripEvent, TripOffer

TOGETHER = (TripState.ACCEPTED, TripState.ARRIVING, TripState.ARRIVED, TripState.ON_TRIP)
SHOW_PIN = (TripState.ACCEPTED, TripState.ARRIVING, TripState.ARRIVED)


class RidePlacePointSerializer(s.Serializer[Any]):
    lat = s.FloatField()
    lng = s.FloatField()


class RideDriverSpotSerializer(RidePlacePointSerializer):
    eta_s = s.IntegerField(allow_null=True)


class RideTripDriverSerializer(s.Serializer[Any]):
    name_bn = s.CharField()
    name_en = s.CharField()
    mobile = s.CharField(allow_blank=True)
    registration_no = s.CharField(allow_blank=True)
    plate_no_bn = s.CharField(allow_blank=True)
    plate_no_en = s.CharField(allow_blank=True)


class RideTripRiderSerializer(s.Serializer[Any]):
    name = s.CharField(allow_blank=True)
    mobile = s.CharField(allow_blank=True)


def _point(value: Any) -> dict[str, float]:
    return {"lat": value.y, "lng": value.x}


def together(trip: Trip) -> bool:
    return trip.state in TOGETHER and trip.ended_at is None


class _TripSerializer(s.ModelSerializer[Trip]):
    state = s.ChoiceField(choices=TripState.choices, read_only=True)
    payment_method = s.ChoiceField(choices=PaymentMethod.choices, read_only=True)
    pickup = s.SerializerMethodField()
    drop = s.SerializerMethodField()
    distance_m = s.IntegerField(source="quote.distance_m", read_only=True)
    duration_s = s.IntegerField(source="quote.duration_s", read_only=True)
    event_id = s.SerializerMethodField()

    class Meta:
        model = Trip
        fields: tuple[str, ...] = (
            "id",
            "state",
            "state_at",
            "event_id",
            "party_size",
            "pickup",
            "drop",
            "pickup_label",
            "drop_label",
            "distance_m",
            "duration_s",
            "scheduled_for",
            "accepted_at",
            "arrived_at",
            "started_at",
            "ended_at",
            "collected_at",
            "fare_quoted",
            "fare_waiting",
            "fare_final",
            "cancel_fee",
            "cancel_reason",
            "payment_method",
            "created_at",
        )

    @extend_schema_field(RidePlacePointSerializer)
    def get_pickup(self, trip: Trip) -> dict[str, float]:
        return _point(trip.pickup)

    @extend_schema_field(RidePlacePointSerializer)
    def get_drop(self, trip: Trip) -> dict[str, float]:
        return _point(trip.drop)

    def get_event_id(self, trip: Trip) -> int:
        """The last thing that happened: the app sends it back to hear what it missed."""
        return max((e.pk for e in trip.events.all()), default=0)


class RideRiderTripSerializer(_TripSerializer):
    """The trip as its rider sees it."""

    pin = s.SerializerMethodField()
    driver = s.SerializerMethodField()
    driver_at = s.SerializerMethodField()

    class Meta(_TripSerializer.Meta):
        fields = (*_TripSerializer.Meta.fields, "pin", "driver", "driver_at")

    def get_pin(self, trip: Trip) -> str:
        if trip.state not in SHOW_PIN or not settings_store.get_value("RIDE_START_PIN"):
            return ""
        return trips.pin_of(trip)

    @extend_schema_field(RideTripDriverSerializer(allow_null=True))
    def get_driver(self, trip: Trip) -> dict[str, str] | None:
        if trip.driver is None or trip.vehicle is None:
            return None
        person = trip.driver.licence.holder_person
        rows = sorted(trip.vehicle.registrations.all(), key=lambda r: r.created_at)
        plate = rows[-1] if rows else None
        return {
            "name_bn": getattr(person, "name_bn", ""),
            "name_en": getattr(person, "name_en", ""),
            "mobile": (trip.driver.account.mobile or "") if together(trip) else "",
            "registration_no": getattr(plate, "registration_no", None) or "",
            "plate_no_bn": getattr(plate, "plate_no_bn", None) or "",
            "plate_no_en": getattr(plate, "plate_no_en", None) or "",
        }

    @extend_schema_field(RideDriverSpotSerializer(allow_null=True))
    def get_driver_at(self, trip: Trip) -> dict[str, Any] | None:
        if trip.driver_id is None or not together(trip):
            return None
        spot = live.spot(trip.driver_id)
        if spot is None:
            return None
        goal = trip.drop if trip.state == TripState.ON_TRIP else trip.pickup
        way = routing.estimate((spot.lng, spot.lat), (goal.x, goal.y))
        return {"lat": spot.lat, "lng": spot.lng, "eta_s": way.duration_s}


class RideDriverTripSerializer(_TripSerializer):
    """The trip as its driver sees it."""

    rider = s.SerializerMethodField()

    class Meta(_TripSerializer.Meta):
        fields = (*_TripSerializer.Meta.fields, "rider")

    @extend_schema_field(RideTripRiderSerializer)
    def get_rider(self, trip: Trip) -> dict[str, str]:
        shown = together(trip) and settings_store.get_value("RIDE_SHOW_RIDER_PHONE") != "never"
        return {
            "name": trip.rider.name if together(trip) else "",
            "mobile": (trip.rider.mobile or "") if shown else "",
        }


class RideOfferSerializer(s.ModelSerializer[TripOffer]):
    """A question to a driver: enough to decide, nothing about who asks."""

    answer = s.ChoiceField(choices=OfferAnswer.choices, read_only=True)
    trip_id = s.UUIDField(read_only=True)
    pickup = s.SerializerMethodField()
    drop = s.SerializerMethodField()
    pickup_label = s.CharField(source="trip.pickup_label", read_only=True)
    drop_label = s.CharField(source="trip.drop_label", read_only=True)
    party_size = s.IntegerField(source="trip.party_size", read_only=True)
    fare = s.DecimalField(
        source="trip.fare_quoted", max_digits=12, decimal_places=2, read_only=True
    )
    distance_m = s.IntegerField(source="trip.quote.distance_m", read_only=True)
    seconds_left = s.SerializerMethodField()

    class Meta:
        model = TripOffer
        fields = (
            "id",
            "trip_id",
            "answer",
            "away_m",
            "pickup",
            "drop",
            "pickup_label",
            "drop_label",
            "party_size",
            "fare",
            "distance_m",
            "expires_at",
            "seconds_left",
        )

    @extend_schema_field(RidePlacePointSerializer)
    def get_pickup(self, offer: TripOffer) -> dict[str, float]:
        return _point(offer.trip.pickup)

    @extend_schema_field(RidePlacePointSerializer)
    def get_drop(self, offer: TripOffer) -> dict[str, float]:
        return _point(offer.trip.drop)

    def get_seconds_left(self, offer: TripOffer) -> int:
        """The telephone's own clock may be wrong: count down from this."""
        return max(0, int((offer.expires_at - timezone.now()).total_seconds()))


class RideBookingSerializer(s.ModelSerializer[Trip]):
    """An open booking a driver may take. The exact spot is shown once it is theirs."""

    distance_m = s.IntegerField(source="quote.distance_m", read_only=True)
    zone_bn = s.CharField(source="pickup_zone.name_bn", read_only=True, default="")
    zone_en = s.CharField(source="pickup_zone.name_en", read_only=True, default="")
    mine = s.SerializerMethodField()

    class Meta:
        model = Trip
        fields = (
            "id",
            "scheduled_for",
            "pickup_label",
            "drop_label",
            "zone_bn",
            "zone_en",
            "party_size",
            "distance_m",
            "fare_quoted",
            "mine",
        )
        read_only_fields = fields

    def get_mine(self, trip: Trip) -> bool:
        return trip.driver_id is not None


class RideTripEventSerializer(s.ModelSerializer[TripEvent]):
    class Meta:
        model = TripEvent
        fields = ("id", "from_state", "to_state", "by", "at")


class RideTripInputSerializer(s.Serializer[Any]):
    quote_id = s.UUIDField()
    pickup_label = s.CharField(max_length=200, required=False, allow_blank=True, default="")
    drop_label = s.CharField(max_length=200, required=False, allow_blank=True, default="")


class RideTripReasonSerializer(s.Serializer[Any]):
    reason = s.CharField(max_length=300, required=False, allow_blank=True, default="")


class RidePinSerializer(s.Serializer[Any]):
    pin = s.CharField(max_length=4, required=False, allow_blank=True, default="")


class RideOnlineSerializer(s.Serializer[Any]):
    vehicle_id = s.UUIDField(help_text="``vehicle_id`` of ``GET /ride/driver/status/``")


class RideLocationSerializer(RidePointSerializer):
    accuracy = s.FloatField(min_value=0, max_value=100_000)


class RideLocationAnswerSerializer(s.Serializer[Any]):
    online = s.BooleanField()
    problem = s.CharField(allow_blank=True, help_text="Why the position was not used, or empty")


class RideActiveSerializer(s.Serializer[Any]):
    """Everything an app needs after it was away: as a rider and as a driver."""

    trip = RideRiderTripSerializer(allow_null=True)
    driving = RideDriverTripSerializer(allow_null=True)
    offer = RideOfferSerializer(allow_null=True)
    owed = s.DecimalField(max_digits=12, decimal_places=2)
    events = RideTripEventSerializer(many=True)
    online_with = s.UUIDField(allow_null=True)
