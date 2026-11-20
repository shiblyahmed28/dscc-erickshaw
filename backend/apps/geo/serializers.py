from typing import Any

from rest_framework import serializers as s

from .enums import RestrictedReason, RouteStatus, SlowAreaKind
from .geometry import as_geojson
from .models import AdminZone, OpZone, RestrictedRoad, Route, SlowArea, Ward


class OpZoneSerializer(s.ModelSerializer[OpZone]):
    ward_count = s.IntegerField(read_only=True, default=0)

    class Meta:
        model = OpZone
        fields = [
            "id",
            "code",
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
