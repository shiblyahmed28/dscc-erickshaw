"""Application serializers. ``form_data`` keeps a NID only sealed (encrypted); the API opens it and
shows it, the mobile, email and address in full (ADR-X01, ADR-X12)."""

import copy
from datetime import date
from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.core import pii
from apps.core.language import validate_bangla
from apps.core.permissions import user_has_permission
from apps.fleet import selectors as fleet_selectors
from apps.person.enums import NidVerifyStatus
from apps.person.models import NidCheck
from apps.person.serializers import NidCheckSerializer

from . import approval_selectors, chassis_review, letters, service_view
from .enums import AREA_CORRECTABLE_STATES, DRAFT_STATES, ApplicationType
from .models import Appeal, Application, ApplicationDocument, ApplicationEvent
from .steps import STEPS

_SEALED = ("nid_encrypted", "nid_sealed")


def _open_nid(node: dict[str, Any]) -> None:
    """Replace a sealed NID (a new person's ``nid_encrypted``, a summary's ``nid_sealed``) by the
    full number under ``nid``; the keyed hash is dropped (it tells a reader nothing)."""
    node.pop("nid_hash", None)
    for key in _SEALED:
        sealed = node.pop(key, None)
        if isinstance(sealed, str) and sealed:
            try:
                node["nid"] = pii.unseal(sealed)
            except ValueError:
                node["nid"] = ""
        elif key == "nid_sealed" and sealed is not None:
            node.setdefault("nid", "")


