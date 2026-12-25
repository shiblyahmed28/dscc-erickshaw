"""Compliance API shapes. Both languages are always returned (AGENTS.md rule 9)."""

from decimal import Decimal
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core import rules
from apps.finance import selectors as finance_selectors
from apps.finance.models import Invoice

from . import serials, services
from .enums import InspectionKind
from .models import (
    AnnualCycle,
    Checklist,
    ChecklistItem,
    FitnessCertificate,
    Inspection,
    InspectionCentre,
)


class CentreSerializer(serializers.ModelSerializer[InspectionCentre]):
    class Meta:
        model = InspectionCentre
        fields = ["id", "name_bn", "name_en", "kind", "is_sample"]


class ChecklistItemSerializer(serializers.ModelSerializer[ChecklistItem]):
    limit = serializers.SerializerMethodField()

    class Meta:
        model = ChecklistItem
        fields = [
            "code",
            "name_bn",
            "name_en",
            "criteria_bn",
            "criteria_en",
            "is_mandatory",
            "sort_order",
            "measure_unit",
            "limit_rule",
            "limit",
        ]

    def get_limit(self, obj: ChecklistItem) -> float | None:
        """The limit in force today, for the form's hint (the stored limit is set on completion)."""
        return float(rules.get(obj.limit_rule)) if obj.limit_rule else None


class ChecklistSerializer(serializers.ModelSerializer[Checklist]):
    items = ChecklistItemSerializer(many=True, read_only=True)

    class Meta:
        model = Checklist
        fields = ["id", "version", "effective_from", "effective_to", "approved_ref", "items"]


class ChecklistItemInput(serializers.Serializer[Any]):
    code = serializers.CharField(max_length=40)
    name_bn = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150)
    criteria_bn = serializers.CharField(required=False, allow_blank=True)
    criteria_en = serializers.CharField(required=False, allow_blank=True)
    is_mandatory = serializers.BooleanField(default=True)
    measure_unit = serializers.CharField(required=False, allow_blank=True, max_length=10)
    limit_rule = serializers.CharField(required=False, allow_blank=True, max_length=40)


class ChecklistCreateSerializer(serializers.Serializer[Any]):
    version = serializers.CharField(max_length=20)
    effective_from = serializers.DateField()
    approved_ref = serializers.CharField(required=False, allow_blank=True, max_length=150)
    items = ChecklistItemInput(many=True, allow_empty=False)


class CertificateSerializer(serializers.ModelSerializer[FitnessCertificate]):
    vehicle_id = serializers.UUIDField(read_only=True)
    chassis_no = serializers.CharField(source="vehicle.chassis_no", read_only=True)
    inspection_no = serializers.CharField(source="inspection.inspection_no", read_only=True)
    application_id = serializers.UUIDField(source="inspection.application_id", read_only=True)
    countersigned_by_name = serializers.SerializerMethodField()
    countersigned_by_designation = serializers.SerializerMethodField()
    inspector_name = serializers.SerializerMethodField()
    inspector_designation = serializers.SerializerMethodField()
    inspected_at = serializers.DateTimeField(source="inspection.inspected_at", read_only=True)

    class Meta:
        model = FitnessCertificate
        fields = [
            "id",
            "cert_no",
            "status",
            "vehicle_id",
            "chassis_no",
            "inspection_id",
            "inspection_no",
            "application_id",
            "issued_on",
            "valid_until",
            "countersigned_at",
            "countersigned_by_name",
            "countersigned_by_designation",
            "inspector_name",
            "inspector_designation",
            "inspected_at",
            "refusal_reason",
            "revoke_reason",
            "fee_status",
            "created_at",
        ]

    def get_countersigned_by_name(self, obj: FitnessCertificate) -> dict[str, str] | None:
        user = obj.countersigned_by
        if user is None:
            return None
        return {"bn": user.full_name_bn, "en": user.full_name_en}

    def get_countersigned_by_designation(self, obj: FitnessCertificate) -> dict[str, str] | None:
        user = obj.countersigned_by
        if user is None:
            return None
        return {"bn": user.designation_bn, "en": user.designation_en}

    def get_inspector_name(self, obj: FitnessCertificate) -> dict[str, str]:
        user = obj.inspection.inspector
        return {"bn": user.full_name_bn, "en": user.full_name_en}

    def get_inspector_designation(self, obj: FitnessCertificate) -> dict[str, str]:
        user = obj.inspection.inspector
        return {"bn": user.designation_bn, "en": user.designation_en}


