from typing import Any

from rest_framework import serializers

from .enums import MAX_PROPOSED_DATES
from .models import (
    InspectionBooking,
    InspectionPlace,
    InspectionSlot,
    PoliceDivision,
    PoliceDivisionWard,
)


class DivisionSerializer(serializers.ModelSerializer):
    ward_count = serializers.SerializerMethodField()
    unreviewed_wards = serializers.SerializerMethodField()

    class Meta:
        model = PoliceDivision
        fields = [
            "id",
            "code",
            "name_bn",
            "name_en",
            "sort_order",
            "is_active",
            "ward_count",
            "unreviewed_wards",
        ]
        read_only_fields = ["id", "ward_count", "unreviewed_wards"]

    def get_ward_count(self, obj: PoliceDivision) -> int:
        return int(obj.wards.count())

    def get_unreviewed_wards(self, obj: PoliceDivision) -> int:
        return int(obj.wards.filter(needs_review=True).count())


class WardMapSerializer(serializers.ModelSerializer):
    ward_id = serializers.SerializerMethodField()
    ward_number = serializers.IntegerField(source="ward.number", read_only=True)
    ward_name_bn = serializers.CharField(source="ward.name_bn", read_only=True)
    ward_name_en = serializers.CharField(source="ward.name_en", read_only=True)

    class Meta:
        model = PoliceDivisionWard
        fields = [
            "ward_id",
            "ward_number",
            "ward_name_bn",
            "ward_name_en",
            "division",
            "needs_review",
        ]

    def get_ward_id(self, obj: PoliceDivisionWard) -> str:
        return str(obj.ward_id)


class WardMapWriteSerializer(serializers.Serializer):
    division = serializers.PrimaryKeyRelatedField(
        queryset=PoliceDivision.objects.filter(is_active=True)
    )
    reviewed = serializers.BooleanField(default=True)


class PlaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = InspectionPlace
        fields = [
            "id",
            "division",
            "name_bn",
            "name_en",
            "address_bn",
            "address_en",
            "latitude",
            "longitude",
            "is_active",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # a place is either on the map (both numbers) or not (neither)
        lat = attrs.get("latitude", getattr(self.instance, "latitude", None))
        lon = attrs.get("longitude", getattr(self.instance, "longitude", None))
        if (lat is None) != (lon is None):
            raise serializers.ValidationError(
                {"latitude": "Give both latitude and longitude, or neither."}
            )
        return attrs


class SlotSerializer(serializers.ModelSerializer):
    place_name_bn = serializers.CharField(source="place.name_bn", read_only=True)
    place_name_en = serializers.CharField(source="place.name_en", read_only=True)
    division = serializers.UUIDField(source="place.division_id", read_only=True)
    used = serializers.SerializerMethodField()
    free = serializers.SerializerMethodField()

    class Meta:
        model = InspectionSlot
        fields = [
            "id",
            "place",
            "place_name_bn",
            "place_name_en",
            "division",
            "date",
            "start_time",
            "end_time",
            "capacity",
            "is_open",
            "used",
            "free",
        ]

    def get_used(self, obj: InspectionSlot) -> int:
        value = getattr(obj, "used", None)
        if value is None:
            from . import selectors

            value = selectors.used(obj)
        return int(value)

    def get_free(self, obj: InspectionSlot) -> int:
        return max(0, obj.capacity - self.get_used(obj))


class PublishSlotsSerializer(serializers.Serializer):
    place = serializers.PrimaryKeyRelatedField(
        queryset=InspectionPlace.objects.filter(is_active=True)
    )
    dates = serializers.ListField(child=serializers.DateField(), min_length=1, max_length=62)
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    capacity = serializers.IntegerField(min_value=1, max_value=200)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError({"end_time": "End must be after the start."})
        return attrs


class BookingSerializer(serializers.ModelSerializer):
    application_no = serializers.CharField(source="application.application_no", read_only=True)
    application_state = serializers.CharField(source="application.state", read_only=True)
    division_name_bn = serializers.CharField(source="division.name_bn", read_only=True)
    division_name_en = serializers.CharField(source="division.name_en", read_only=True)
    place_name_bn = serializers.SerializerMethodField()
    place_name_en = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    assigned_to_name_bn = serializers.SerializerMethodField()
    applicant_name_bn = serializers.SerializerMethodField()

    class Meta:
        model = InspectionBooking
        fields = [
            "id",
            "application",
            "application_no",
            "application_state",
            "division",
            "division_name_bn",
            "division_name_en",
            "status",
            "proposed_dates",
            "note",
            "slot",
            "place",
            "place_name_bn",
            "place_name_en",
            "scheduled_on",
            "start_time",
            "end_time",
            "assigned_to",
            "assigned_to_name",
            "assigned_to_name_bn",
            "applicant_name_bn",
            "reschedule_count",
            "reason",
            "confirmed_at",
            "created_at",
        ]

    def get_place_name_bn(self, obj: InspectionBooking) -> str:
        return obj.place.name_bn if obj.place else ""

    def get_place_name_en(self, obj: InspectionBooking) -> str:
        return obj.place.name_en if obj.place else ""

    def get_assigned_to_name(self, obj: InspectionBooking) -> str:
        user = obj.assigned_to
        return (user.full_name_en or user.full_name_bn or user.email) if user else ""

    def get_assigned_to_name_bn(self, obj: InspectionBooking) -> str:
        user = obj.assigned_to
        return (user.full_name_bn or user.full_name_en or user.email) if user else ""

    def get_applicant_name_bn(self, obj: InspectionBooking) -> str:
        person = obj.application.applicant_person
        return person.name_bn if person else ""


class ConfirmSerializer(serializers.Serializer):
    """Confirm as asked (nothing given), into a slot, or at a place, date and time."""

    slot = serializers.PrimaryKeyRelatedField(
        queryset=InspectionSlot.objects.all(), required=False, allow_null=True
    )
    place = serializers.PrimaryKeyRelatedField(
        queryset=InspectionPlace.objects.all(), required=False, allow_null=True
    )
    date = serializers.DateField(required=False, allow_null=True)
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)


class RescheduleSerializer(ConfirmSerializer):
    reason = serializers.CharField(max_length=300, allow_blank=True, default="")


class CancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, allow_blank=True, default="")


class CitizenBookSerializer(serializers.Serializer):
    slot = serializers.PrimaryKeyRelatedField(
        queryset=InspectionSlot.objects.all(), required=False, allow_null=True
    )
    dates = serializers.ListField(
        child=serializers.DateField(), required=False, max_length=MAX_PROPOSED_DATES
    )
    note = serializers.CharField(max_length=300, allow_blank=True, default="")


class RouteSerializer(serializers.Serializer):
    division = serializers.PrimaryKeyRelatedField(
        queryset=PoliceDivision.objects.filter(is_active=True)
    )
