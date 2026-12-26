import json
from decimal import Decimal
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from .enums import TariffStatus
from .models import Place, Quote, ServiceArea, Tariff

ZERO = Decimal("0")


def _money(**kw: Any) -> s.DecimalField:
    return s.DecimalField(max_digits=12, decimal_places=2, min_value=ZERO, **kw)


class RideFareSerializer(s.Serializer[Any]):
    """The steps to a fare (``fares.Fare.as_dict``)."""

    base_fare = s.CharField()
    distance_fare = s.CharField()
    min_fare_applied = s.BooleanField()
    night = s.BooleanField()
    night_multiplier = s.CharField()
    zone_multiplier = s.CharField()
    booking_fee = s.CharField()
    prebook_fee = s.CharField()
    rounding_added = s.CharField()
    fare = s.CharField()


class RideTariffInputSerializer(s.Serializer[Any]):
    effective_from = s.DateTimeField()
    base_fare = _money()
    base_km = s.DecimalField(max_digits=6, decimal_places=2, min_value=ZERO)
    per_km = _money()
    per_wait_min = _money(default=ZERO)
    free_wait_min = s.IntegerField(min_value=0, max_value=120, default=0)
    min_fare = _money()
    booking_fee = _money(default=ZERO)
    prebook_fee = _money(default=ZERO)
    night_start = s.TimeField()
    night_end = s.TimeField()
    night_multiplier = s.DecimalField(
        max_digits=4, decimal_places=2, min_value=Decimal("1"), max_value=Decimal("5")
    )
    zone_multiplier = s.DictField(child=s.CharField(max_length=8), default=dict)
    rounding = s.ChoiceField(choices=[1, 5, 10])
    cancel_fee_after_arrival = _money(default=ZERO)
    note = s.CharField(max_length=300, allow_blank=True, default="")


class RideTariffApprovalSerializer(s.Serializer[Any]):
    seen = s.DateTimeField(help_text="``updated_at`` of the draft the approver read")


class RideTariffSerializer(s.ModelSerializer[Tariff]):
    status = s.ChoiceField(choices=TariffStatus.choices, read_only=True)
    state = s.SerializerMethodField()
    created_by_name = s.SerializerMethodField()
    approved_by_name = s.SerializerMethodField()
    can_approve = s.SerializerMethodField()

    class Meta:
        model = Tariff
        fields = (
            "id",
            "version_no",
            "status",
            "state",
            "effective_from",
            "base_fare",
            "base_km",
            "per_km",
            "per_wait_min",
            "free_wait_min",
            "min_fare",
            "booking_fee",
            "prebook_fee",
            "night_start",
            "night_end",
            "night_multiplier",
            "zone_multiplier",
            "rounding",
            "cancel_fee_after_arrival",
            "note",
            "created_at",
            "updated_at",
            "created_by_name",
            "approved_at",
            "approved_by_name",
            "can_approve",
        )
        read_only_fields = fields

    @extend_schema_field(
        s.ChoiceField(choices=["DRAFT", "IN_FORCE", "SCHEDULED", "REPLACED", "RETIRED"])
    )
    def get_state(self, obj: Tariff) -> str:
        """The status as people see it: an approved version is in force, still to come, or
        replaced by a newer one."""
        if obj.status != TariffStatus.APPROVED:
            return str(obj.status)
        if obj.effective_from > self.context["now"]:
            return "SCHEDULED"
        return "IN_FORCE" if obj.pk == self.context["current_id"] else "REPLACED"

    def _name(self, user: Any) -> str:
        return str(user.shown_name) if user is not None else ""

    def get_created_by_name(self, obj: Tariff) -> str:
        return self._name(obj.created_by)

    def get_approved_by_name(self, obj: Tariff) -> str:
        return self._name(obj.approved_by)

    def get_can_approve(self, obj: Tariff) -> bool:
        """This user may approve this draft (the permission and the second-person rule)."""
        user = self.context["request"].user
        mine = user.pk in {obj.created_by_id, obj.updated_by_id}
        return (
            obj.status == TariffStatus.DRAFT
            and self.context["may_approve"]
            and not (mine and self.context["two_person"])
        )


class RidePointSerializer(s.Serializer[Any]):
    lat = s.FloatField(min_value=-90, max_value=90)
    lng = s.FloatField(min_value=-180, max_value=180)


