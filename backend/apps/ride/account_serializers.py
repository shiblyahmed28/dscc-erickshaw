from typing import Any, cast

from rest_framework import serializers as s

from . import onboarding
from .account_models import DriverVehicleLink, EmergencyContact, RideAccount, RideDriver
from .enums import AccountStatus, ConsentMethod, DriverStatus, Language, Platform


class RideOtpStartSerializer(s.Serializer[Any]):
    mobile = s.CharField(max_length=20)


class RideOtpVerifySerializer(s.Serializer[Any]):
    mobile = s.CharField(max_length=20)
    code = s.CharField(max_length=8)
    device_id = s.RegexField(r"^[A-Za-z0-9._-]{8,64}$")
    platform = s.ChoiceField(choices=Platform.choices)
    language = s.ChoiceField(choices=Language.choices, default=Language.BN)


class RideRefreshSerializer(s.Serializer[Any]):
    refresh_token = s.CharField(max_length=100)
    device_id = s.CharField(max_length=64)


class RideLogoutSerializer(s.Serializer[Any]):
    refresh_token = s.CharField(max_length=100)


class RideContactSerializer(s.ModelSerializer[EmergencyContact]):
    class Meta:
        model = EmergencyContact
        fields = ("id", "name", "mobile")
        read_only_fields = ("id",)


class RideMeSerializer(s.ModelSerializer[RideAccount]):
    contacts = RideContactSerializer(many=True, read_only=True)
    is_driver = s.SerializerMethodField()

    class Meta:
        model = RideAccount
        fields = ("id", "mobile", "name", "email", "language", "contacts", "is_driver")
        read_only_fields = ("id", "mobile")

    def get_is_driver(self, account: RideAccount) -> bool:
        return hasattr(account, "driver")


class RideMeInputSerializer(s.Serializer[Any]):
    name = s.CharField(max_length=150, required=False)
    email = s.EmailField(max_length=254, required=False, allow_blank=True)
    language = s.ChoiceField(choices=Language.choices, required=False)


class RideSessionSerializer(s.Serializer[Any]):
    access_token = s.CharField()
    expires_in = s.IntegerField()
    refresh_token = s.CharField()


class RideSignedInSerializer(RideSessionSerializer):
    account = RideMeSerializer()


class RideLicenceInputSerializer(s.Serializer[Any]):
    licence_no = s.CharField(max_length=60)
    date_of_birth = s.DateField()


class RideCodeSerializer(s.Serializer[Any]):
    code = s.CharField(max_length=8)


class RideVehicleInputSerializer(s.Serializer[Any]):
    registration_no = s.CharField(max_length=60)


class RideReasonSerializer(s.Serializer[Any]):
    code = s.CharField()
    message_bn = s.CharField()
    message_en = s.CharField()


class RideLinkSerializer(s.ModelSerializer[DriverVehicleLink]):
    registration_no = s.SerializerMethodField()
    plate_no_bn = s.SerializerMethodField()
    plate_no_en = s.SerializerMethodField()
    method = s.ChoiceField(choices=ConsentMethod.choices, read_only=True)
    usable = s.SerializerMethodField()
    problems = s.SerializerMethodField()

    class Meta:
        model = DriverVehicleLink
        fields = (
            "id",
            "vehicle_id",
            "registration_no",
            "plate_no_bn",
            "plate_no_en",
            "method",
            "valid_until",
            "usable",
            "problems",
        )
        read_only_fields = fields

    def _registration(self, link: DriverVehicleLink) -> Any:
        rows = sorted(link.vehicle.registrations.all(), key=lambda r: r.created_at)
        return rows[-1] if rows else None

    def get_registration_no(self, link: DriverVehicleLink) -> str:
        return getattr(self._registration(link), "registration_no", "")

    def get_plate_no_bn(self, link: DriverVehicleLink) -> str:
        return getattr(self._registration(link), "plate_no_bn", "")

    def get_plate_no_en(self, link: DriverVehicleLink) -> str:
        return getattr(self._registration(link), "plate_no_en", "")

    def _problems(self, link: DriverVehicleLink) -> list[Any]:
        known = cast(dict[str, Any], self.context).setdefault("link_problems", {})
        if link.pk not in known:
            known[link.pk] = onboarding.link_problems(link)
        return list(known[link.pk])

    def get_usable(self, link: DriverVehicleLink) -> bool:
        return not self._problems(link)

    def get_problems(self, link: DriverVehicleLink) -> list[dict[str, str]]:
        return [
            {"code": p.code, "message_bn": p.message_bn, "message_en": p.message_en}
            for p in self._problems(link)
        ]


