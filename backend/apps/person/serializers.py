"""Person serializers. The NID is only ever shown masked (``nid_masked``); the full number comes
from the audited reveal endpoint. Mobile numbers are masked unless the viewer holds
``person.view_mobile``."""

from typing import Any

from django.db.models import Q
from rest_framework import serializers

from apps.core import pii
from apps.core.language import validate_bangla
from apps.core.serializers import MaskedField
from apps.workflow.models import Application
from integrations.nid import verify_mode

from .enums import (
    BloodGroup,
    CardStatus,
    DocumentStatus,
    DocumentType,
    Education,
    Gender,
    MaritalStatus,
    TrainingStatus,
)
from .models import (
    DriverCard,
    DriverLicence,
    DriverProfile,
    NidCheck,
    OwnerProfile,
    Person,
    PersonDocument,
    TrainingRecord,
)


class OwnerProfileSerializer(serializers.ModelSerializer[OwnerProfile]):
    class Meta:
        model = OwnerProfile
        fields = ["owner_no", "declared_regs_other_cc", "over_limit_flag"]
        read_only_fields = fields


class DriverProfileSerializer(serializers.ModelSerializer[DriverProfile]):
    class Meta:
        model = DriverProfile
        fields = [
            "driver_no",
            "blood_group",
            "brta_licence_no",
            "brta_licence_expiry",
            "training_status",
            "card_no",
            "card_status",
        ]
        read_only_fields = fields


class _PersonBase(serializers.ModelSerializer[Person]):
    nid_masked = serializers.SerializerMethodField()
    has_nid = serializers.SerializerMethodField()
    mobile = MaskedField(perm="person.view_mobile", mask_fn=pii.mask_mobile)
    owner_no = serializers.SerializerMethodField()
    driver_no = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()
    is_driver = serializers.SerializerMethodField()
    present_ward_number = serializers.SerializerMethodField()

    def get_nid_masked(self, obj: Person) -> str:
        return pii.mask_optional_nid(obj.nid_last4)

    def get_has_nid(self, obj: Person) -> bool:
        return obj.has_nid

    def _profile(self, obj: Person, name: str) -> Any:
        return getattr(obj, name, None)

    def get_owner_no(self, obj: Person) -> str | None:
        p = self._profile(obj, "owner_profile")
        return p.owner_no if p else None

    def get_driver_no(self, obj: Person) -> str | None:
        p = self._profile(obj, "driver_profile")
        return p.driver_no if p else None

    def get_is_owner(self, obj: Person) -> bool:
        return self._profile(obj, "owner_profile") is not None

    def get_is_driver(self, obj: Person) -> bool:
        return self._profile(obj, "driver_profile") is not None

    def get_present_ward_number(self, obj: Person) -> int | None:
        return obj.present_ward.number if obj.present_ward else None


class PersonListSerializer(_PersonBase):
    class Meta:
        model = Person
        fields = [
            "id",
            "name_bn",
            "name_en",
            "nid_masked",
            "has_nid",
            "mobile",
            "owner_no",
            "driver_no",
            "is_owner",
            "is_driver",
            "present_ward",
            "present_ward_number",
            "nid_verify_status",
        ]
        read_only_fields = fields


class DriverListSerializer(PersonListSerializer):
    blood_group = serializers.CharField(source="driver_profile.blood_group", default="")
    training_status = serializers.CharField(source="driver_profile.training_status", default="")
    brta_licence_expiry = serializers.DateField(
        source="driver_profile.brta_licence_expiry", default=None
    )
    card_status = serializers.CharField(source="driver_profile.card_status", default="")

    class Meta(PersonListSerializer.Meta):
        fields = [
            *PersonListSerializer.Meta.fields,
            "blood_group",
            "training_status",
            "brta_licence_expiry",
            "card_status",
        ]
        read_only_fields = fields


class PersonDetailSerializer(_PersonBase):
    owner_profile = OwnerProfileSerializer(read_only=True)
    driver_profile = DriverProfileSerializer(read_only=True)
    nid_verify_mode = serializers.SerializerMethodField()
    violation_count = serializers.SerializerMethodField()
    accident_count = serializers.SerializerMethodField()

    def get_nid_verify_mode(self, obj: Person) -> str:
        return verify_mode()

    def get_violation_count(self, obj: Person) -> int:
        from apps.enforcement.models import EnfCase

        return EnfCase.objects.filter(
            Q(owner_person=obj)
            | Q(driver_profile=obj.driver_profile)
            | Q(registration__owner_person=obj)
        ).count()

    def get_accident_count(self, obj: Person) -> int:
        from apps.enforcement.models import EnfAccident

        return (
            EnfAccident.objects.filter(
                Q(owner_person=obj)
                | Q(driver_profile=obj.driver_profile)
                | Q(vehicle__registrations__owner_person=obj)
            )
            .distinct()
            .count()
        )

    class Meta:
        model = Person
        fields = [
            *PersonListSerializer.Meta.fields,
            "father_name",
            "mother_name",
            "spouse_name",
            "date_of_birth",
            "gender",
            "email",
            "occupation",
            "education",
            "education_other",
            "marital_status",
            "dependants_count",
            "present_address",
            "permanent_address",
            "present_area",
            "present_area_other_text",
            "present_ward_overridden",
            "present_op_zone",
            "present_address_line",
            "permanent_area",
            "permanent_area_other_text",
            "permanent_ward",
            "permanent_ward_overridden",
            "permanent_op_zone",
            "permanent_address_line",
            "permanent_is_outside_dscc",
            "permanent_outside_text",
            "photo_file",
            "nid_verified_at",
            "owner_profile",
            "driver_profile",
            "nid_verify_mode",
            "violation_count",
            "accident_count",
        ]
        read_only_fields = fields


