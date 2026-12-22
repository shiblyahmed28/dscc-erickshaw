"""Fleet serializers. Owners are shown by name and NID, in full (ADR-X01)."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.core import pii

from .enums import AcquiredBy, PhotoView, Shift
from .models import (
    ApprovedModel,
    DriverAssignment,
    Manufacturer,
    Vehicle,
    VehicleGarage,
    VehicleOwnership,
    VehiclePhoto,
)


class ManufacturerSerializer(s.ModelSerializer[Manufacturer]):
    seats = s.SerializerMethodField()
    licence_valid = s.SerializerMethodField()
    organisation_code = s.CharField(source="organisation.code", read_only=True, default=None)

    @extend_schema_field(s.ListField(child=s.IntegerField()))
    def get_seats(self, obj: Manufacturer) -> list[int]:
        return sorted(c.seats for c in obj.capacities.all())

    @extend_schema_field(s.BooleanField())
    def get_licence_valid(self, obj: Manufacturer) -> bool:
        from .manufacturers import licence_valid

        return licence_valid(obj)

    class Meta:
        model = Manufacturer
        fields = [
            "id",
            "code",
            "name_bn",
            "name_en",
            "phone",
            "email",
            "contact_person",
            "licence_no",
            "licence_valid_to",
            "address",
            "status",
            "is_active",
            "is_sample",
            "seats",
            "licence_valid",
            "organisation_code",
        ]
        read_only_fields = ["id"]


class ManufacturerWriteSerializer(s.Serializer[None]):
    code = s.CharField(max_length=30, required=False, allow_blank=True)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    phone = s.CharField(max_length=30, required=False, allow_blank=True)
    email = s.EmailField(required=False, allow_blank=True)
    contact_person = s.CharField(max_length=150, required=False, allow_blank=True)
    licence_no = s.CharField(max_length=60, required=False, allow_blank=True)
    licence_valid_to = s.DateField(required=False, allow_null=True)
    address = s.CharField(required=False, allow_blank=True)
    status = s.ChoiceField(
        choices=[("ACTIVE", "Active"), ("SUSPENDED", "Suspended")], required=False
    )
    is_active = s.BooleanField(required=False)
    seats = s.ListField(child=s.IntegerField(), required=False, allow_empty=False)
    # X18: also create the company's first administrator (set-password link to `email`)
    create_admin = s.BooleanField(required=False, default=False)


class ApprovedModelSerializer(s.ModelSerializer[ApprovedModel]):
    manufacturer_name_bn = s.CharField(source="manufacturer.name_bn", read_only=True)
    manufacturer_name_en = s.CharField(source="manufacturer.name_en", read_only=True)

    class Meta:
        model = ApprovedModel
        fields = [
            "id",
            "manufacturer",
            "manufacturer_name_bn",
            "manufacturer_name_en",
            "model_name",
            "passenger_capacity",
            "buet_ref",
            "approved_on",
            "status",
            "is_sample",
        ]
        read_only_fields = fields


class ModelWriteSerializer(s.Serializer[None]):
    manufacturer = s.UUIDField()
    model_name = s.CharField(max_length=100)
    passenger_capacity = s.ChoiceField(choices=[2, 4])
    buet_ref = s.CharField(max_length=120, required=False, allow_blank=True)
    approved_on = s.DateField(required=False, allow_null=True)


class ReasonSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=300, allow_blank=True)


class OwnerSerializer(s.Serializer[VehicleOwnership]):
    person_id = s.UUIDField(source="person.pk")
    name_bn = s.CharField(source="person.name_bn")
    name_en = s.CharField(source="person.name_en")
    nid = s.SerializerMethodField()
    owner_no = s.SerializerMethodField()
    since = s.SerializerMethodField()

    def get_nid(self, obj: VehicleOwnership) -> str:
        return pii.plain_nid(obj.person)

    def get_owner_no(self, obj: VehicleOwnership) -> str | None:
        profile = getattr(obj.person, "owner_profile", None)
        return profile.owner_no if profile else None

    def get_since(self, obj: VehicleOwnership) -> Any:
        return obj.period.lower


class DriverSerializer(s.Serializer[DriverAssignment]):
    id = s.UUIDField()
    shift = s.CharField()
    person_id = s.UUIDField(source="driver_person.pk")
    name_bn = s.CharField(source="driver_person.name_bn")
    name_en = s.CharField(source="driver_person.name_en")
    driver_no = s.SerializerMethodField()
    since = s.SerializerMethodField()

    def get_driver_no(self, obj: DriverAssignment) -> str | None:
        profile = getattr(obj.driver_person, "driver_profile", None)
        return profile.driver_no if profile else None

    def get_since(self, obj: DriverAssignment) -> Any:
        return obj.period.lower


class GarageLinkSerializer(s.Serializer[VehicleGarage]):
    id = s.UUIDField()
    garage_id = s.UUIDField(source="garage.pk")
    garage_no = s.CharField(source="garage.garage_no")
    name_bn = s.CharField(source="garage.name_bn")
    name_en = s.CharField(source="garage.name_en")
    ward_number = s.IntegerField(source="garage.ward.number")
    owner_is_vehicle_owner = s.SerializerMethodField()
    since = s.SerializerMethodField()

    def get_since(self, obj: VehicleGarage) -> Any:
        return obj.period.lower

    def get_owner_is_vehicle_owner(self, obj: VehicleGarage) -> bool:
        owner = self.context.get("owner_person_id")
        return owner is not None and obj.garage.owner_person_id == owner


class PhotoSerializer(s.ModelSerializer[VehiclePhoto]):
    class Meta:
        model = VehiclePhoto
        fields = ["id", "view", "file", "taken_at", "is_current"]
        read_only_fields = fields


class VehicleListSerializer(s.ModelSerializer[Vehicle]):
    model_name = s.CharField(source="model.model_name", default="", read_only=True)
    op_zone_code = s.CharField(source="op_zone.code", default=None, read_only=True)
    colour_hex = s.CharField(source="op_zone.colour_hex", default=None, read_only=True)
    owner_name_bn = s.SerializerMethodField()
    owner_name_en = s.SerializerMethodField()
    # X7.2: the vehicles of a garage whose licence has ended are flagged on the officer lists
    garage_licence_expired = s.SerializerMethodField()
    garage_licence_valid_to = s.DateField(read_only=True, default=None)

    class Meta:
        model = Vehicle
        fields = [
            "id",
            "chassis_no",
            "motor_no",
            "model",
            "model_name",
            "manufacturer_name_text",
            "passenger_capacity",
            "status",
            "op_zone",
            "op_zone_code",
            "colour_hex",
            "owner_name_bn",
            "owner_name_en",
            "garage_licence_expired",
            "garage_licence_valid_to",
            "created_at",
        ]
        read_only_fields = fields

    def _owner(self, obj: Vehicle) -> VehicleOwnership | None:
        cache: dict[Any, Any] = self.__dict__.setdefault("_owner_cache", {})
        if obj.pk not in cache:
            held = getattr(obj, "current_ownerships", None)
            cache[obj.pk] = (
                (held[0] if held else None)
                if held is not None
                else obj.ownerships.select_related("person").filter(period__upper_inf=True).first()
            )
        owner: VehicleOwnership | None = cache[obj.pk]
        return owner

    def get_garage_licence_expired(self, obj: Vehicle) -> bool:
        """True when the garage this vehicle is linked to today has a licence that has ended
        (X7.2: the officer lists flag those vehicles)."""
        if getattr(obj, "linked_garage_id", None) is None:
            return False
        return not getattr(obj, "garage_licence_live", True)

    def get_owner_name_bn(self, obj: Vehicle) -> str:
        owner = self._owner(obj)
        return owner.person.name_bn if owner else ""

    def get_owner_name_en(self, obj: Vehicle) -> str:
        owner = self._owner(obj)
        return owner.person.name_en if owner else ""


class VehicleDetailSerializer(VehicleListSerializer):
    owner = s.SerializerMethodField()
    garage = s.SerializerMethodField()
    drivers = s.SerializerMethodField()
    photos = s.SerializerMethodField()
    violation_count = s.SerializerMethodField()
    accident_count = s.SerializerMethodField()

    class Meta(VehicleListSerializer.Meta):
        fields = [
            *VehicleListSerializer.Meta.fields,
            "chassis_no_raw",
            "motor_no_raw",
            "controller_no",
            "body_colour",
            "manufacture_year",
            "insurance_policy_no",
            "battery_type",
            "battery_count",
            "owner",
            "garage",
            "drivers",
            "photos",
            "violation_count",
            "accident_count",
        ]
        read_only_fields = fields

    def get_owner(self, obj: Vehicle) -> Any:
        owner = self._owner(obj)
        return OwnerSerializer(owner).data if owner else None

    def get_garage(self, obj: Vehicle) -> Any:
        from . import selectors

        link = selectors.current_garage(obj)
        owner = self._owner(obj)
        ctx = {"owner_person_id": owner.person_id if owner else None}
        return GarageLinkSerializer(link, context=ctx).data if link else None

    def get_drivers(self, obj: Vehicle) -> Any:
        from . import selectors

        rows: Any = selectors.current_drivers(obj)
        return DriverSerializer(rows, many=True).data

    def get_photos(self, obj: Vehicle) -> Any:
        return PhotoSerializer(obj.photos.filter(is_current=True), many=True).data

    def get_violation_count(self, obj: Vehicle) -> int:
        from apps.enforcement import selectors as enforcement

        return enforcement.vehicle_violation_count(obj)

    def get_accident_count(self, obj: Vehicle) -> int:
        from apps.enforcement import selectors as enforcement

        return enforcement.vehicle_accident_count(obj)


_FIELDS = (
    "controller_no",
    "manufacturer_name_text",
    "body_colour",
    "insurance_policy_no",
    "battery_type",
)


class _VehicleWrite(s.Serializer[None]):
    chassis_no = s.CharField(max_length=60)
    motor_no = s.CharField(max_length=60)
    model = s.UUIDField(required=False, allow_null=True)
    passenger_capacity = s.IntegerField(min_value=1, max_value=11, required=False)
    op_zone = s.UUIDField(required=False, allow_null=True)
    controller_no = s.CharField(max_length=50, required=False, allow_blank=True)
    manufacturer_name_text = s.CharField(max_length=150, required=False, allow_blank=True)
    body_colour = s.CharField(max_length=50, required=False, allow_blank=True)
    manufacture_year = s.IntegerField(
        min_value=1990, max_value=2100, required=False, allow_null=True
    )
    insurance_policy_no = s.CharField(max_length=60, required=False, allow_blank=True)
    battery_type = s.CharField(max_length=60, required=False, allow_blank=True)
    battery_count = s.IntegerField(min_value=0, max_value=100, required=False, allow_null=True)


# public name for other apps (the counter wizard validates vehicle fields with it)
VehicleWriteSerializer = _VehicleWrite


class VehicleCreateSerializer(_VehicleWrite):
    """``NEW``: pick the approved chassis (``chassis_master``); the numbers and master fields come
    from it. ``MIGRATION`` (a vehicle that never had a chassis record): the numbers are typed
    (X2 audit: a typed chassis is only for migrated vehicles)."""

    owner_person = s.UUIDField()
    acquired_by = s.ChoiceField(
        choices=[AcquiredBy.NEW, AcquiredBy.MIGRATION], required=False, default=AcquiredBy.NEW
    )
    chassis_master = s.UUIDField(required=False)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.fields["chassis_no"].required = False
        self.fields["motor_no"].required = False

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        migrated = attrs.get("acquired_by", AcquiredBy.NEW) == AcquiredBy.MIGRATION
        if migrated:
            missing = {
                f: "This field is required." for f in ("chassis_no", "motor_no") if not attrs.get(f)
            }
            if missing:
                raise s.ValidationError(missing)
            if attrs.get("chassis_master"):
                raise s.ValidationError(
                    {"chassis_master": "A migrated vehicle has no chassis record."}
                )
        return attrs


class VehicleUpdateSerializer(_VehicleWrite):
    reason = s.CharField(max_length=300, required=False, allow_blank=True)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in ("chassis_no", "motor_no"):
            self.fields[field].required = False


class PhotoWriteSerializer(s.Serializer[None]):
    view = s.ChoiceField(choices=PhotoView.choices)
    file_id = s.UUIDField()


class AssignDriverSerializer(s.Serializer[None]):
    driver_person = s.UUIDField()
    shift = s.ChoiceField(choices=Shift.choices)
    start = s.DateField(required=False)


class EndAssignmentSerializer(s.Serializer[None]):
    assignment = s.UUIDField()
    reason = s.CharField(max_length=300, allow_blank=True)


class AssignGarageSerializer(s.Serializer[None]):
    garage = s.UUIDField()
    primary = s.BooleanField(required=False, default=True)
