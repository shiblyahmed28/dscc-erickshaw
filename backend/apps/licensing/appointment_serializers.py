"""Appointment API shapes (X3.3). Staff only."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.geo.models import Ward

from .enums import AppointmentPurpose, AppointmentStatus
from .models import Appointment, AppointmentChange, AppointmentPlace, AppointmentSlot


def person_name(user: Any) -> str:
    return str(user.full_name_bn or user.full_name_en or user.email) if user else ""


class AppointmentPlaceSerializer(s.ModelSerializer):
    ward = s.PrimaryKeyRelatedField(queryset=Ward.objects.all(), allow_null=True, required=False)
    purposes = s.ListField(child=s.ChoiceField(choices=AppointmentPurpose.choices))

    class Meta:
        model = AppointmentPlace
        fields = [
            "id",
            "name_bn",
            "name_en",
            "address_bn",
            "address_en",
            "ward",
            "purposes",
            "is_active",
        ]


class AppointmentSlotSerializer(s.ModelSerializer):
    place_name_bn = s.CharField(source="place.name_bn", read_only=True)
    place_name_en = s.CharField(source="place.name_en", read_only=True)

    class Meta:
        model = AppointmentSlot
        fields = [
            "id",
            "place",
            "place_name_bn",
            "place_name_en",
            "date",
            "start_time",
            "end_time",
            "capacity",
            "booked",
            "is_open",
        ]
        read_only_fields = fields


class _AppointmentTimeRange(s.Serializer):
    start = s.TimeField()
    end = s.TimeField()


class AppointmentBulkSlotsInput(s.Serializer):
    place = s.UUIDField()
    date_from = s.DateField()
    date_to = s.DateField()
    weekdays = s.ListField(child=s.IntegerField(min_value=0, max_value=6), allow_empty=False)
    times = _AppointmentTimeRange(many=True)
    capacity = s.IntegerField(min_value=1, max_value=500)
    skip_holidays = s.BooleanField(default=True)


class AppointmentBulkSlotsResult(s.Serializer):
    created = s.IntegerField()


class _AppointmentApplication(s.Serializer):
    id = s.UUIDField()
    application_no = s.CharField()
    type = s.CharField()
    state = s.CharField()
    applicant_bn = s.CharField()
    applicant_en = s.CharField()


class _AppointmentOfficer(s.Serializer):
    id = s.UUIDField()
    name = s.CharField()


class AppointmentChangeSerializer(s.ModelSerializer):
    actor_name = s.SerializerMethodField()

    class Meta:
        model = AppointmentChange
        fields = ["id", "action", "at", "reason", "data", "actor_name"]
        read_only_fields = fields

    def get_actor_name(self, obj: AppointmentChange) -> str:
        return person_name(obj.actor)


class AppointmentSerializer(s.ModelSerializer):
    application = s.SerializerMethodField()
    officers = s.SerializerMethodField()
    place_name_bn = s.SerializerMethodField()
    place_name_en = s.SerializerMethodField()
    history = AppointmentChangeSerializer(many=True, read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id",
            "application",
            "purpose",
            "status",
            "slot",
            "place",
            "place_name_bn",
            "place_name_en",
            "location",
            "date",
            "start_time",
            "end_time",
            "officers",
            "note",
            "reason",
            "reschedule_count",
            "history",
        ]
        read_only_fields = fields

    @extend_schema_field(_AppointmentApplication)
    def get_application(self, obj: Appointment) -> dict[str, str]:
        app = obj.application
        person = app.applicant_person
        return {
            "id": str(app.pk),
            "application_no": app.application_no,
            "type": app.type,
            "state": app.state,
            "applicant_bn": person.name_bn if person else "",
            "applicant_en": person.name_en if person else "",
        }

    @extend_schema_field(_AppointmentOfficer(many=True))
    def get_officers(self, obj: Appointment) -> list[dict[str, str]]:
        return [{"id": str(u.pk), "name": person_name(u)} for u in obj.officers.all()]

    def get_place_name_bn(self, obj: Appointment) -> str:
        return obj.place.name_bn if obj.place else ""

    def get_place_name_en(self, obj: Appointment) -> str:
        return obj.place.name_en if obj.place else ""


class _TimeInput(s.Serializer):
    slot = s.UUIDField(required=False, allow_null=True)
    date = s.DateField(required=False, allow_null=True)
    start_time = s.TimeField(required=False, allow_null=True)
    end_time = s.TimeField(required=False, allow_null=True)
    place = s.UUIDField(required=False, allow_null=True)
    location = s.CharField(required=False, allow_blank=True, max_length=255, default="")


class AppointmentScheduleInput(_TimeInput):
    application = s.UUIDField()
    purpose = s.ChoiceField(choices=AppointmentPurpose.choices)
    officers = s.ListField(child=s.UUIDField(), required=False, default=list, max_length=20)
    note = s.CharField(required=False, allow_blank=True, max_length=300, default="")


class AppointmentRescheduleInput(_TimeInput):
    officers = s.ListField(child=s.UUIDField(), required=False, max_length=20)
    reason = s.CharField(required=False, allow_blank=True, max_length=300, default="")


class AppointmentCancelInput(s.Serializer):
    reason = s.CharField(max_length=300, allow_blank=True)


class AppointmentOutcomeInput(s.Serializer):
    status = s.ChoiceField(choices=[AppointmentStatus.DONE, AppointmentStatus.MISSED])


class AppointmentOfficerOption(s.Serializer):
    id = s.UUIDField()
    name = s.CharField()
    role_bn = s.CharField()
    role_en = s.CharField()


class LicensingApplicationOptions(s.Serializer):
    purposes = s.ListField(child=s.CharField())
    checklist_kinds = s.ListField(child=s.CharField())
    open = s.BooleanField()