class PersonWriteSerializer(serializers.Serializer[None]):
    """Fields shared by create and update (all optional on update)."""

    name_bn = serializers.CharField(max_length=150)
    name_en = serializers.CharField(max_length=150, required=False, allow_blank=True)
    father_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    mother_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    spouse_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    date_of_birth = serializers.DateField()
    gender = serializers.ChoiceField(choices=Gender.choices)
    mobile = serializers.CharField(max_length=20, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    occupation = serializers.CharField(max_length=100, required=False, allow_blank=True)
    education = serializers.ChoiceField(choices=Education.choices, required=False)
    education_other = serializers.CharField(max_length=100, required=False, allow_blank=True)
    marital_status = serializers.ChoiceField(
        choices=MaritalStatus.choices, required=False, allow_blank=True
    )
    dependants_count = serializers.IntegerField(
        min_value=0, max_value=60, required=False, allow_null=True
    )
    present_address = serializers.CharField(required=False, allow_blank=True)
    permanent_address = serializers.CharField(required=False, allow_blank=True)
    present_ward = serializers.UUIDField(required=False, allow_null=True)
    # R1.3 structured addresses (the screens use these; the free-text ones stay for imports)
    present_area = serializers.UUIDField(required=False, allow_null=True)
    present_area_other_text = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    present_address_line = serializers.CharField(max_length=200, required=False, allow_blank=True)
    permanent_area = serializers.UUIDField(required=False, allow_null=True)
    permanent_area_other_text = serializers.CharField(
        max_length=150, required=False, allow_blank=True
    )
    permanent_ward = serializers.UUIDField(required=False, allow_null=True)
    permanent_address_line = serializers.CharField(max_length=200, required=False, allow_blank=True)
    permanent_is_outside_dscc = serializers.BooleanField(required=False)
    permanent_outside_text = serializers.CharField(max_length=250, required=False, allow_blank=True)

    # W5.3: the Bangla fields of Form-1 refuse Latin letters while INPUT_LANGUAGE is BN_ONLY
    def validate_name_bn(self, value: str) -> str:
        return validate_bangla(value)

    def validate_father_name(self, value: str) -> str:
        return validate_bangla(value)

    def validate_mother_name(self, value: str) -> str:
        return validate_bangla(value)

    def validate_spouse_name(self, value: str) -> str:
        return validate_bangla(value)

    def validate_present_address(self, value: str) -> str:
        return validate_bangla(value)

    def validate_permanent_address(self, value: str) -> str:
        return validate_bangla(value)

    def validate_education_other(self, value: str) -> str:
        return validate_bangla(value)  # printed on Form-1 item 9

    def validate_present_address_line(self, value: str) -> str:
        return validate_bangla(value)

    def validate_permanent_address_line(self, value: str) -> str:
        return validate_bangla(value)

    def validate_present_area_other_text(self, value: str) -> str:
        return validate_bangla(value)

    def validate_permanent_area_other_text(self, value: str) -> str:
        return validate_bangla(value)

    def validate_permanent_outside_text(self, value: str) -> str:
        return validate_bangla(value)

    def validate_permanent_ward(self, value: Any) -> Any:
        return self.validate_present_ward(value)

    def validate_present_ward(self, value: Any) -> Any:
        from apps.geo.models import Ward

        if value is None:
            return None
        ward = Ward.objects.filter(pk=value, is_active=True).first()
        if ward is None:
            raise serializers.ValidationError("Unknown ward.")
        return ward


class PersonCreateSerializer(PersonWriteSerializer):
    # optional: a person can be registered without a NID and get it later
    nid = serializers.CharField(max_length=40, write_only=True, required=False, allow_blank=True)
    as_owner = serializers.BooleanField(required=False, default=False)
    as_driver = serializers.BooleanField(required=False, default=False)


class PersonUpdateSerializer(PersonWriteSerializer):
    nid = serializers.CharField(max_length=40, write_only=True, required=False)
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in ("name_bn", "date_of_birth", "gender"):
            self.fields[field].required = False


class NidLookupSerializer(serializers.Serializer[None]):
    nid = serializers.CharField(max_length=40, write_only=True)


class SimilarSerializer(serializers.Serializer[None]):
    name_bn = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    date_of_birth = serializers.DateField(required=False, allow_null=True, default=None)
    mobile = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")


class RevealSerializer(serializers.Serializer[None]):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class ProfilesSerializer(serializers.Serializer[None]):
    owner = serializers.BooleanField(required=False, default=False)
    driver = serializers.BooleanField(required=False, default=False)


class DriverProfileWriteSerializer(serializers.Serializer[None]):
    blood_group = serializers.ChoiceField(
        choices=BloodGroup.choices, required=False, allow_blank=True
    )
    brta_licence_no = serializers.CharField(max_length=40, required=False, allow_blank=True)
    brta_licence_expiry = serializers.DateField(required=False, allow_null=True)
    training_status = serializers.ChoiceField(
        choices=[("NONE", "None"), ("ENROLLED", "Enrolled"), ("COMPLETED", "Completed")],
        required=False,
    )


class DocumentSerializer(serializers.ModelSerializer[PersonDocument]):
    original_name = serializers.CharField(source="file.original_name", read_only=True)

    class Meta:
        model = PersonDocument
        fields = [
            "id",
            "doc_type",
            "file",
            "original_name",
            "status",
            "verified_at",
            "remarks",
            "created_at",
        ]
        read_only_fields = fields


class DocumentCreateSerializer(serializers.Serializer[None]):
    doc_type = serializers.ChoiceField(choices=DocumentType.choices)
    file_id = serializers.UUIDField()


class DocumentVerifySerializer(serializers.Serializer[None]):
    status = serializers.ChoiceField(choices=[DocumentStatus.VERIFIED, DocumentStatus.REJECTED])
    remarks = serializers.CharField(max_length=300, required=False, allow_blank=True)


class TrainingSerializer(serializers.ModelSerializer[TrainingRecord]):
    class Meta:
        model = TrainingRecord
        fields = ["id", "provider", "course", "completed_on", "certificate_no", "file"]
        read_only_fields = fields


class TrainingCreateSerializer(serializers.Serializer[None]):
    provider = serializers.CharField(max_length=150)
    course = serializers.CharField(max_length=150)
    completed_on = serializers.DateField()
    certificate_no = serializers.CharField(max_length=60, required=False, allow_blank=True)
    file_id = serializers.UUIDField(required=False, allow_null=True)


class DriverCardSerializer(serializers.ModelSerializer[DriverCard]):
    class Meta:
        model = DriverCard
        fields = ["id", "card_no", "version", "issued_on", "status", "status_reason"]
        read_only_fields = fields


class IssueCardSerializer(serializers.Serializer[None]):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
    previous_status = serializers.ChoiceField(
        choices=[CardStatus.LOST, CardStatus.REVOKED], required=False, default=CardStatus.LOST
    )


class NidCheckSerializer(serializers.ModelSerializer[NidCheck]):
    """A recorded "Verify NID" check: the result and which fields differed, never the values."""

    checked_by_name = serializers.SerializerMethodField()

    class Meta:
        model = NidCheck
        fields = [
            "id",
            "application_id",
            "result",
            "matched",
            "mismatched",
            "provider",
            "checked_by_name",
            "checked_at",
        ]
        read_only_fields = fields

    def get_checked_by_name(self, obj: NidCheck) -> str:
        user = obj.checked_by
        return (user.full_name_en or user.full_name_bn or user.email) if user else ""


class RelinkAccountSerializer(serializers.Serializer[None]):
    user_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=300)


