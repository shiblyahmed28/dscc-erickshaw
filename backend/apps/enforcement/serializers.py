"""Enforcement serializers (W10.1)."""

from typing import Any

from rest_framework import serializers

from apps.finance.serializers import InvoiceSerializer

from .enums import SubjectType
from .models import EnfCase, EnfEvidence, EnfOffenceType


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
    evidence = EnfEvidenceSerializer(many=True, read_only=True)
    invoice = InvoiceSerializer(source="fine_invoice", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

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
            "filed_by",
            "filed_at",
            "resolved_by",
            "resolved_at",
            "resolution_note",
            "is_closed",
        ]
        read_only_fields = fields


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
