"""Enforcement serializers (W10.1)."""

from typing import Any

from rest_framework import serializers

from apps.finance.serializers import InvoiceSerializer

from .enums import CLOSED_CASE_STATUSES, SubjectType
from .models import EnfAccident, EnfCase, EnfEvidence, EnfOffenceType


class EnfOffenceTypeSerializer(serializers.ModelSerializer[EnfOffenceType]):
    class Meta:
        model = EnfOffenceType
        fields = [
            "id",
            "offence_code",
            "title_bn",
            "title_en",
            "description_bn",
            "description_en",
            "fine_amount",
            "is_active",
        ]
        read_only_fields = fields


class EnfEvidenceSerializer(serializers.ModelSerializer[EnfEvidence]):
    file_id = serializers.UUIDField(source="file.id", read_only=True)
    file_name = serializers.CharField(source="file.original_name", read_only=True)
    captured_by_name = serializers.SerializerMethodField()

    class Meta:
        model = EnfEvidence
        fields = [
            "id",
            "case",
            "file_id",
            "file_name",
            "sha256",
            "captured_at",
            "captured_by_name",
            "description_bn",
            "description_en",
        ]
        read_only_fields = fields

    def get_captured_by_name(self, obj: EnfEvidence) -> str:
        user = obj.captured_by
        return getattr(user, "name", "") or getattr(user, "email", "")


class EnfCaseSerializer(serializers.ModelSerializer[EnfCase]):
    offence = EnfOffenceTypeSerializer(source="offence_type", read_only=True)
    offence_code = serializers.CharField(source="offence_type.offence_code", read_only=True)
    evidence = EnfEvidenceSerializer(many=True, read_only=True)
    invoice = InvoiceSerializer(source="fine_invoice", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    actions = serializers.SerializerMethodField()

    class Meta:
        model = EnfCase
        fields = [
            "id",
            "case_no",
            "offence",
            "offence_code",
            "subject_type",
            "subject_id",
            "registration",
            "driver_profile",
            "owner_person",
            "police_division",
            "status",
            "status_display",
            "fine_amount",
            "fine_invoice",
            "invoice",
            "evidence",
            "actions",
            "filed_by",
            "filed_at",
            "resolved_by",
            "resolved_at",
            "resolution_note",
            "is_closed",
        ]
        read_only_fields = fields

    def get_actions(self, obj: EnfCase) -> list[dict[str, str]]:
        """DSCC action links for this case: suspend/cancel the registration when the subject is a
        vehicle with a live registration and the case is still open."""
        actions: list[dict[str, str]] = []
        if obj.status in CLOSED_CASE_STATUSES:
            return actions
        if obj.subject_type != SubjectType.VEHICLE.value or not obj.registration_id:
            return actions
        actions.append(
            {
                "action": "suspend",
                "label_bn": "নিবন্ধন স্থগিত",
                "label_en": "Suspend registration",
                "url": f"/api/v1/fleet/registrations/{obj.registration_id}/suspend/",
                "method": "POST",
            }
        )
        actions.append(
            {
                "action": "cancel",
                "label_bn": "নিবন্ধন বাতিল",
                "label_en": "Cancel registration",
                "url": f"/api/v1/fleet/registrations/{obj.registration_id}/cancel/",
                "method": "POST",
            }
        )
        return actions


class FileCaseInput(serializers.Serializer[Any]):
    offence_code = serializers.CharField(max_length=20)
    subject_type = serializers.ChoiceField(choices=SubjectType.choices)
    subject_id = serializers.UUIDField()
    police_division_id = serializers.UUIDField()
    evidence_file_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True
    )
    resolution_note = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )


class CaseActionInput(serializers.Serializer[Any]):
    resolution_note = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )


class AttachEvidenceInput(serializers.Serializer[Any]):
    file_ids = serializers.ListField(child=serializers.UUIDField())


class AccidentSerializer(serializers.ModelSerializer[EnfAccident]):
    vehicle_chassis = serializers.CharField(source="vehicle.chassis_no", read_only=True)
    reported_by_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = EnfAccident
        fields = [
            "id",
            "accident_no",
            "vehicle",
            "vehicle_chassis",
            "driver_profile",
            "owner_person",
            "police_division",
            "accident_date",
            "location_bn",
            "location_en",
            "description_bn",
            "description_en",
            "status",
            "status_display",
            "related_case",
            "reported_by",
            "reported_by_name",
            "reported_at",
            "resolved_by",
            "resolved_at",
            "resolution_note",
            "is_closed",
        ]
        read_only_fields = fields

    def get_reported_by_name(self, obj: EnfAccident) -> str:
        user = obj.reported_by
        return getattr(user, "name", "") or getattr(user, "email", "")


class AccidentInput(serializers.Serializer[Any]):
    vehicle_id = serializers.UUIDField(required=False, allow_null=True)
    driver_profile_id = serializers.UUIDField(required=False, allow_null=True)
    owner_person_id = serializers.UUIDField(required=False, allow_null=True)
    police_division_id = serializers.UUIDField()
    accident_date = serializers.DateField()
    location_bn = serializers.CharField(max_length=200)
    location_en = serializers.CharField(max_length=200)
    description_bn = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )
    description_en = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )
