"""Staff profile, posting and signatory serializers (R2.1)."""

from typing import Any

from rest_framework import serializers as s

from apps.core import pii

from .models import Posting, StaffProfile, User
from .serializers import OfficeBriefSerializer, StaffMobileField


class PostingSerializer(s.ModelSerializer[Posting]):
    office = OfficeBriefSerializer(read_only=True)

    class Meta:
        model = Posting
        fields = [
            "id",
            "office",
            "designation_bn",
            "designation_en",
            "from_date",
            "to_date",
            "order_no",
        ]
        read_only_fields = fields


class PostingInputSerializer(s.Serializer[Posting]):
    office_id = s.UUIDField()
    from_date = s.DateField()
    to_date = s.DateField(required=False, allow_null=True, default=None)
    designation_bn = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    designation_en = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    order_no = s.CharField(max_length=60, required=False, allow_blank=True, default="")


class StaffProfileSerializer(s.Serializer[User]):
    """The user plus their profile (built from the ``User`` row)."""

    id = s.UUIDField()
    email = s.EmailField()
    phone = s.CharField()
    full_name_bn = s.CharField()
    full_name_en = s.CharField()
    designation_bn = s.CharField()
    designation_en = s.CharField()
    posting_office = OfficeBriefSerializer(allow_null=True)
    employee_id = s.SerializerMethodField()
    joining_date = s.SerializerMethodField()
    blood_group = s.SerializerMethodField()
    emergency_contact_name = s.SerializerMethodField()
    emergency_contact_phone = s.SerializerMethodField()
    photo_file = s.SerializerMethodField()
    signature_file = s.SerializerMethodField()
    nid = s.SerializerMethodField()
    present_area = s.SerializerMethodField()
    present_area_name_bn = s.SerializerMethodField()
    present_area_name_en = s.SerializerMethodField()
    present_area_other_text = s.SerializerMethodField()
    present_ward = s.SerializerMethodField()
    present_ward_overridden = s.SerializerMethodField()
    present_address_line = s.SerializerMethodField()
    present_address = s.SerializerMethodField()
    postings = s.SerializerMethodField()

    def _p(self, obj: User) -> StaffProfile | None:
        return getattr(obj, "staff_profile", None)

    def _get(self, obj: User, name: str, empty: Any = "") -> Any:
        p = self._p(obj)
        return empty if p is None else getattr(p, name)

    def get_employee_id(self, obj: User) -> str:
        return str(self._get(obj, "employee_id"))

    def get_joining_date(self, obj: User) -> Any:
        v = self._get(obj, "joining_date", None)
        return v.isoformat() if v else None

    def get_blood_group(self, obj: User) -> str:
        return str(self._get(obj, "blood_group"))

    def get_emergency_contact_name(self, obj: User) -> str:
        return str(self._get(obj, "emergency_contact_name"))

    def get_emergency_contact_phone(self, obj: User) -> str:
        return str(self._get(obj, "emergency_contact_phone"))

    def get_photo_file(self, obj: User) -> str | None:
        v = self._get(obj, "photo_file_id", None)
        return str(v) if v else None

    def get_signature_file(self, obj: User) -> str | None:
        v = self._get(obj, "signature_file_id", None)
        return str(v) if v else None

    def get_nid(self, obj: User) -> str:
        p = self._p(obj)
        return pii.plain_nid(p) if p is not None else ""

    def get_present_area(self, obj: User) -> str | None:
        v = self._get(obj, "present_area_id", None)
        return str(v) if v else None

    def get_present_area_name_bn(self, obj: User) -> str:
        p = self._p(obj)
        return p.present_area.name_bn if p and p.present_area else ""

    def get_present_area_name_en(self, obj: User) -> str:
        p = self._p(obj)
        return p.present_area.name_en if p and p.present_area else ""

    def get_present_area_other_text(self, obj: User) -> str:
        return str(self._get(obj, "present_area_other_text"))

    def get_present_ward(self, obj: User) -> str | None:
        v = self._get(obj, "present_ward_id", None)
        return str(v) if v else None

    def get_present_ward_overridden(self, obj: User) -> bool:
        return bool(self._get(obj, "present_ward_overridden", False))

    def get_present_address_line(self, obj: User) -> str:
        return str(self._get(obj, "present_address_line"))

    def get_present_address(self, obj: User) -> str:
        return str(self._get(obj, "present_address"))

    def get_postings(self, obj: User) -> list[dict[str, Any]]:
        rows = obj.postings.select_related("office")
        return list(PostingSerializer(rows, many=True).data)


class ProfileUpdateSerializer(s.Serializer[None]):
    """Every field optional. Which ones a caller may send is decided by the service."""

    phone = StaffMobileField(max_length=20, required=False, allow_blank=True)
    email = s.EmailField(max_length=254, required=False)
    emergency_contact_name = s.CharField(max_length=150, required=False, allow_blank=True)
    emergency_contact_phone = s.CharField(max_length=20, required=False, allow_blank=True)
    present_area = s.UUIDField(required=False, allow_null=True)
    present_area_other_text = s.CharField(max_length=150, required=False, allow_blank=True)
    present_ward = s.UUIDField(required=False, allow_null=True)
    present_address_line = s.CharField(max_length=200, required=False, allow_blank=True)
    employee_id = s.CharField(max_length=30, required=False, allow_blank=True)
    joining_date = s.DateField(required=False, allow_null=True)
    blood_group = s.CharField(max_length=3, required=False, allow_blank=True)
    designation_bn = s.CharField(max_length=150, required=False, allow_blank=True)
    designation_en = s.CharField(max_length=150, required=False, allow_blank=True)
    posting_office_id = s.UUIDField(required=False, allow_null=True)
    nid = s.CharField(max_length=40, required=False, allow_blank=True, allow_null=True)


class FileRefSerializer(s.Serializer[None]):
    file_id = s.UUIDField()


class SignatorySerializer(s.Serializer[None]):
    plate = s.UUIDField(required=False, allow_null=True)
    card = s.UUIDField(required=False, allow_null=True)
    mushak = s.UUIDField(required=False, allow_null=True)
    licence = s.UUIDField(required=False, allow_null=True)
    title_bn = s.CharField(max_length=150, required=False)
    title_en = s.CharField(max_length=150, required=False)
    office_bn = s.CharField(max_length=150, required=False)
    office_en = s.CharField(max_length=150, required=False)
