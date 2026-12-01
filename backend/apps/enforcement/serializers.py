"""Enforcement serializers (W10.1)."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.permissions import user_has_permission
from apps.finance.serializers import InvoiceSerializer

from . import offences
from .enums import CLOSED_CASE_STATUSES, SubjectType
from .models import EnfAccident, EnfCase, EnfEvidence, EnfOffenceFine, EnfOffenceType


class EnfOffenceFineSerializer(serializers.ModelSerializer[EnfOffenceFine]):
    class Meta:
        model = EnfOffenceFine
        fields = [
            "id",
            "code",
            "fine_amount",
            "repeat_amount",
            "vat_applicable",
            "effective_from",
            "effective_to",
        ]
        read_only_fields = fields


class EnfOffenceTypeSerializer(serializers.ModelSerializer[EnfOffenceType]):
    """An offence with the fine in effect today (``fine_amount``, ``repeat_amount``: null when no
    version is in effect) and the next scheduled change."""

    fine_amount = serializers.SerializerMethodField()
    repeat_amount = serializers.SerializerMethodField()
    current = serializers.SerializerMethodField()
    upcoming = serializers.SerializerMethodField()

    class Meta:
        model = EnfOffenceType
        fields = [
            "id",
            "offence_code",
            "title_bn",
            "title_en",
            "description_bn",
            "description_en",
            "rule_ref",
            "fine_amount",
            "repeat_amount",
            "current",
            "upcoming",
            "is_active",
        ]
        read_only_fields = fields

    def _current(self, obj: EnfOffenceType) -> EnfOffenceFine | None:
        cache: dict[Any, EnfOffenceFine | None] = self.__dict__.setdefault("_fine_now", {})
        if obj.pk not in cache:
            cache[obj.pk] = offences.version_on(obj)
        return cache[obj.pk]

    def get_fine_amount(self, obj: EnfOffenceType) -> str | None:
        v = self._current(obj)
        return f"{v.fine_amount:.2f}" if v else None

    def get_repeat_amount(self, obj: EnfOffenceType) -> str | None:
        v = self._current(obj)
        return f"{v.repeat_amount:.2f}" if v else None

    @extend_schema_field(EnfOffenceFineSerializer(allow_null=True))
    def get_current(self, obj: EnfOffenceType) -> dict[str, Any] | None:
        v = self._current(obj)
        return EnfOffenceFineSerializer(v).data if v else None

    @extend_schema_field(EnfOffenceFineSerializer(allow_null=True))
    def get_upcoming(self, obj: EnfOffenceType) -> dict[str, Any] | None:
        v = offences.upcoming(obj)
        return EnfOffenceFineSerializer(v).data if v else None


class OffenceCreateInput(serializers.Serializer[Any]):
    offence_code = serializers.CharField(max_length=20)
    title_bn = serializers.CharField(max_length=150)
    title_en = serializers.CharField(max_length=150)
    description_bn = serializers.CharField(max_length=300, required=False, allow_blank=True)
    description_en = serializers.CharField(max_length=300, required=False, allow_blank=True)
    rule_ref = serializers.CharField(max_length=120, required=False, allow_blank=True)
    fine_amount = serializers.CharField(max_length=20)
    repeat_amount = serializers.CharField(max_length=20, required=False, allow_blank=True)
    vat_applicable = serializers.BooleanField(required=False, default=False)
    effective_from = serializers.DateField(required=False)


class OffenceUpdateInput(serializers.Serializer[Any]):
    title_bn = serializers.CharField(max_length=150, required=False)
    title_en = serializers.CharField(max_length=150, required=False)
    description_bn = serializers.CharField(max_length=300, required=False, allow_blank=True)
    description_en = serializers.CharField(max_length=300, required=False, allow_blank=True)
    rule_ref = serializers.CharField(max_length=120, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class FineChangeInput(serializers.Serializer[Any]):
    fine_amount = serializers.CharField(max_length=20)
    repeat_amount = serializers.CharField(max_length=20, required=False, allow_blank=True)
    vat_applicable = serializers.BooleanField(required=False, allow_null=True, default=None)
    effective_from = serializers.DateField()
    reason = serializers.CharField(max_length=300)
    dry_run = serializers.BooleanField(required=False, default=False)


class FineChangeResult(serializers.Serializer[Any]):
    plan = serializers.DictField()
    version = EnfOffenceFineSerializer(allow_null=True)


class FineDeleteInput(serializers.Serializer[Any]):
    version_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=300)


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
        if user is None:
            return ""
        return user.full_name_en or user.full_name_bn  # never the email address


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
            "application",
            "driver_profile",
            "owner_person",
            "police_division",
            "status",
            "status_display",
            "fine_amount",
            "offence_fine",
            "is_repeat",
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

    def get_actions(self, obj: EnfCase) -> list[dict[str, Any]]:
        """DSCC action links for this case: suspend the registration because of the case, when
        the subject is a vehicle with a registration, the case is still open and the reader holds
        ``registration.suspend_for_case`` (the API checks it again)."""
        actions: list[dict[str, Any]] = []
        if obj.status in CLOSED_CASE_STATUSES:
            return actions
        if obj.subject_type != SubjectType.VEHICLE.value or not obj.registration_id:
            return actions
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not user_has_permission(user, "registration.suspend_for_case"):
            return actions
        actions.append(
            {
                "action": "suspend",
                "label_bn": "মামলার কারণে নিবন্ধন স্থগিত",
                "label_en": "Suspend registration for this case",
                "url": f"/api/v1/fleet/registrations/{obj.registration_id}/suspend/",
                "method": "POST",
                "case_id": str(obj.pk),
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
        if user is None:
            return ""
        return user.full_name_en or user.full_name_bn  # never the email address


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