class SerialCheckSerializer(serializers.Serializer[Any]):
    """X5.4: one recorded part number and the inspector's answer."""

    key = serializers.CharField()
    label_bn = serializers.CharField()
    label_en = serializers.CharField()
    recorded = serializers.CharField()
    matches = serializers.BooleanField(allow_null=True)


def reinspection_block(insp: Inspection) -> dict[str, str] | None:
    """For an inspection that calls for another one: why it cannot be started now, or None."""
    if not (insp.completed_at and insp.needs_reinspection):
        return None
    refused = services.reinspection_block(insp)
    if refused is None:
        return None
    return {
        "code": refused.code,
        "message_bn": refused.message_bn,
        "message_en": refused.message_en,
    }


class InspectionSerializer(serializers.ModelSerializer[Inspection]):
    vehicle_id = serializers.UUIDField(read_only=True)
    chassis_no = serializers.CharField(source="vehicle.chassis_no", read_only=True)
    zone_code = serializers.CharField(source="vehicle.op_zone.code", default="", read_only=True)
    checklist_version = serializers.CharField(source="checklist.version", read_only=True)
    centre = CentreSerializer(read_only=True)
    inspector_name = serializers.SerializerMethodField()
    inspector_designation = serializers.SerializerMethodField()
    certificate = serializers.SerializerMethodField()
    has_defect_notice = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()
    fee = serializers.SerializerMethodField()
    reinspection_block = serializers.SerializerMethodField()
    serial_checks = serializers.SerializerMethodField()
    chip_check = serializers.SerializerMethodField()

    class Meta:
        model = Inspection
        fields = [
            "id",
            "inspection_no",
            "kind",
            "vehicle_id",
            "chassis_no",
            "zone_code",
            "application_id",
            "checklist_version",
            "centre",
            "inspector_name",
            "inspector_designation",
            "inspected_at",
            "completed_at",
            "result",
            "defects_summary",
            "needs_reinspection",
            "reinspection_block",
            "has_defect_notice",
            "certificate",
            "items",
            "fee",
            "verification",
            "serial_checks",
            "chip_check",
            "notes",
        ]

    @extend_schema_field(SerialCheckSerializer(many=True))
    def get_serial_checks(self, obj: Inspection) -> list[dict[str, Any]]:
        if getattr(self.context.get("view"), "action", "") == "list":
            return []  # the inspection page asks for one
        return serials.required(obj)  # X16: switched off, the page asks for no part

    @extend_schema_field(serializers.DictField())
    def get_chip_check(self, obj: Inspection) -> dict[str, Any]:
        """X13.2: does this inspection need the chassis chip check, and what did it find. An
        officer sees the reason (this serializer is staff-only; a citizen never gets it)."""
        from apps.tags import chips

        if getattr(self.context.get("view"), "action", "") == "list":
            return {"required": False, "result": None}  # the inspection page asks for one
        return chips.inspection_state(obj)

    def get_inspector_name(self, obj: Inspection) -> dict[str, str]:
        return {"bn": obj.inspector.full_name_bn, "en": obj.inspector.full_name_en}

    @extend_schema_field(dict)
    def get_reinspection_block(self, obj: Inspection) -> dict[str, str] | None:
        """For an inspection that calls for another one: why it cannot be started now."""
        return reinspection_block(obj)

    def get_inspector_designation(self, obj: Inspection) -> dict[str, str]:
        return {"bn": obj.inspector.designation_bn, "en": obj.inspector.designation_en}

    def get_fee(self, obj: Inspection) -> dict[str, Any] | None:
        """The fitness invoice: the screen shows what is owed and whether it blocks completion."""
        inv = obj.invoice
        if inv is None:
            return None
        return {
            "invoice_id": str(inv.pk),
            "invoice_no": inv.invoice_no,
            "status": inv.status,
            "total": f"{inv.total:.2f}",
            "blocks_completion": rules.bool_("FITNESS_FEE_BEFORE_INSPECTION")
            and inv.status != "PAID",
        }

    def get_has_defect_notice(self, obj: Inspection) -> bool:
        return obj.defect_file_id is not None

    def get_certificate(self, obj: Inspection) -> dict[str, Any] | None:
        cert = getattr(obj, "certificate", None)
        return CertificateSerializer(cert).data if cert else None

    def get_items(self, obj: Inspection) -> list[dict[str, Any]]:
        """Every checklist item merged with what was recorded (empty before the first save)."""
        by_item = {r.item_id: r for r in obj.results.all()}
        out = []
        for item in obj.checklist.items.all():
            data = dict(ChecklistItemSerializer(item).data)
            res = by_item.get(item.pk)
            data["passed"] = res.passed if res else None
            data["measured_value"] = (
                float(res.measured_value) if res and res.measured_value is not None else None
            )
            data["limit_value"] = (
                float(res.limit_value) if res and res.limit_value is not None else None
            )
            data["remarks"] = res.remarks if res else ""
            data["photo_file_id"] = str(res.photo_file_id) if res and res.photo_file_id else None
            out.append(data)
        return out