def clean_form_data(form: dict[str, Any]) -> dict[str, Any]:
    """A copy of ``form_data`` to send: sealed NIDs opened, everything else as stored."""
    data = copy.deepcopy(form or {})

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            _open_nid(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return data


class BasicDetailsSerializer(s.Serializer[None]):
    """The basic details of a form (W5.2): the buyer's name, mobile and optional email."""

    name_bn = s.CharField(required=False, allow_blank=True, max_length=200)

    def validate_name_bn(self, value: str) -> str:  # the Bangla rule (W5.3)
        return validate_bangla(value)

    name_en = s.CharField(required=False, allow_blank=True, max_length=200)
    mobile = s.CharField(required=False, allow_blank=True, max_length=20)
    email = s.CharField(required=False, allow_blank=True, max_length=254)


class DraftCreateSerializer(s.Serializer[None]):
    type = s.ChoiceField(choices=[ApplicationType.NEW, ApplicationType.REGULARISE])
    basic = BasicDetailsSerializer()


class PayOrderSerializer(s.Serializer[None]):
    order_no = s.CharField(max_length=60)
    bank_name = s.CharField(max_length=100)
    bank_branch = s.CharField(max_length=100)
    order_date = s.DateField()
    scan_file_id = s.UUIDField(required=False, allow_null=True)


class SellFormSerializer(s.Serializer[None]):
    """The counter takes the form fee: cash with the paper receipt number, or a pay order."""

    method = s.ChoiceField(choices=["COUNTER", "PAY_ORDER"])
    receipt_no = s.CharField(required=False, allow_blank=True, max_length=60)
    pay_order = PayOrderSerializer(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["method"] == "PAY_ORDER" and "pay_order" not in attrs:
            raise s.ValidationError({"pay_order": "required"})
        return attrs


class LegacyFormSerializer(s.Serializer[None]):
    """A paper form sold before the system (permission ``form.mark_legacy_paid``)."""

    type = s.ChoiceField(choices=[ApplicationType.NEW, ApplicationType.REGULARISE])
    basic = BasicDetailsSerializer()
    remark = s.CharField(max_length=1000)


class RegistrationAreaSerializer(s.Serializer[None]):
    area = s.UUIDField()
    ward = s.UUIDField(required=False, allow_null=True)
    reason = s.CharField(max_length=300)


class WithdrawSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=300, allow_blank=True)


class DocumentSerializer(s.ModelSerializer[ApplicationDocument]):
    original_name = s.CharField(source="file.original_name", default="", read_only=True)

    class Meta:
        model = ApplicationDocument
        fields = [
            "id",
            "doc_type",
            "subtype",
            "file",
            "original_name",
            "reference",
            "status",
            "remarks",
            "created_at",
        ]
        read_only_fields = fields


class EventSerializer(s.ModelSerializer[ApplicationEvent]):
    actor_name = s.SerializerMethodField()

    class Meta:
        model = ApplicationEvent
        fields = ["id", "event", "actor_type", "actor_name", "data", "at"]
        read_only_fields = fields

    def get_actor_name(self, obj: ApplicationEvent) -> str:
        user = obj.actor
        return (user.shown_name or user.email) if user else ""


class ApplicationListSerializer(s.ModelSerializer[Application]):
    owner_name_bn = s.CharField(source="applicant_person.name_bn", default="", read_only=True)
    owner_name_en = s.CharField(source="applicant_person.name_en", default="", read_only=True)
    chassis_no = s.CharField(source="vehicle.chassis_no", default="", read_only=True)
    op_zone_code = s.CharField(source="op_zone.code", default=None, read_only=True)
    colour_hex = s.CharField(source="op_zone.colour_hex", default=None, read_only=True)
    registration_area_name_en = s.CharField(
        source="registration_area.name_en", default="", read_only=True
    )
    registration_area_name_bn = s.CharField(
        source="registration_area.name_bn", default="", read_only=True
    )
    registration_ward_number = s.IntegerField(
        source="registration_ward.number", default=None, read_only=True
    )

    class Meta:
        model = Application
        fields = [
            "id",
            "application_no",
            "type",
            "kind",
            "channel",
            "state",
            "flags",
            "op_zone",
            "op_zone_code",
            "colour_hex",
            "registration_area",
            "registration_area_name_en",
            "registration_area_name_bn",
            "registration_ward",
            "registration_ward_number",
            "registration_ward_overridden",
            "owner_name_bn",
            "owner_name_en",
            "chassis_no",
            "submitted_at",
            "sla_due_on",
            "legal_due_on",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ApplicationAppealSerializer(s.ModelSerializer):
    class Meta:
        model = Appeal
        fields = ["id", "appeal_no", "filed_on", "decision", "decided_at"]
        read_only_fields = fields


class ApplicationDetailSerializer(ApplicationListSerializer):
    form_data = s.SerializerMethodField()
    documents = DocumentSerializer(many=True, read_only=True)
    vehicle_id = s.UUIDField(read_only=True)
    registration_id = s.UUIDField(read_only=True)
    appeal_deadline = s.SerializerMethodField()
    appeal = s.SerializerMethodField()
    applicant_person_id = s.UUIDField(read_only=True)
    assisted_by_name = s.SerializerMethodField()
    can_edit = s.SerializerMethodField()
    chassis_review = s.SerializerMethodField()
    nid_check = s.SerializerMethodField()
    applicant_verified = s.SerializerMethodField()
    root_application_no = s.CharField(
        source="root_application.application_no", default=None, read_only=True
    )
    checks = s.SerializerMethodField()
    service_request = s.SerializerMethodField()
    garage = s.SerializerMethodField()
    can_correct_area = s.SerializerMethodField()

    class Meta(ApplicationListSerializer.Meta):
        fields = [
            *ApplicationListSerializer.Meta.fields,
            "service_request",
            "can_correct_area",
            "root_application_no",
            "formally_received_on",
            "checks",
            "chassis_review",
            "nid_check",
            "applicant_verified",
            "garage",
            "form_data",
            "documents",
            "vehicle_id",
            "registration_id",
            "rejection_notice_due_on",
            "rejection_letter_issued_at",
            "appeal_deadline",
            "appeal",
            "applicant_person_id",
            "assisted_by_name",
            "can_edit",
        ]
        read_only_fields = fields

    @extend_schema_field(dict)
    def get_chassis_review(self, obj: Application) -> dict[str, Any] | None:
        """Staff only: a citizen's own detail never carries the master-data comparison."""
        user = self._user()
        if user is None or getattr(user, "user_type", "") == "CITIZEN":
            return None
        return chassis_review.build(obj)

    @extend_schema_field(dict)
    def get_garage(self, obj: Application) -> dict[str, Any] | None:
        """The vehicle's current garage and its status (staff only, X1.2)."""
        user = self._user()
        if user is None or getattr(user, "user_type", "") == "CITIZEN":
            return None
        link = fleet_selectors.current_garage(obj.vehicle) if obj.vehicle else None
        if link is None:
            return None
        garage = link.garage
        return {
            "id": str(garage.pk),
            "garage_no": garage.garage_no,
            "name_bn": garage.name_bn,
            "name_en": garage.name_en,
            "status": garage.status,
        }

    @extend_schema_field(dict)
    def get_applicant_verified(self, obj: Application) -> dict[str, bool] | None:
        """Staff only: what the two "applicant checks" buttons have already recorded."""
        user = self._user()
        person = obj.applicant_person
        if user is None or getattr(user, "user_type", "") == "CITIZEN" or person is None:
            return None
        account = getattr(person, "user", None)
        return {
            "nid": person.nid_verify_status
            in (NidVerifyStatus.MANUAL_VERIFIED, NidVerifyStatus.API_VERIFIED),
            "link": bool(account and account.person_link_verified),
        }

    @extend_schema_field(dict)
    def get_nid_check(self, obj: Application) -> dict[str, Any] | None:
        """Staff only: the latest "Verify NID" check of the applicant for this application."""
        user = self._user()
        if (
            user is None
            or getattr(user, "user_type", "") == "CITIZEN"
            or not obj.applicant_person_id
        ):
            return None
        row = (
            NidCheck.objects.filter(person_id=obj.applicant_person_id, application_id=obj.pk)
            .select_related("checked_by")
            .first()
        )
        return dict(NidCheckSerializer(row).data) if row else None

    def get_can_correct_area(self, obj: Application) -> bool:
        """May this officer correct the registration area now? The same test as the action: the
        right to act, an open task of this application they may act on, and an open application."""
        user = self._user()
        if getattr(user, "user_type", "") != "STAFF" or not user_has_permission(
            user, "approval.act"
        ):
            return False
        return (
            obj.state in AREA_CORRECTABLE_STATES
            and approval_selectors.verifying_task_for(user, obj) is not None
        )

    @extend_schema_field(dict)
    def get_service_request(self, obj: Application) -> dict[str, Any] | None:
        """What a service or transfer request wants to change (current beside requested)."""
        staff = getattr(self._user(), "user_type", "") == "STAFF"
        return service_view.describe(obj, staff=staff)

    @extend_schema_field(s.ListField(child=s.DictField()))
    def get_checks(self, obj: Application) -> list[dict[str, Any]]:
        """Staff only: the automatic checks run at submit (W5.1)."""
        user = self._user()
        if user is None or getattr(user, "user_type", "") == "CITIZEN":
            return []
        from . import checks

        return checks.results_of(obj)

    def get_appeal_deadline(self, obj: Application) -> date | None:
        """Last day to appeal a rejection (None when the application was not rejected)."""
        return letters.appeal_deadline(obj) if obj.state in ("REJECTED", "APPEALED") else None

    @extend_schema_field(ApplicationAppealSerializer(allow_null=True))
    def get_appeal(self, obj: Application) -> dict[str, Any] | None:
        """The one appeal an application can have (B-147: a page that did not know of it went on
        offering another one after the final decision)."""
        appeal = Appeal.objects.filter(application=obj).first()
        return ApplicationAppealSerializer(appeal).data if appeal else None

    def _user(self) -> Any:
        request = self.context.get("request")
        return getattr(request, "user", None)

    def get_form_data(self, obj: Application) -> dict[str, Any]:
        return clean_form_data(obj.form_data)

    def get_assisted_by_name(self, obj: Application) -> str:
        user = obj.assisted_by
        return (user.shown_name or user.email) if user else ""

    def get_can_edit(self, obj: Application) -> bool:
        # a submitted request waiting for its fee is DRAFT too, but there is nothing to edit
        if obj.state not in DRAFT_STATES or obj.submitted_at is not None:
            return False
        request = self.context.get("request")
        if request is None or obj.created_by_id == request.user.pk:
            return True
        return user_has_permission(request.user, "application.edit_draft")


class DraftSerializer(ApplicationDetailSerializer):
    """A draft plus the validity (errors and warnings) of each step, for the stepper."""

    steps = s.SerializerMethodField()
    valid = s.SerializerMethodField()
    basic = s.SerializerMethodField()
    form_purchase = s.SerializerMethodField()

    class Meta(ApplicationDetailSerializer.Meta):
        fields = [
            *ApplicationDetailSerializer.Meta.fields,
            "steps",
            "valid",
            "basic",
            "form_purchase",
        ]
        read_only_fields = fields

    def _results(self, obj: Application) -> dict[str, Any]:
        cache: dict[Any, Any] = self.__dict__.setdefault("_results_cache", {})
        if obj.pk not in cache:
            from .steps import evaluate

            cache[obj.pk] = evaluate(obj)
        result: dict[str, Any] = cache[obj.pk]
        return result

    def get_steps(self, obj: Application) -> dict[str, Any]:
        out: dict[str, Any] = {}
        saved = (obj.form_data or {}).get("valid") or {}
        for name, res in self._results(obj).items():
            out[name] = {
                "saved": name in saved,
                "valid": res.valid and name in saved,
                "errors": res.errors,
                "warnings": res.warnings,
            }
        return out

    def get_valid(self, obj: Application) -> bool:
        saved = (obj.form_data or {}).get("valid") or {}
        return all(self._results(obj)[n].valid and n in saved for n in STEPS)

    def get_basic(self, obj: Application) -> dict[str, str]:
        """The basic details, in full."""
        from .forms import basic_of

        return basic_of(obj)

    def get_form_purchase(self, obj: Application) -> dict[str, Any] | None:
        from .forms import purchase_summary

        return purchase_summary(obj)


class NidCheckValuesSerializer(s.Serializer[None]):
    """What the counter typed for the person step ("Verify NID" before the person exists)."""

    nid = s.CharField(max_length=40)
    name_bn = s.CharField(max_length=150, required=False, allow_blank=True)
    name_en = s.CharField(max_length=150, required=False, allow_blank=True)
    father_name = s.CharField(max_length=150, required=False, allow_blank=True)
    mother_name = s.CharField(max_length=150, required=False, allow_blank=True)
    date_of_birth = s.DateField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        dob = attrs.get("date_of_birth")
        if dob is not None:
            attrs["date_of_birth"] = dob.isoformat()
        return attrs


# ------------------------------------------------------------------ tracker (W5.1, schema only)
# ``tracker.build`` makes the payload; these describe it for OpenAPI and the typed client.


class TrackerTextSerializer(s.Serializer[Any]):
    bn = s.CharField()
    en = s.CharField()


class TrackerStepSerializer(s.Serializer[Any]):
    step_no = s.IntegerField()
    code = s.CharField()
    name_bn = s.CharField()
    name_en = s.CharField()
    stage_kind = s.ChoiceField(choices=["TASK", "PAYMENT", "BOOKING", "SYSTEM", "COMMITTEE"])
    organisation_kind = s.ChoiceField(choices=["DSCC", "POLICE", "CITIZEN", "SYSTEM", "COMMITTEE"])
    status = s.ChoiceField(choices=["PENDING", "ACTIVE", "DONE", "SKIPPED", "CANCELLED"])
    progress = s.ChoiceField(choices=["DONE", "CURRENT", "PENDING", "SKIPPED", "FAILED"])
    activated_on = s.DateField(allow_null=True)
    completed_at = s.DateTimeField(allow_null=True)
    invoice_id = s.UUIDField(required=False, help_text="On an open payment step only")
    role_code = s.CharField(required=False, help_text="Staff tracker only")


class TrackerHistorySerializer(s.Serializer[Any]):
    state = s.CharField()
    label = TrackerTextSerializer()  # type: ignore[assignment]  # the API key is "label"
    at = s.DateTimeField()
    previous_state = s.CharField(required=False, help_text="Staff tracker only")
    actor = s.CharField(required=False, help_text="Staff tracker only")
    actor_bn = s.CharField(required=False, help_text="Staff tracker only")
    note = s.CharField(required=False, help_text="Staff tracker only")


class TrackerClockSerializer(s.Serializer[Any]):
    formally_received_on = s.DateField(allow_null=True)
    legal_due_on = s.DateField(allow_null=True)
    days_left = s.IntegerField(allow_null=True)
    sla_days = s.IntegerField(help_text="Working days the decision may take (rule DECISION_SLA_WD)")


class TrackerCheckSerializer(s.Serializer[Any]):
    code = s.CharField()
    status = s.ChoiceField(choices=["PASS", "WARN", "FAIL", "SKIPPED"])
    detail = s.DictField()
    run_at = s.DateTimeField()


class NextStepButtonSerializer(s.Serializer[Any]):
    label_bn = s.CharField()
    label_en = s.CharField()
    target = s.CharField(help_text="A citizen-portal path")


class NextStepAppointmentSerializer(s.Serializer[Any]):
    date = s.DateField()
    start_time = s.TimeField(allow_null=True)
    place_bn = s.CharField(allow_blank=True)
    place_en = s.CharField(allow_blank=True)


class NextStepSerializer(s.Serializer[Any]):
    """X9.4: the one "what happens next" answer (``citizen.next_actions.next_action``)."""

    code = s.CharField()
    title_bn = s.CharField()
    title_en = s.CharField()
    text_bn = s.CharField()
    text_en = s.CharField()
    button = NextStepButtonSerializer(allow_null=True)
    due_at = s.DateField(allow_null=True)
    amount = s.CharField(allow_null=True)
    appointment = NextStepAppointmentSerializer(allow_null=True)
    blocking_party = s.ChoiceField(choices=["CITIZEN", "DSCC", "POLICE", "COMMITTEE", "NONE"])


class WaitingForSerializer(s.Serializer[Any]):
    party = s.ChoiceField(choices=["CITIZEN", "DSCC", "POLICE", "COMMITTEE", "NONE"])
    since = s.DateTimeField(allow_null=True)


class TrackerSerializer(s.Serializer[Any]):
    application_no = s.CharField()
    kind = s.CharField()
    root_application_no = s.CharField(allow_null=True)
    state = s.CharField()
    label = TrackerTextSerializer()  # type: ignore[assignment]  # the API key is "label"
    next_action = TrackerTextSerializer()
    next_step = NextStepSerializer()
    waiting_for = WaitingForSerializer()
    steps = TrackerStepSerializer(many=True)
    history = TrackerHistorySerializer(many=True)
    clock = TrackerClockSerializer()
    checks = TrackerCheckSerializer(many=True, required=False, help_text="Staff tracker only")
