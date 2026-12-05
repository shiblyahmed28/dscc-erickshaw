from typing import Any

from rest_framework import serializers as s

from apps.core.language import validate_bangla

from .enums import GarageStatus, RestrictedReason, RouteStatus, SlowAreaKind
from .geometry import as_geojson
from .models import (
    AdminZone,
    Area,
    AreaImportBatch,
    ChargingPoint,
    Garage,
    OpZone,
    ParkingArea,
    RestrictedRoad,
    Route,
    SlowArea,
    UnlistedArea,
    Ward,
)


class OpZoneSerializer(s.ModelSerializer[OpZone]):
    ward_count = s.IntegerField(read_only=True, default=0)

    class Meta:
        model = OpZone
        fields = [
            "id",
            "code",
            "zone_number",
            "area_code_bn",
            "area_code_en",
            "name_bn",
            "name_en",
            "colour_name_bn",
            "colour_name_en",
            "colour_hex",
            "colour_print_code",
            "quota",
            "quota_approval_ref",
            "effective_from",
            "effective_to",
            "is_active",
            "is_sample",
            "ward_count",
        ]
        read_only_fields = fields


class OpZoneUpdateSerializer(s.Serializer[OpZone]):
    zone_number = s.IntegerField(required=False, allow_null=True)
    area_code_bn = s.CharField(max_length=4, required=False)
    area_code_en = s.CharField(max_length=4, required=False)
    name_bn = s.CharField(max_length=100, required=False)
    name_en = s.CharField(max_length=100, required=False)
    colour_name_bn = s.CharField(max_length=50, required=False)
    colour_name_en = s.CharField(max_length=50, required=False)
    colour_hex = s.CharField(max_length=7, required=False)
    colour_print_code = s.CharField(max_length=30, required=False, allow_blank=True)
    quota = s.IntegerField(required=False, allow_null=True)
    quota_approval_ref = s.CharField(max_length=120, required=False, allow_blank=True)
    effective_from = s.DateField(required=False, allow_null=True)
    effective_to = s.DateField(required=False, allow_null=True)
    is_active = s.BooleanField(required=False)


class AdminZoneSerializer(s.ModelSerializer[AdminZone]):
    class Meta:
        model = AdminZone
        fields = ["id", "number", "name_bn", "name_en", "boundary_source", "is_active"]
        read_only_fields = fields


class AdminZoneWriteSerializer(s.Serializer[AdminZone]):
    number = s.IntegerField(min_value=1, max_value=999)
    name_bn = s.CharField(max_length=100)
    name_en = s.CharField(max_length=100)
    is_active = s.BooleanField(required=False)


class WardSerializer(s.ModelSerializer[Ward]):
    op_zone_code = s.CharField(source="op_zone.code", read_only=True)

    class Meta:
        model = Ward
        fields = [
            "id",
            "number",
            "name_bn",
            "name_en",
            "admin_zone",
            "op_zone",
            "op_zone_code",
            "assignment_source",
            "boundary_source",
            "is_active",
        ]
        read_only_fields = fields


class WardUpdateSerializer(s.Serializer[Ward]):
    name_bn = s.CharField(max_length=100, required=False)
    name_en = s.CharField(max_length=100, required=False)
    admin_zone_id = s.UUIDField(required=False, allow_null=True)
    is_active = s.BooleanField(required=False)
    boundary = s.JSONField(required=False)


class WardAssignSerializer(s.Serializer[Ward]):
    zone = s.UUIDField()
    wards = s.ListField(child=s.UUIDField(), allow_empty=False, max_length=200)


class _GeometryMixin(s.ModelSerializer[Any]):
    geometry = s.SerializerMethodField()

    def get_geometry(self, obj: Any) -> dict[str, Any] | None:
        return as_geojson(obj.geom)


class RouteSerializer(s.ModelSerializer[Route]):
    class Meta:
        model = Route
        fields = [
            "id",
            "op_zone",
            "code",
            "name_bn",
            "name_en",
            "status",
            "approval_ref",
            "valid_from",
            "valid_to",
            "boundary_source",
            "is_active",
        ]
        read_only_fields = fields


class RouteDetailSerializer(RouteSerializer, _GeometryMixin):
    class Meta(RouteSerializer.Meta):
        fields = [*RouteSerializer.Meta.fields, "geometry"]
        read_only_fields = fields


class RouteWriteSerializer(s.Serializer[Route]):
    op_zone_id = s.UUIDField()
    code = s.CharField(max_length=30)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    status = s.ChoiceField(choices=RouteStatus.choices, required=False)
    approval_ref = s.CharField(max_length=120, required=False, allow_blank=True)
    valid_from = s.DateField(required=False, allow_null=True)
    valid_to = s.DateField(required=False, allow_null=True)
    is_active = s.BooleanField(required=False)
    geometry = s.JSONField(required=False)
    make_valid = s.BooleanField(required=False, default=False)


