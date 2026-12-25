"""Citizen API shapes. A citizen sees their own data unmasked, but never officer-only parts
(flags, who assisted) or internal comments."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.core import pii, settings_store
from apps.core.language import validate_bangla
from apps.core.messages import message_pair
from apps.finance.enums import InvoiceStatus
from apps.person.serializers import PersonWriteSerializer
from apps.workflow import billing, forms, tracker
from apps.workflow.enums import ISSUING_TYPES, ApplicationState, ApplicationType, Flag
from apps.workflow.models import Application
from apps.workflow.serializers import DraftSerializer, NextStepSerializer, clean_form_data

from . import services
from .next_actions import next_action


class ProfileSerializer(s.Serializer[Any]):
    """The citizen's own person record, read-only; ``identity_locked`` tells the form which fields
    can still change."""

    person_id = s.UUIDField(source="pk")
    name_bn = s.CharField()
    name_en = s.CharField(allow_blank=True)
    father_name = s.CharField(allow_blank=True)
    mother_name = s.CharField(allow_blank=True)
    date_of_birth = s.DateField()
    gender = s.CharField()
    mobile = s.CharField(allow_blank=True)
    email = s.CharField(allow_blank=True)
    occupation = s.CharField(allow_blank=True)
    education = s.CharField(allow_blank=True)
    education_other = s.CharField(allow_blank=True)
    marital_status = s.CharField(allow_blank=True)
    present_address = s.CharField(allow_blank=True)
    permanent_address = s.CharField(allow_blank=True)
    present_area = s.UUIDField(allow_null=True, source="present_area_id")
    present_area_other_text = s.CharField(allow_blank=True)
    present_ward = s.UUIDField(allow_null=True, source="present_ward_id")
    present_ward_overridden = s.BooleanField()
    present_address_line = s.CharField(allow_blank=True)
    permanent_area = s.UUIDField(allow_null=True, source="permanent_area_id")
    permanent_area_other_text = s.CharField(allow_blank=True)
    permanent_ward = s.UUIDField(allow_null=True, source="permanent_ward_id")
    permanent_address_line = s.CharField(allow_blank=True)
    permanent_is_outside_dscc = s.BooleanField()
    permanent_outside_text = s.CharField(allow_blank=True)
    nid = s.SerializerMethodField()
    nid_verify_status = s.CharField()

    def get_nid(self, obj: Any) -> str:
        return pii.plain_nid(obj)  # their own NID, in full


class LinkProfileSerializer(PersonWriteSerializer):
    nid = s.CharField(max_length=40, write_only=True)


class ContactSerializer(PersonWriteSerializer):
    """PATCH: every field optional; identity fields are refused once locked."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["partial"] = True
        super().__init__(*args, **kwargs)


class BasicDetailsSerializer(s.Serializer[None]):
    """The basic details saved with the draft (W5.2); the profile fills what is left empty."""

    name_bn = s.CharField(required=False, allow_blank=True, max_length=200)

    def validate_name_bn(self, value: str) -> str:  # the Bangla rule (W5.3)
        return validate_bangla(value)

    name_en = s.CharField(required=False, allow_blank=True, max_length=200)
    mobile = s.CharField(required=False, allow_blank=True, max_length=20)
    email = s.CharField(required=False, allow_blank=True, max_length=254)


class DraftCreateSerializer(s.Serializer[None]):
    type = s.ChoiceField(choices=[ApplicationType.NEW, ApplicationType.REGULARISE])
    basic = BasicDetailsSerializer(required=False)


class WithdrawSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=300)


# warnings that say another vehicle holds the same number: officers see them, citizens never (H3)
_ABOUT_OTHERS = {Flag.DUPLICATE_CHASSIS, Flag.DUPLICATE_MOTOR}


# X2.6: warnings whose counts or reason (other cities, the hub) a citizen never sees; they become
# one neutral line (rule 19; officers keep the flags)
_LIMIT_FLAGS = {Flag.OVER_NID_LIMIT, Flag.HUB_UNAVAILABLE}
NEUTRAL_REVIEW_FLAG = "NEEDS_REVIEW"
# the per-NID counts an officer's owner step keeps in the form
_OWNER_LIMIT_KEYS = ("nid_count", "nid_breakdown", "nid_cities")


# X2.6 review: the officer's refusals on a counter application carry counts and cities
_LIMIT_ERRORS = {"NID_LIMIT_EXCEEDED", "NID_KIND_LIMIT_EXCEEDED", "NID_HUB_UNAVAILABLE"}