class RideCalculatorInputSerializer(s.Serializer[Any]):
    """The live calculator: a draft's own numbers, and two points or a distance."""

    tariff = RideTariffInputSerializer()
    pickup = RidePointSerializer(required=False, allow_null=True)
    drop = RidePointSerializer(required=False, allow_null=True)
    km = s.DecimalField(
        max_digits=6,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        allow_null=True,
    )
    zone_code = s.CharField(max_length=10, required=False, allow_blank=True, default="")
    at = s.DateTimeField(required=False, allow_null=True)
    prebook = s.BooleanField(default=False)

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        both = data.get("pickup") and data.get("drop")
        if not both and data.get("km") is None:
            raise s.ValidationError({"km": "Give a distance, or a pickup and a destination."})
        return data


class RideCalculationSerializer(s.Serializer[Any]):
    distance_m = s.IntegerField()
    duration_s = s.IntegerField(allow_null=True)
    approximate = s.BooleanField()
    fare = s.DecimalField(max_digits=12, decimal_places=2)
    breakdown = RideFareSerializer()


class RidePlaceSerializer(s.ModelSerializer[Place]):
    lat = s.FloatField(source="location.y", read_only=True)
    lng = s.FloatField(source="location.x", read_only=True)
    zone_code = s.CharField(source="zone.code", read_only=True, default="")

    class Meta:
        model = Place
        fields = ("id", "name_bn", "name_en", "lat", "lng", "zone_code", "sort", "is_active")
        read_only_fields = fields


class RidePlaceInputSerializer(s.Serializer[Any]):
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    lat = s.FloatField()
    lng = s.FloatField()
    sort = s.IntegerField(min_value=0, max_value=100_000, default=100)
    is_active = s.BooleanField(default=True)


class RideAreaSerializer(s.ModelSerializer[ServiceArea]):
    boundary = s.SerializerMethodField()

    class Meta:
        model = ServiceArea
        fields = ("id", "code", "name_bn", "name_en", "is_active", "boundary")
        read_only_fields = fields

    @extend_schema_field(dict)
    def get_boundary(self, obj: ServiceArea) -> Any:
        return json.loads(obj.boundary.geojson)


class RideAreaInputSerializer(s.Serializer[Any]):
    code = s.RegexField(r"^[A-Z0-9_-]{2,20}$")
    name_bn = s.CharField(max_length=100)
    name_en = s.CharField(max_length=100)
    boundary = s.JSONField()
    is_active = s.BooleanField(default=True)


class RideQuoteInputSerializer(s.Serializer[Any]):
    pickup = RidePointSerializer()
    drop = RidePointSerializer()
    party_size = s.IntegerField(min_value=1, max_value=99, default=1)
    prebook = s.BooleanField(default=False)
    pickup_at = s.DateTimeField(required=False, allow_null=True)


class RideQuoteSerializer(s.ModelSerializer[Quote]):
    breakdown = RideFareSerializer(read_only=True)
    tariff_version = s.IntegerField(source="tariff.version_no", read_only=True)

    class Meta:
        model = Quote
        fields = (
            "id",
            "tariff_version",
            "pickup_at",
            "party_size",
            "prebook",
            "distance_m",
            "duration_s",
            "approximate",
            "breakdown",
            "fare",
            "expires_at",
        )
        read_only_fields = fields


class RidePublicPlaceSerializer(s.Serializer[Any]):
    id = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField()


class RideFareBoxSerializer(s.Serializer[Any]):
    enabled = s.BooleanField()
    places = RidePublicPlaceSerializer(many=True)


class RidePublicFareQuerySerializer(s.Serializer[Any]):
    """The two ends: a landmark's id, or a latitude and a longitude."""

    from_place = s.UUIDField(required=False)
    from_lat = s.FloatField(required=False)
    from_lng = s.FloatField(required=False)
    to_place = s.UUIDField(required=False)
    to_lat = s.FloatField(required=False)
    to_lng = s.FloatField(required=False)

    def validate(self, data: dict[str, Any]) -> dict[str, Any]:
        for end in ("from", "to"):
            point = f"{end}_lat" in data and f"{end}_lng" in data
            if f"{end}_place" not in data and not point:
                raise s.ValidationError({end: "Give a place, or a latitude and a longitude."})
        return data


class RidePublicFareSerializer(s.Serializer[Any]):
    fare = s.DecimalField(max_digits=12, decimal_places=2)
    distance_m = s.IntegerField()
    duration_s = s.IntegerField()
    approximate = s.BooleanField()
    night = s.BooleanField()


class RideNameSerializer(s.Serializer[Any]):
    kind = s.ChoiceField(choices=["PLACE", "STREET", "WARD", "NONE"])
    name_bn = s.CharField(allow_blank=True)
    name_en = s.CharField(allow_blank=True)