class RestrictedRoadSerializer(s.ModelSerializer[RestrictedRoad]):
    class Meta:
        model = RestrictedRoad
        fields = [
            "id",
            "name_bn",
            "name_en",
            "reason",
            "authority_ref",
            "valid_from",
            "valid_to",
            "boundary_source",
            "is_active",
        ]
        read_only_fields = fields


class RestrictedRoadDetailSerializer(RestrictedRoadSerializer, _GeometryMixin):
    class Meta(RestrictedRoadSerializer.Meta):
        fields = [*RestrictedRoadSerializer.Meta.fields, "geometry"]
        read_only_fields = fields


class RestrictedRoadWriteSerializer(s.Serializer[RestrictedRoad]):
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    reason = s.ChoiceField(choices=RestrictedReason.choices)
    authority_ref = s.CharField(max_length=120, required=False, allow_blank=True)
    valid_from = s.DateField(required=False, allow_null=True)
    valid_to = s.DateField(required=False, allow_null=True)
    is_active = s.BooleanField(required=False)
    geometry = s.JSONField(required=False)
    make_valid = s.BooleanField(required=False, default=False)


class SlowAreaSerializer(s.ModelSerializer[SlowArea]):
    class Meta:
        model = SlowArea
        fields = [
            "id",
            "name_bn",
            "name_en",
            "kind",
            "speed_limit_kmh",
            "boundary_source",
            "is_active",
        ]
        read_only_fields = fields


class SlowAreaDetailSerializer(SlowAreaSerializer, _GeometryMixin):
    class Meta(SlowAreaSerializer.Meta):
        fields = [*SlowAreaSerializer.Meta.fields, "geometry"]
        read_only_fields = fields


class SlowAreaWriteSerializer(s.Serializer[SlowArea]):
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    kind = s.ChoiceField(choices=SlowAreaKind.choices)
    speed_limit_kmh = s.IntegerField(min_value=1, max_value=200, required=False, allow_null=True)
    is_active = s.BooleanField(required=False)
    geometry = s.JSONField(required=False)
    make_valid = s.BooleanField(required=False, default=False)


class PublicZoneSerializer(s.ModelSerializer[OpZone]):
    class Meta:
        model = OpZone
        fields = [
            "code",
            "area_code_bn",
            "area_code_en",
            "name_bn",
            "name_en",
            "colour_name_bn",
            "colour_name_en",
            "colour_hex",
        ]
        read_only_fields = fields


class PlaceSerializer(s.ModelSerializer[Any]):
    """Garage / charging point / parking area as shown to staff: ward, zone colour, coordinates."""

    ward_number = s.IntegerField(source="ward.number", read_only=True)
    op_zone_code = s.CharField(source="ward.op_zone.code", read_only=True)
    colour_hex = s.CharField(source="ward.op_zone.colour_hex", read_only=True)
    lon = s.SerializerMethodField()
    lat = s.SerializerMethodField()

    def get_lon(self, obj: Any) -> float:
        return round(float(obj.location.x), 6)

    def get_lat(self, obj: Any) -> float:
        return round(float(obj.location.y), 6)

    _common = [
        "id",
        "name_bn",
        "name_en",
        "ward",
        "ward_number",
        "op_zone_code",
        "colour_hex",
        "lon",
        "lat",
        "capacity",
        "status",
        "is_sample",
        "is_active",
        "ward_overridden",
    ]


class GarageSerializer(PlaceSerializer):
    owner_name = s.SerializerMethodField()
    occupied_count = s.SerializerMethodField()
    over_capacity = s.SerializerMethodField()
    photo_file_id = s.SerializerMethodField()
    # X7.3: the licence's number and last day (the place's own columns, the mirror of the
    # licence) and the licence's status — the licence number is what the officers read where
    # the old approval number would have been.
    licence_status = s.SerializerMethodField()

    class Meta:
        model = Garage
        fields = [
            *PlaceSerializer._common,
            "garage_no",
            "owner_person",
            "owner_name",
            "address_bn",
            "address_en",
            "area",
            "area_other_text",
            "address_line",
            "has_charging",
            "uses_solar",
            "licence_no",
            "licence_valid_to",
            "licence_status",
            "charging_licence_no",
            "charging_licence_valid_to",
            "photo_file_id",
            "occupied_count",
            "over_capacity",
        ]
        read_only_fields = fields

    def get_owner_name(self, obj: Garage) -> str:
        owner = obj.owner_person
        return (owner.name_bn or owner.name_en) if owner else ""

    def get_occupied_count(self, obj: Garage) -> int:
        return obj.occupied_count()

    def get_over_capacity(self, obj: Garage) -> bool:
        return obj.over_capacity

    def get_photo_file_id(self, obj: Garage) -> str | None:
        return str(obj.photo_file_id) if obj.photo_file_id else None

    def get_licence_status(self, obj: Garage) -> str:
        from .licensing_view import licence_status

        return licence_status(obj)


class ChargingPointSerializer(PlaceSerializer):
    class Meta:
        model = ChargingPoint
        fields = [*PlaceSerializer._common, "licence_no", "licence_valid_to", "operator_name"]
        read_only_fields = fields