class ApplyLicenceSerializer(serializers.Serializer[None]):
    """Apply for a driver licence: the required items (photo, NID, training, medical, BRTA)."""

    photo_file_id = serializers.UUIDField(required=False, allow_null=True)
    nid_verified = serializers.BooleanField(required=False, default=False)
    training_certificate_file_id = serializers.UUIDField(required=False, allow_null=True)
    medical_certificate_file_id = serializers.UUIDField(required=False, allow_null=True)
    brta_licence_no = serializers.CharField(
        max_length=40, required=False, allow_blank=True, default=""
    )
    brta_licence_expiry = serializers.DateField(required=False, allow_null=True)
    training_status = serializers.ChoiceField(
        choices=TrainingStatus.choices,
        required=False,
        default=TrainingStatus.NONE,
    )


class ApplicationSerializer(serializers.Serializer[Application]):
    id = serializers.UUIDField()
    application_no = serializers.CharField()
    type = serializers.CharField()
    kind = serializers.CharField()
    state = serializers.CharField()
    sla_due_on = serializers.DateField(allow_null=True)


class DriverLicenceSerializer(serializers.ModelSerializer[DriverLicence]):
    class Meta:
        model = DriverLicence
        fields = [
            "id",
            "licence_no",
            "issue_date",
            "expiry_date",
            "status",
            "status_reason",
        ]
        read_only_fields = fields
