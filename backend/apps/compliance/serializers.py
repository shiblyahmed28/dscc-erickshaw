"""Compliance API shapes. Both languages are always returned (AGENTS.md rule 9)."""

from typing import Any

from rest_framework import serializers

from apps.core import rules

from .enums import InspectionKind
from .models import Checklist, ChecklistItem, FitnessCertificate, Inspection, InspectionCentre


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


class InspectionSerializer(serializers.ModelSerializer[Inspection]):
    vehicle_id = serializers.UUIDField(read_only=True)
    chassis_no = serializers.CharField(source="vehicle.chassis_no", read_only=True)
    zone_code = serializers.CharField(source="vehicle.op_zone.code", default="", read_only=True)
    checklist_version = serializers.CharField(source="checklist.version", read_only=True)
    centre = CentreSerializer(read_only=True)
    inspector_name = serializers.SerializerMethodField()
    certificate = serializers.SerializerMethodField()
    has_defect_notice = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()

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
            "inspected_at",
            "completed_at",
            "result",
            "defects_summary",
            "needs_reinspection",
            "has_defect_notice",
            "certificate",
            "items",
        ]

    def get_inspector_name(self, obj: Inspection) -> dict[str, str]:
        return {"bn": obj.inspector.full_name_bn, "en": obj.inspector.full_name_en}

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
        max_digits=8, decimal_places=2, required=False, allow_null=True
    )
    remarks = serializers.CharField(required=False, allow_blank=True, max_length=300)
    photo_file = serializers.UUIDField(required=False, allow_null=True)


class ResultsSerializer(serializers.Serializer[Any]):
    results = ResultInput(many=True)


class ReasonSerializer(serializers.Serializer[Any]):
    reason = serializers.CharField(max_length=500)
