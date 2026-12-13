"""Registration API shapes (mounted under /api/v1/fleet/registrations/)."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.compliance import eligibility
from apps.core.permissions import user_has_permission
from apps.fleet import documents, qr, registration_services
from apps.fleet.models import Registration


class PreviousNumberSerializer(s.Serializer[Any]):
    plate_no_bn = s.CharField()
    plate_no_en = s.CharField()
    until = s.DateTimeField()


class RegistrationSerializer(s.ModelSerializer[Registration]):
    vehicle_id = s.UUIDField(read_only=True)
    chassis_no = s.CharField(source="vehicle.chassis_no", read_only=True)
    zone = s.SerializerMethodField()
    owner_name = s.SerializerMethodField()
    eligible = s.SerializerMethodField()
    status_word = s.SerializerMethodField()
    reasons = s.SerializerMethodField()
    documents = s.SerializerMethodField()
    qr_svg = s.SerializerMethodField()
    qr_url = s.SerializerMethodField()
    previous_numbers = s.SerializerMethodField()

    class Meta:
        model = Registration
        fields = [
            "previous_numbers",
            "id",
            "registration_no",
            "vehicle_id",
            "chassis_no",
            "application_id",
            "plate_no_bn",
            "plate_no_en",
            "area_code_bn",
            "area_code_en",
            "plate_serial",
            "first_registered_on",
            "valid_from",
            "valid_until",
            "economic_life_end",
            "status",
            "status_reason",
            "zone",
            "owner_name",
            "eligible",
            "status_word",
            "reasons",
            "documents",
            "qr_svg",
            "qr_url",
            "created_at",
        ]

    def _user(self) -> Any:
        request = self.context.get("request")
        return getattr(request, "user", None)

    @extend_schema_field(PreviousNumberSerializer(many=True))
    def get_previous_numbers(self, obj: Registration) -> list[dict[str, Any]]:
        rows = registration_services.previous_numbers(obj)
        return list(PreviousNumberSerializer(rows, many=True).data)

    def get_zone(self, obj: Registration) -> dict[str, str]:
        z = obj.op_zone
        return {
            "code": z.code,
            "name_bn": z.name_bn,
            "name_en": z.name_en,
            "colour_hex": z.colour_hex,
        }

    def get_owner_name(self, obj: Registration) -> dict[str, str]:
        return {"bn": obj.owner_person.name_bn, "en": obj.owner_person.name_en}

    def _result(self, obj: Registration) -> eligibility.Eligibility:
        cache: dict[Any, eligibility.Eligibility] = self.__dict__.setdefault("_elig_cache", {})
        if obj.pk not in cache:  # one calculation per registration (three fields read it)
            cache[obj.pk] = eligibility.eligibility(obj)
        return cache[obj.pk]

    def get_eligible(self, obj: Registration) -> bool:
        return self._result(obj).eligible

    def get_status_word(self, obj: Registration) -> str:
        return eligibility.public_status(obj)

    def get_reasons(self, obj: Registration) -> list[str]:
        return self._result(obj).reasons

    def get_documents(self, obj: Registration) -> dict[str, bool]:
        book = obj.blue_books.filter(superseded_by__isnull=True).first()
        return {
            "plate": obj.document_prints.filter(doc_type="PLATE").exists(),
            "card": obj.document_prints.filter(doc_type="CARD").exists(),
            "blue_book": bool(book and book.file_id),
        }

    def get_qr_svg(self, obj: Registration) -> str:
        """The QR image, only for staff who may print the plate (it is what the plate carries)."""
        user = self._user()
        if user is None or not user_has_permission(user, "registration.print_plate"):
            return ""
        return documents.qr_data_uri(obj)

    def get_qr_url(self, obj: Registration) -> str:
        """What the QR encodes (the login-only link), for staff who may print the plate."""
        user = self._user()
        if user is None or not user_has_permission(user, "registration.print_plate"):
            return ""
        token = documents.live_token(obj)
        return qr.qr_url(token.token) if token else ""


class RegistrationHistorySerializer(s.Serializer[Any]):
    from_status = s.CharField()
    to_status = s.CharField()
    reason = s.CharField()
    at = s.DateTimeField()
    actor_name = s.SerializerMethodField()

    def get_actor_name(self, obj: Any) -> str:
        user = obj.actor
        if user is None:
            return ""  # the system (end of life)
        return user.full_name_en or user.full_name_bn  # never the email address


class ReasonSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=300)


class SuspendSerializer(ReasonSerializer):
    """A suspension, optionally because of an enforcement case (X1.3)."""

    case_id = s.UUIDField(required=False, allow_null=True)


class HandoverStartSerializer(s.Serializer[None]):
    channel = s.ChoiceField(choices=["EMAIL", "SMS"])


class HandoverVerifySerializer(s.Serializer[None]):
    code = s.CharField(max_length=12)
    items = s.ListField(
        child=s.ChoiceField(choices=["PLATE", "CARD", "BLUE_BOOK"]), required=False, default=list
    )
    other_items = s.CharField(max_length=300, required=False, allow_blank=True, default="")


class RequestSerializer(s.Serializer[None]):
    """A TRANSFER / DUPLICATE_PLATE / DUPLICATE_BLUE_BOOK / CANCEL request from a registration."""

    type = s.ChoiceField(choices=["TRANSFER", "DUPLICATE_PLATE", "DUPLICATE_BLUE_BOOK", "CANCEL"])
    reason = s.CharField(required=False, allow_blank=True, max_length=500)
    gd_number = s.CharField(required=False, allow_blank=True, max_length=60)
    fee_receipt_no = s.CharField(required=False, allow_blank=True, max_length=60)
    new_owner_id = s.UUIDField(required=False)
    new_owner_nid = s.CharField(required=False, allow_blank=True, max_length=20)
    consent_file_id = s.UUIDField(required=False)
    nid_copy_file_id = s.UUIDField(required=False)


class ServiceRequestSerializer(s.Serializer[None]):
    """A W8.1 service request from a registration. ``payload`` holds the type-specific fields
    (name/address, battery, driver and shift); ``files`` maps a document key of the type (for
    example ``nid_copy``) to the id of the caller's own application-document upload."""

    # a transfer is started on /requests/ (P3.5), not here
    type = s.ChoiceField(choices=["OWNER_CHANGE", "VEHICLE_CHANGE", "DRIVER_CHANGE"])
    payload = s.DictField(required=False)
    files = s.DictField(child=s.UUIDField(), required=False, default=dict)


class CardReprintSerializer(s.Serializer[None]):
    """A super admin's re-print of a defective card (X17): the reason is required."""

    reason = s.CharField(max_length=500)


class CardOwnerPhotoSerializer(s.Serializer[None]):
    """The officer's "Upload owner photo" (X17): a file uploaded with purpose ``PERSON_DOC``."""

    file_id = s.UUIDField()