class ParkingAreaSerializer(ChargingPointSerializer):
    class Meta:
        model = ParkingArea
        fields = ChargingPointSerializer.Meta.fields
        read_only_fields = fields


class _PlaceWrite(s.Serializer[None]):
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    lon = s.FloatField()
    lat = s.FloatField()
    ward = s.UUIDField(required=False, allow_null=True)
    ward_override_reason = s.CharField(max_length=300, required=False, allow_blank=True)
    capacity = s.IntegerField(min_value=0, max_value=100000, required=False)
    is_sample = s.BooleanField(required=False)

    def validate_name_bn(self, value: str) -> str:  # the Bangla rule (W5.3)
        return validate_bangla(value)


class GarageWriteSerializer(_PlaceWrite):
    owner_person = s.UUIDField(required=False, allow_null=True)
    address_bn = s.CharField(required=False, allow_blank=True)
    address_en = s.CharField(required=False, allow_blank=True)
    area = s.UUIDField(required=False, allow_null=True)
    area_other_text = s.CharField(max_length=150, required=False, allow_blank=True)
    address_line = s.CharField(max_length=200, required=False, allow_blank=True)
    has_charging = s.BooleanField(required=False)
    uses_solar = s.BooleanField(required=False)
    # X7.3: the licence columns (the garage's own and the charging point's) are **not**
    # writable by hand — they are the mirror of the licences, written by the licence module.
    photo_file_id = s.UUIDField(required=False, allow_null=True)

    def validate_address_bn(self, value: str) -> str:
        return validate_bangla(value)

    def validate_area_other_text(self, value: str) -> str:
        return validate_bangla(value)

    def validate_address_line(self, value: str) -> str:
        return validate_bangla(value)


class PlaceWriteSerializer(_PlaceWrite):
    licence_no = s.CharField(max_length=50, required=False, allow_blank=True)
    licence_valid_to = s.DateField(required=False, allow_null=True)
    operator_name = s.CharField(max_length=150, required=False, allow_blank=True)


class PlaceStatusSerializer(s.Serializer[None]):
    status = s.ChoiceField(choices=GarageStatus.choices)
    reason = s.CharField(max_length=300, required=False, allow_blank=True)


class AreaSerializer(s.ModelSerializer[Area]):
    ward_number = s.IntegerField(source="ward.number", read_only=True)
    effective_op_zone = s.UUIDField(source="effective_op_zone_id", read_only=True)
    effective_op_zone_code = s.CharField(read_only=True)
    zone_is_override = s.SerializerMethodField()
    lon = s.SerializerMethodField()
    lat = s.SerializerMethodField()

    class Meta:
        model = Area
        fields = [
            "id",
            "ward",
            "ward_number",
            "name_en",
            "name_bn",
            "aliases",
            "op_zone_override",
            "effective_op_zone",
            "effective_op_zone_code",
            "zone_is_override",
            "lon",
            "lat",
            "source",
            "is_active",
        ]
        read_only_fields = fields

    def get_zone_is_override(self, obj: Area) -> bool:
        return obj.op_zone_override_id is not None

    def get_lon(self, obj: Area) -> float | None:
        return None if obj.location is None else round(obj.location.x, 6)

    def get_lat(self, obj: Area) -> float | None:
        return None if obj.location is None else round(obj.location.y, 6)


class AreaWriteSerializer(s.Serializer[Area]):
    ward_id = s.UUIDField(required=False)
    name_en = s.CharField(max_length=150, required=False, allow_blank=True)
    name_bn = s.CharField(max_length=150, required=False, allow_blank=True)
    aliases = s.ListField(child=s.CharField(max_length=150), required=False, max_length=30)
    op_zone_override_id = s.UUIDField(required=False, allow_null=True)
    is_active = s.BooleanField(required=False)


class AreaTextSerializer(s.Serializer[Area]):
    text = s.CharField(allow_blank=True, max_length=60000)
    apply = s.BooleanField(default=False)


class AreaImportSerializer(s.Serializer[Area]):
    file = s.FileField()
    dry_run = s.BooleanField(default=True)


class AreaBatchSerializer(s.ModelSerializer[AreaImportBatch]):
    class Meta:
        model = AreaImportBatch
        fields = [
            "id",
            "file_name",
            "rows",
            "created_count",
            "updated_count",
            "status",
            "created_at",
            "rolled_back_at",
        ]
        read_only_fields = fields


class UnlistedAreaSerializer(s.ModelSerializer[UnlistedArea]):
    ward_number = s.IntegerField(source="ward.number", read_only=True, default=None)

    class Meta:
        model = UnlistedArea
        fields = [
            "id",
            "ward",
            "ward_number",
            "text",
            "source_ref",
            "status",
            "area",
            "created_at",
            "resolved_at",
        ]
        read_only_fields = fields


class UnlistedAddSerializer(s.Serializer[UnlistedArea]):
    ward = s.UUIDField()
    name_en = s.CharField(max_length=150, allow_blank=True, required=False, default="")
    name_bn = s.CharField(max_length=150, allow_blank=True, required=False, default="")
