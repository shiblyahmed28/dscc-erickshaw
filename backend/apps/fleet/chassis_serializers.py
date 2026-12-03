"""Chassis master serializers (R3.1)."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.core import pii

from .enums import BatteryType, ChassisPhotoView, ChassisStatus
from .models import (
    Battery,
    ChassisImportBatch,
    ChassisMaster,
    ChassisPhoto,
    ChassisSale,
    VehicleBattery,
)


class BatterySerializer(s.ModelSerializer[Battery]):
    class Meta:
        model = Battery
        fields = [
            "id",
            "type",
            "capacity_ah",
            "voltage_v",
            "brand",
            "serial_no",
            "purchase_date",
            "weight_kg",
            "count",
            "remarks",
        ]
        read_only_fields = fields


class BatteryWriteSerializer(s.Serializer[None]):
    type = s.ChoiceField(choices=BatteryType.choices, required=False)
    capacity_ah = s.DecimalField(
        max_digits=7, decimal_places=2, required=False, allow_null=True, min_value=0
    )
    voltage_v = s.DecimalField(
        max_digits=6, decimal_places=2, required=False, allow_null=True, min_value=0
    )
    brand = s.CharField(max_length=80, required=False, allow_blank=True)
    serial_no = s.CharField(max_length=80, required=False, allow_blank=True)
    purchase_date = s.DateField(required=False, allow_null=True)
    weight_kg = s.DecimalField(
        max_digits=6, decimal_places=2, required=False, allow_null=True, min_value=0
    )
    count = s.IntegerField(required=False, min_value=1, max_value=20)
    remarks = s.CharField(required=False, allow_blank=True)


class ChassisPhotoSerializer(s.ModelSerializer[ChassisPhoto]):
    class Meta:
        model = ChassisPhoto
        fields = ["id", "view", "file", "created_at"]
        read_only_fields = fields


class ChassisSaleSerializer(s.ModelSerializer[ChassisSale]):
    """A sale record; the buyer's NID in full (ADR-X01), never the code (only its hash exists)."""

    buyer_nid = s.SerializerMethodField()

    class Meta:
        model = ChassisSale
        fields = [
            "id",
            "method",
            "dealer_name",
            "sold_on",
            "invoice_no",
            "buyer_nid",
            "code_count",
            "code_issued_at",
            "is_current",
            "created_at",
        ]
        read_only_fields = fields

    @extend_schema_field(s.CharField())
    def get_buyer_nid(self, obj: ChassisSale) -> str:
        return pii.plain_nid(obj)