def citizen_errors(errors: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from apps.workflow import steps

    return [
        steps.neutral_issue(e.get("field", "")) if e.get("code") in _LIMIT_ERRORS else e
        for e in errors
    ]


def citizen_warnings(warnings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = [w for w in warnings if w.get("flag") not in _ABOUT_OTHERS | _LIMIT_FLAGS]
    if any(w.get("flag") in _LIMIT_FLAGS for w in warnings):
        bn, en = message_pair("WARN_ONLINE_NEEDS_REVIEW")
        out.append({"flag": NEUTRAL_REVIEW_FLAG, "message_bn": bn, "message_en": en})
    return out


def _without_past_date(app: Application, out: dict[str, Any]) -> dict[str, Any]:
    """ "Decision expected by" goes once the decision is taken (X11, I-37). For a registration it
    is the date of the legal clock, which starts with the registration fee (Rule 4(3), I-50)."""
    if app.type in ISSUING_TYPES:
        out["sla_due_on"] = app.legal_due_on.isoformat() if app.legal_due_on else None
    if out.get("sla_due_on") and tracker.is_decided(app):
        out["sla_due_on"] = None
    return out


class CitizenApplicationSerializer(DraftSerializer):
    """List, detail and draft in one shape: the stepper data (``steps``, ``valid``) is there for
    drafts, ``form_fee`` for the payment step."""

    form_fee = s.SerializerMethodField()
    can_withdraw = s.SerializerMethodField()
    open_clarifications = s.SerializerMethodField()
    return_reason = s.SerializerMethodField()
    can_resubmit = s.SerializerMethodField()
    form4_available = s.SerializerMethodField()

    class Meta(DraftSerializer.Meta):
        fields = [
            f
            for f in DraftSerializer.Meta.fields
            if f not in ("flags", "assisted_by_name", "applicant_person_id", "channel")
        ] + [
            "form_fee",
            "can_withdraw",
            "open_clarifications",
            "return_reason",
            "can_resubmit",
            "form4_available",
        ]
        read_only_fields = fields

    def to_representation(self, instance: Application) -> dict[str, Any]:
        return _without_past_date(instance, super().to_representation(instance))

    def get_basic(self, obj: Application) -> dict[str, str]:
        return forms.basic_of(obj)  # their own details

    def get_form_data(self, obj: Application) -> dict[str, Any]:
        data = clean_form_data(obj.form_data)  # their own data
        if isinstance(data.get("vehicle"), dict):
            data["vehicle"].pop("duplicate_vehicle_ids", None)  # other people's vehicles (H3)
        if isinstance(data.get("owner"), dict):  # X2.6: no per-NID counts or cities (rule 19)
            for key in _OWNER_LIMIT_KEYS:
                data["owner"].pop(key, None)
        if isinstance(data.get("request"), dict):  # a transfer's count of the buyer
            data["request"].pop("nid_count", None)
        return data

    def get_steps(self, obj: Application) -> dict[str, Any]:
        steps_ = super().get_steps(obj)
        for step in steps_.values():
            step["warnings"] = citizen_warnings(step["warnings"])
            step["errors"] = citizen_errors(step["errors"])
        return steps_

    def get_form_fee(self, obj: Application) -> dict[str, Any] | None:
        invoice = billing.form_invoice(obj)
        if invoice is not None:
            return {
                "status": "PAID" if invoice.status == InvoiceStatus.PAID else "DUE",
                "amount": f"{invoice.total:.2f}",
                "ref": invoice.paid_ref or None,
                "invoice_id": str(invoice.pk),
                "invoice_no": invoice.invoice_no,
                "breakdown": services.form_fee_breakdown(obj),
            }
        return None

    def get_open_clarifications(self, obj: Application) -> list[dict[str, Any]]:
        return [
            {"id": str(c.pk), "question": c.question, "asked_at": c.created_at}
            for c in obj.clarifications.filter(answered_at__isnull=True)
        ]

    def get_return_reason(self, obj: Application) -> str:
        from . import selectors

        return selectors.return_reason(obj) if obj.state == ApplicationState.RETURNED else ""

    def get_can_resubmit(self, obj: Application) -> bool:
        return obj.state == ApplicationState.RETURNED

    def get_form4_available(self, obj: Application) -> bool:
        """The countersigned Form-4 can be downloaded (the Police-DSCC setting lets citizens see
        it and the certificate is valid with its PDF); the button on the application page."""
        from apps.citizen.views import _form4_visible
        from apps.compliance import selectors as compliance

        if obj.vehicle_id is None:
            return False
        return _form4_visible(compliance.application_certificate(obj.vehicle_id, obj.pk))

    def get_can_withdraw(self, obj: Application) -> bool:
        return services.can_withdraw(obj)


class CitizenApplicationListSerializer(s.ModelSerializer[Application]):
    chassis_no = s.CharField(source="vehicle.chassis_no", default="", read_only=True)
    op_zone_code = s.CharField(source="op_zone.code", default=None, read_only=True)
    colour_hex = s.CharField(source="op_zone.colour_hex", default=None, read_only=True)
    next_step = s.SerializerMethodField()

    def to_representation(self, instance: Application) -> dict[str, Any]:
        return _without_past_date(instance, super().to_representation(instance))

    @extend_schema_field(NextStepSerializer)
    def get_next_step(self, obj: Application) -> dict[str, Any]:
        return next_action(obj)

    class Meta:
        model = Application
        fields = [
            "id",
            "application_no",
            "type",
            "state",
            "next_step",
            "op_zone_code",
            "colour_hex",
            "chassis_no",
            "submitted_at",
            "sla_due_on",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TimelineEntrySerializer(s.Serializer[Any]):
    at = s.DateTimeField()
    event = s.CharField()
    title_bn = s.CharField()
    title_en = s.CharField()
    by = s.ChoiceField(choices=["you", "office", "system"])
    sla_due_on = s.CharField(required=False)


class CitizenVehicleSerializer(s.Serializer[Any]):
    id = s.UUIDField()
    chassis_no = s.CharField()
    motor_no = s.CharField()
    model_name = s.CharField(source="model.model_name", default="")
    passenger_capacity = s.IntegerField()
    status = s.CharField()
    op_zone_code = s.CharField(source="op_zone.code", default=None)
    colour_hex = s.CharField(source="op_zone.colour_hex", default=None)
    registration = s.SerializerMethodField()

    @staticmethod
    def _fitness(vehicle: Any, registration: Any = None) -> dict[str, Any]:
        """The fitness state the owner sees (W6.3): valid, expiring, expired or none.
        ``legal_to_operate`` is the whole eligibility of the registration (status, dates,
        fitness, dues), not the fitness alone (W6 audit)."""
        from apps.compliance import eligibility, renewals

        state = renewals.state_of(vehicle.pk)
        open_app = renewals.open_renewal(vehicle.pk)
        return {
            "state": state.state,
            "valid_until": state.valid_until,
            "days_left": state.days_left,
            "legal_to_operate": (
                eligibility.eligibility(registration).eligible
                if registration is not None
                else state.legal
            ),
            "renewal_application_id": str(open_app.pk) if open_app else None,
            "renewal_application_no": open_app.application_no if open_app else None,
        }

    def get_registration(self, obj: Any) -> dict[str, Any] | None:
        """The live registration with what the owner may show or download (own vehicles only)."""
        from apps.compliance import eligibility
        from apps.fleet import documents
        from apps.fleet import selectors as fleet_selectors
        from apps.fleet.enums import LIVE_REGISTRATION_STATUSES

        reg = obj.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
        if reg is None:
            return None
        book = reg.blue_books.filter(superseded_by__isnull=True).first()
        return {
            "registration_no": reg.registration_no,
            "plate_no_bn": reg.plate_no_bn,
            "plate_no_en": reg.plate_no_en,
            "area_code_bn": reg.area_code_bn,
            "area_code_en": reg.area_code_en,
            "plate_serial": reg.plate_serial,
            "status": reg.status,
            "status_word": eligibility.public_status(reg),
            "valid_until": reg.valid_until,
            "fitness": self._fitness(obj, reg),
            "qr_svg": documents.qr_data_uri(reg),
            # the Blue Book and the card are offered only when the DSCC settings allow (W7.2)
            "has_blue_book": bool(
                book and book.file_id and settings_store.get_value("CITIZEN_CAN_DOWNLOAD_BLUEBOOK")
            ),
            "has_plate": reg.document_prints.filter(doc_type="PLATE").exists(),
            "has_card": bool(
                settings_store.get_value("CITIZEN_CAN_DOWNLOAD_CARD")
                and fleet_selectors.owners_card(reg) is not None
            ),
        }


class ChassisClaimSerializer(s.Serializer[None]):
    chassis_no = s.CharField(max_length=60)
    sale_code = s.CharField(max_length=40, required=False, allow_blank=True)


class CitizenUploadSerializer(s.Serializer[None]):
    file = s.FileField()
    purpose = s.ChoiceField(choices=["APPLICATION_DOC", "VEHICLE_PHOTO", "PERSON_DOC"])


class ClarificationAnswerSerializer(s.Serializer[None]):
    answer = s.CharField(max_length=4000)
    file_ids = s.ListField(child=s.UUIDField(), required=False, default=list, max_length=10)


class ResubmitSerializer(s.Serializer[None]):
    note = s.CharField(max_length=1000, required=False, allow_blank=True, default="")


class AddDocumentSerializer(s.Serializer[None]):
    doc_type = s.ChoiceField(
        choices=[
            "NID_COPY",
            "PHOTO",
            "FITNESS_CERT",
            "BUET_CLEARANCE",
            "INSURANCE",
            "OWNERSHIP_PROOF",
            "OTHER",
        ]
    )
    file_id = s.UUIDField()
    subtype = s.CharField(max_length=30, required=False, allow_blank=True, default="")


class CitizenVehicleDriverSerializer(s.Serializer[Any]):
    person_id = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField()
    shift = s.CharField()


class CitizenServiceRequestSerializer(s.Serializer[None]):
    """``payload`` as at the counter, except a new driver: ``driver_nid`` instead of an id."""

    type = s.ChoiceField(choices=["OWNER_CHANGE", "VEHICLE_CHANGE", "DRIVER_CHANGE"])
    payload = s.DictField(required=False)
    files = s.DictField(child=s.UUIDField(), required=False, default=dict)


class ActionItemSerializer(s.Serializer[Any]):
    """X9.4: one line of the dashboard's "your to-do" card."""

    id = s.UUIDField()
    application_no = s.CharField()
    type = s.CharField()
    state = s.CharField()
    next_step = NextStepSerializer()