class RideDriverStatusSerializer(s.Serializer[Any]):
    """Where the driver stands, for the app: null status = not begun."""

    status = s.ChoiceField(choices=DriverStatus.choices, allow_null=True)
    reason = s.CharField(allow_blank=True)
    name_bn = s.CharField(allow_blank=True)
    name_en = s.CharField(allow_blank=True)
    licence_no = s.CharField(allow_blank=True)
    licence_valid_until = s.DateField(allow_null=True)
    missing = RideReasonSerializer(many=True)
    vehicles = RideLinkSerializer(many=True)


# ---------------------------------------------------------------- officers
class RideDriverRowSerializer(s.ModelSerializer[RideDriver]):
    status = s.ChoiceField(choices=DriverStatus.choices, read_only=True)
    name_bn = s.CharField(source="licence.holder_person.name_bn", read_only=True)
    name_en = s.CharField(source="licence.holder_person.name_en", read_only=True)
    licence_no = s.CharField(source="licence.licence_no", read_only=True)
    licence_id = s.UUIDField(read_only=True)
    person_id = s.UUIDField(source="licence.holder_person_id", read_only=True)
    licence_status = s.CharField(source="licence.status", read_only=True)
    licence_valid_until = s.DateField(source="licence.valid_until", read_only=True)
    mobile = s.CharField(source="account.mobile", read_only=True, allow_null=True)

    class Meta:
        model = RideDriver
        fields = (
            "id",
            "status",
            "reason",
            "name_bn",
            "name_en",
            "licence_no",
            "licence_id",
            "person_id",
            "licence_status",
            "licence_valid_until",
            "mobile",
            "decided_at",
            "created_at",
        )
        read_only_fields = fields


class RideAdminLinkSerializer(RideLinkSerializer):
    vehicle_id = s.UUIDField(read_only=True)
    owner_name_bn = s.CharField(source="owner_person.name_bn", read_only=True)
    owner_name_en = s.CharField(source="owner_person.name_en", read_only=True)

    class Meta(RideLinkSerializer.Meta):
        fields = (
            *RideLinkSerializer.Meta.fields,
            "vehicle_id",
            "owner_name_bn",
            "owner_name_en",
            "created_at",
            "revoked_at",
            "revoke_reason",
        )  # type: ignore[assignment]
        read_only_fields = fields  # type: ignore[assignment]


class RideDriverDetailSerializer(RideDriverRowSerializer):
    links = RideAdminLinkSerializer(many=True, read_only=True)
    decided_by_name = s.SerializerMethodField()

    class Meta(RideDriverRowSerializer.Meta):
        fields = (*RideDriverRowSerializer.Meta.fields, "links", "decided_by_name")  # type: ignore[assignment]
        read_only_fields = fields  # type: ignore[assignment]

    def get_decided_by_name(self, driver: RideDriver) -> str:
        return str(getattr(driver.decided_by, "full_name", "") or "")


class RideReasonInputSerializer(s.Serializer[Any]):
    reason = s.CharField(max_length=300)


class RideUnlinkInputSerializer(RideReasonInputSerializer):
    link_id = s.UUIDField()


class RideRiderSearchSerializer(s.Serializer[Any]):
    """The mobile goes in the body, never in the address (spec §10)."""

    mobile = s.CharField(max_length=20, required=False, allow_blank=True)
    status = s.ChoiceField(choices=AccountStatus.choices, required=False)


class RideRiderSerializer(s.ModelSerializer[RideAccount]):
    status = s.ChoiceField(choices=AccountStatus.choices, read_only=True)
    is_driver = s.BooleanField(read_only=True)

    class Meta:
        model = RideAccount
        fields = (
            "id",
            "mobile",
            "name",
            "status",
            "status_reason",
            "language",
            "is_driver",
            "last_seen_at",
            "created_at",
        )
        read_only_fields = fields


class RideOwnerLinkSerializer(s.ModelSerializer[DriverVehicleLink]):
    """What the owner sees of a driver they let drive."""

    driver_name_bn = s.CharField(source="driver.licence.holder_person.name_bn", read_only=True)
    driver_name_en = s.CharField(source="driver.licence.holder_person.name_en", read_only=True)
    licence_no = s.CharField(source="driver.licence.licence_no", read_only=True)
    method = s.ChoiceField(choices=ConsentMethod.choices, read_only=True)

    class Meta:
        model = DriverVehicleLink
        fields = (
            "id",
            "driver_name_bn",
            "driver_name_en",
            "licence_no",
            "method",
            "valid_until",
            "created_at",
        )
        read_only_fields = fields
