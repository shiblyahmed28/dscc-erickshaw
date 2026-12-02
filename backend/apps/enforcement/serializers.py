"""Enforcement serializers (W10.1)."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core import pii
from apps.core.permissions import user_has_permission
from apps.finance.serializers import InvoiceSerializer

from . import offences
from .enums import CLOSED_CASE_STATUSES, PayerRole, SubjectType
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


def _person(person: Any) -> dict[str, Any] | None:
    """Staff see the person in full (Revision X: no masking)."""
    if person is None:
        return None
    return {
        "id": str(person.pk),
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "nid": pii.plain_nid(person),
        "mobile": person.mobile,
    }


class CasePersonSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField(allow_blank=True)
    nid = serializers.CharField(allow_blank=True)
    mobile = serializers.CharField(allow_blank=True)


class CaseLabelSerializer(serializers.Serializer[Any]):
    bn = serializers.CharField(allow_blank=True)
    en = serializers.CharField(allow_blank=True)


class EnfCaseSerializer(serializers.ModelSerializer[EnfCase]):
    offence = EnfOffenceTypeSerializer(source="offence_type", read_only=True)
    offence_code = serializers.CharField(source="offence_type.offence_code", read_only=True)
    evidence = EnfEvidenceSerializer(many=True, read_only=True)
    invoice = InvoiceSerializer(source="fine_invoice", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    actions = serializers.SerializerMethodField()
    subject_label = serializers.SerializerMethodField()
    payer = serializers.SerializerMethodField()
    informed_owner = serializers.SerializerMethodField()
    identified_driver = serializers.SerializerMethodField()
    ward_number = serializers.IntegerField(source="ward.number", read_only=True, allow_null=True)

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
            "subject_label",
            "payer",
            "payer_role",
            "informed_owner",
            "identified_driver",
            "licence_no",
            "occurred_at",
            "place",
            "ward",
            "ward_number",
            "notes",
        ]
        read_only_fields = fields

    @extend_schema_field(CasePersonSerializer(allow_null=True))
    def get_payer(self, obj: EnfCase) -> dict[str, Any] | None:
        return _person(obj.owner_person)

    @extend_schema_field(CasePersonSerializer(allow_null=True))
    def get_informed_owner(self, obj: EnfCase) -> dict[str, Any] | None:
        owner = obj.vehicle_owner_person
        if owner is None or owner.pk == obj.owner_person_id:
            return None
        return _person(owner)

    @extend_schema_field(CasePersonSerializer(allow_null=True))
    def get_identified_driver(self, obj: EnfCase) -> dict[str, Any] | None:
        profile = obj.driver_profile
        return _person(profile.person) if profile is not None else None

    @extend_schema_field(CaseLabelSerializer)
    def get_subject_label(self, obj: EnfCase) -> dict[str, str]:
        """The plate, licence number or name the case is about."""
        if obj.licence_no:
            return {"bn": obj.licence_no, "en": obj.licence_no}
        if obj.registration is not None:
            return {"bn": obj.registration.plate_no_bn, "en": obj.registration.plate_no_en}
        person = obj.driver_profile.person if obj.driver_profile else obj.owner_person
        if obj.subject_type != SubjectType.VEHICLE.value and person is not None:
            return {"bn": person.name_bn, "en": person.name_en or person.name_bn}
        return {"bn": "", "en": ""}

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


class _SubjectInput(serializers.Serializer[Any]):
    subject_type = serializers.ChoiceField(choices=SubjectType.choices)
    subject_id = serializers.UUIDField()
    # X4.1: the driver identified in a vehicle case
    driver_profile_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class _FilingInput(_SubjectInput):
    police_division_id = serializers.UUIDField()
    occurred_at = serializers.DateTimeField(required=False, allow_null=True, default=None)
    place = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    ward_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    evidence_file_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, allow_empty=True
    )


class FileCaseInput(_FilingInput):
    offence_code = serializers.CharField(max_length=20)
    # the name of ``notes`` before X4.1, still accepted from a client that sends it
    resolution_note = serializers.CharField(
        max_length=300, required=False, allow_blank=True, default=""
    )


class FileCasesInput(_FilingInput):
    offence_codes = serializers.ListField(
        child=serializers.CharField(max_length=20), allow_empty=False, max_length=50
    )


class FiledCasesSerializer(serializers.Serializer[Any]):
    cases = EnfCaseSerializer(many=True)


class CasePreviewInput(_SubjectInput):
    offence_codes = serializers.ListField(
        child=serializers.CharField(max_length=20), required=False, max_length=50
    )


class SubjectSearchInput(serializers.Serializer[Any]):
    q = serializers.CharField(max_length=60)
    by_nid = serializers.BooleanField(required=False, default=False)


class SubjectHitSerializer(serializers.Serializer[Any]):
    subject_type = serializers.ChoiceField(choices=SubjectType.choices)
    subject_id = serializers.UUIDField()
    label = CaseLabelSerializer()  # type: ignore[assignment]  # the API field is "label"
    detail = serializers.CharField(allow_blank=True)


class SubjectSearchResult(serializers.Serializer[Any]):
    results = SubjectHitSerializer(many=True)


class _OptionOffence(serializers.Serializer[Any]):
    offence_code = serializers.CharField()
    title_bn = serializers.CharField()
    title_en = serializers.CharField()
    fine_amount = serializers.CharField()
    repeat_amount = serializers.CharField()


class _OptionDivision(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()


class _OptionWard(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    number = serializers.IntegerField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()
    division_id = serializers.UUIDField(allow_null=True)


class CaseOptionsSerializer(serializers.Serializer[Any]):
    offences = _OptionOffence(many=True)
    divisions = _OptionDivision(many=True)
    wards = _OptionWard(many=True)


class _DriverRow(serializers.Serializer[Any]):
    driver_profile_id = serializers.UUIDField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField(allow_blank=True)
    driver_no = serializers.CharField()


class _PreviewSubject(serializers.Serializer[Any]):
    subject_type = serializers.ChoiceField(choices=SubjectType.choices)
    subject_id = serializers.UUIDField()
    label = CaseLabelSerializer()  # type: ignore[assignment]  # the API field is "label"


class _PreviewFine(serializers.Serializer[Any]):
    offence_code = serializers.CharField()
    title_bn = serializers.CharField()
    title_en = serializers.CharField()
    amount = serializers.CharField()
    payable = serializers.CharField()
    is_repeat = serializers.BooleanField()


class CasePreviewSerializer(serializers.Serializer[Any]):
    subject = _PreviewSubject()
    payer = CasePersonSerializer(allow_null=True)
    payer_role = serializers.ChoiceField(choices=PayerRole.choices)
    informed_owner = CasePersonSerializer(allow_null=True)
    identified_driver = _DriverRow(allow_null=True)
    drivers = _DriverRow(many=True)
    driver_pays_when_identified = serializers.BooleanField()
    fines = _PreviewFine(many=True)
    total = serializers.CharField()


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