class InspectionCreateSerializer(serializers.Serializer[Any]):
    vehicle = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=InspectionKind.choices, default=InspectionKind.INITIAL)
    application_id = serializers.UUIDField(required=False, allow_null=True)
    centre = serializers.UUIDField(required=False, allow_null=True)


class ResultInput(serializers.Serializer[Any]):
    item = serializers.CharField(max_length=40)
    passed = serializers.BooleanField(required=False, allow_null=True)
    measured_value = serializers.DecimalField(
        max_digits=8, decimal_places=2, required=False, allow_null=True, min_value=Decimal("0")
    )
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=300)
    photo_file = serializers.UUIDField(required=False, allow_null=True)


class ResultsSerializer(serializers.Serializer[Any]):
    results = ResultInput(many=True)


class ReasonSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=500)


# ------------------------------------------------------------------ dues and cycles (P4.1)


class DuesRowSerializer(serializers.Serializer[Any]):
    """One registration in the Dues list (annotated by ``dues.dues_queryset``)."""

    registration_id = serializers.UUIDField(source="pk")
    registration_no = serializers.CharField()
    vehicle_id = serializers.UUIDField()
    plate_no_bn = serializers.CharField()
    plate_no_en = serializers.CharField()
    zone_code = serializers.CharField(source="op_zone.code")
    owner_name_bn = serializers.CharField(source="owner_person.name_bn")
    owner_name_en = serializers.CharField(source="owner_person.name_en")
    capacity = serializers.IntegerField(source="vehicle.passenger_capacity")
    arrears = serializers.SerializerMethodField()
    overdue = serializers.BooleanField(source="has_overdue")
    due_soon = serializers.BooleanField(source="has_due_soon")
    next_due_on = serializers.SerializerMethodField()

    def get_arrears(self, obj: Any) -> str:
        return f"{obj.arrears:.2f}"

    def get_next_due_on(self, obj: Any) -> str | None:
        from . import dues

        d = dues.next_due(obj)
        return d.isoformat() if d else None


class AnnualCycleSerializer(serializers.ModelSerializer[AnnualCycle]):
    registration_no = serializers.CharField(source="registration.registration_no")
    invoice_no = serializers.CharField(source="invoice.invoice_no", default=None)
    invoice_status = serializers.CharField(source="invoice.status", default=None)
    invoice_id = serializers.UUIDField(allow_null=True, read_only=True)

    class Meta:
        model = AnnualCycle
        fields = [
            "id",
            "registration_id",
            "registration_no",
            "cycle_no",
            "request_no",
            "period_start",
            "period_end",
            "renewal_due_on",
            "status",
            "invoice_id",
            "invoice_no",
            "invoice_status",
            "waive_reason",
        ]
        read_only_fields = fields

    def to_representation(self, instance: AnnualCycle) -> dict[str, Any]:
        data = dict(super().to_representation(instance))
        request = self.context.get("request")
        invoice = instance.invoice
        if invoice is not None and request is not None:
            shown = finance_selectors.payee_scope(
                request.user, Invoice.objects.filter(pk=invoice.pk)
            )
            if not shown.exists():  # another payee's money (W3.1)
                data["invoice_id"] = data["invoice_no"] = data["invoice_status"] = None
        return data


class VerificationSerializer(serializers.Serializer[Any]):
    """The inspector's ticks (documents, NID, chassis) and notes (W6.2)."""

    verification = serializers.DictField(child=serializers.BooleanField(), required=False)
    # X5.4: {"motor": true, "battery": false, …} for the recorded part numbers
    serial_matches = serializers.DictField(child=serializers.BooleanField(), required=False)
    notes = serializers.CharField(max_length=2000, allow_blank=True, required=False)