class ChassisSerializer(s.ModelSerializer[ChassisMaster]):
    manufacturer_name_bn = s.CharField(source="manufacturer.name_bn", read_only=True)
    manufacturer_name_en = s.CharField(source="manufacturer.name_en", read_only=True)
    manufacturer_code = s.CharField(source="manufacturer.code", read_only=True)
    battery = s.SerializerMethodField()
    photos = s.SerializerMethodField()
    locked = s.SerializerMethodField()
    sold = s.SerializerMethodField()
    frozen = s.SerializerMethodField()
    sales = ChassisSaleSerializer(many=True, read_only=True)

    class Meta:
        model = ChassisMaster
        fields = [
            "id",
            "manufacturer",
            "manufacturer_name_bn",
            "manufacturer_name_en",
            "manufacturer_code",
            "chassis_no",
            "motor_no",
            "chassis_no_raw",
            "motor_no_raw",
            "model",
            "manufacture_year",
            "colour",
            "seat_capacity",
            "body_type",
            "length_mm",
            "width_mm",
            "height_mm",
            "controller_no",
            "speedometer_no",
            "speed_limiter_kmh",
            "horn_db",
            "speedometer_fitted",
            "approved_model",
            "approval_status",
            "review_note",
            "verified_at",
            "decided_at",
            "batch",
            "status",
            "blocked_reason",
            "reserved_by_application_id",
            "used_by_vehicle",
            "import_batch",
            "remarks",
            "locked",
            "sold",
            "frozen",
            "frozen_at",
            "freeze_reason",
            "sales",
            "battery",
            "photos",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    @extend_schema_field(s.BooleanField())
    def get_locked(self, obj: ChassisMaster) -> bool:
        return obj.status in (ChassisStatus.RESERVED, ChassisStatus.USED)

    @extend_schema_field(s.BooleanField())
    def get_frozen(self, obj: ChassisMaster) -> bool:
        return obj.frozen_at is not None

    @extend_schema_field(s.BooleanField())
    def get_sold(self, obj: ChassisMaster) -> bool:
        return bool(obj.claim_code_hash or obj.sold_to_nid_hash)

    @extend_schema_field(BatterySerializer(allow_null=True))
    def get_battery(self, obj: ChassisMaster) -> dict[str, Any] | None:
        row = getattr(obj, "battery", None)
        return dict(BatterySerializer(row).data) if row is not None else None

    @extend_schema_field(ChassisPhotoSerializer(many=True))
    def get_photos(self, obj: ChassisMaster) -> list[dict[str, Any]]:
        rows = [p for p in obj.photos.all() if p.is_current]
        return [dict(ChassisPhotoSerializer(p).data) for p in rows]


class ChassisWriteSerializer(s.Serializer[None]):
    manufacturer = s.UUIDField()
    chassis_no = s.CharField(max_length=60)
    motor_no = s.CharField(max_length=60)
    model = s.CharField(max_length=100, required=False, allow_blank=True)
    manufacture_year = s.IntegerField(
        required=False, allow_null=True, min_value=1990, max_value=2100
    )
    colour = s.CharField(max_length=50, required=False, allow_blank=True)
    controller_no = s.CharField(max_length=60, required=False, allow_blank=True)
    speedometer_no = s.CharField(max_length=60, required=False, allow_blank=True)
    seat_capacity = s.IntegerField(required=False, min_value=2, max_value=4)
    body_type = s.CharField(max_length=60, required=False, allow_blank=True)
    length_mm = s.IntegerField(required=False, allow_null=True, min_value=0)
    width_mm = s.IntegerField(required=False, allow_null=True, min_value=0)
    height_mm = s.IntegerField(required=False, allow_null=True, min_value=0)
    remarks = s.CharField(required=False, allow_blank=True)
    battery = BatteryWriteSerializer(required=False, allow_null=True)
    # X2.2: who may register the chassis (X5.4 adds the manufacturer's sale screen); kept as hashes
    sale_code = s.CharField(max_length=40, required=False, allow_blank=True, write_only=True)
    buyer_nid = s.CharField(max_length=40, required=False, allow_blank=True, write_only=True)


class ChassisBlockSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=500)


class ChassisUnfreezeSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=500)


class ChassisPhotoWriteSerializer(s.Serializer[None]):
    view = s.ChoiceField(choices=ChassisPhotoView.choices)
    file = s.UUIDField()


class ChassisImportSerializer(s.Serializer[None]):
    file = s.FileField()
    dry_run = s.BooleanField(default=True)
    create_missing = s.BooleanField(default=False)


class ChassisBatchSerializer(s.ModelSerializer[ChassisImportBatch]):
    class Meta:
        model = ChassisImportBatch
        fields = [
            "id",
            "file_name",
            "rows",
            "created_count",
            "status",
            "created_at",
            "rolled_back_at",
        ]
        read_only_fields = fields


class VehicleBatterySerializer(s.ModelSerializer[VehicleBattery]):
    battery = BatterySerializer(read_only=True)
    is_current = s.SerializerMethodField()

    class Meta:
        model = VehicleBattery
        fields = ["id", "battery", "installed_on", "removed_on", "reason", "is_current"]
        read_only_fields = fields

    @extend_schema_field(s.BooleanField())
    def get_is_current(self, obj: VehicleBattery) -> bool:
        return obj.removed_on is None


class ReplaceBatterySerializer(BatteryWriteSerializer):
    reason = s.CharField(max_length=200)
    installed_on = s.DateField(required=False)


class ChassisSettingSerializer(s.Serializer[None]):
    fields_editable = s.BooleanField()
