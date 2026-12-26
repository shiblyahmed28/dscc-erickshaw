"""Shapes of the approval API (docs/API.md `workflow`)."""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from apps.core.permissions import user_has_permission

from . import approval_selectors, approvals, chassis_review, engine, fitness, limits, zones
from .engine import STAGE_FIELDS
from .enums import (
    OPEN_TASK_STATUSES,
    ApplicationState,
    ApplicationType,
    StageKind,
    StageOrganisation,
    StepMode,
)
from .models import (
    ApprovalPolicy,
    ApprovalStep,
    ApprovalTask,
    Clarification,
    Escalation,
)


def _name(user: Any) -> dict[str, str] | None:
    if user is None:
        return None
    return {
        "id": str(user.pk),
        "name_bn": user.full_name_bn or user.full_name_en or user.email,
        "name_en": user.full_name_en or user.full_name_bn or user.email,
    }


class TaskStepSerializer(s.Serializer[Any]):
    step_no = s.IntegerField()
    name_bn = s.CharField()
    name_en = s.CharField()
    role_code = s.CharField(source="role.code", default="")
    role_name_bn = s.CharField(source="role.name_bn", default="")
    role_name_en = s.CharField(source="role.name_en", default="")
    mode = s.CharField()
    gates = s.ListField(child=s.CharField())
    is_final = s.BooleanField()
    allow_reject = s.BooleanField()


class TaskApplicationSerializer(s.Serializer[Any]):
    id = s.UUIDField()
    application_no = s.CharField()
    type = s.CharField()
    state = s.CharField()
    channel = s.CharField()
    flags = s.ListField(child=s.CharField())
    op_zone_code = s.CharField(source="op_zone.code", default=None)
    colour_hex = s.CharField(source="op_zone.colour_hex", default=None)
    owner_name_bn = s.CharField(source="applicant_person.name_bn", default="")
    owner_name_en = s.CharField(source="applicant_person.name_en", default="")
    chassis_no = s.CharField(source="vehicle.chassis_no", default="")
    sla_due_on = s.DateField(default=None)


class ApprovalTaskSerializer(s.ModelSerializer[ApprovalTask]):
    application = TaskApplicationSerializer()
    step = TaskStepSerializer()
    assignee_user = s.SerializerMethodField()
    claimed_by = s.SerializerMethodField()
    paused = s.SerializerMethodField()
    can_act = s.SerializerMethodField()
    can_verify = s.SerializerMethodField()
    claimed_by_me = s.SerializerMethodField()

    class Meta:
        model = ApprovalTask
        fields = [
            "id",
            "application",
            "step",
            "status",
            "assignee_user",
            "claimed_by",
            "claimed_until",
            "claimed_by_me",
            "due_on",
            "sla_state",
            "paused",
            "can_act",
            "can_verify",
            "decided_at",
            "comment",
            "created_at",
        ]
        read_only_fields = fields

    def _user(self) -> Any:
        return getattr(self.context.get("request"), "user", None)

    def get_assignee_user(self, obj: ApprovalTask) -> Any:
        return _name(obj.assignee_user)

    def get_claimed_by(self, obj: ApprovalTask) -> Any:
        return _name(obj.claimed_by) if obj.claimed_by_id else None

    def get_paused(self, obj: ApprovalTask) -> bool:
        return obj.paused_at is not None

    def get_can_act(self, obj: ApprovalTask) -> bool:
        user = self._user()
        return bool(
            user is not None and obj.status in OPEN_TASK_STATUSES and engine.can_act(user, obj)
        )

    def get_can_verify(self, obj: ApprovalTask) -> bool:
        """May the user verify documents and the applicant from this task? The police may not
        (ADR-X88)."""
        user = self._user()
        return bool(
            self.get_can_act(obj)
            and approval_selectors.verifying_task_for(user, obj.application) is not None
        )

    def get_claimed_by_me(self, obj: ApprovalTask) -> bool:
        user = self._user()
        return bool(user is not None and obj.claimed_by_id == user.pk)


class ClarificationSerializer(s.ModelSerializer[Clarification]):
    asked_by = s.SerializerMethodField()

    class Meta:
        model = Clarification
        fields = [
            "id",
            "question",
            "asked_by",
            "created_at",
            "answer",
            "answered_at",
            "answer_files",
            "task",
        ]
        read_only_fields = fields

    def get_asked_by(self, obj: Clarification) -> Any:
        return _name(obj.asked_by)


class EscalationSerializer(s.ModelSerializer[Escalation]):
    from_user = s.SerializerMethodField()
    to_user = s.SerializerMethodField()

    class Meta:
        model = Escalation
        fields = ["id", "task", "from_user", "to_user", "reason", "created_at"]
        read_only_fields = fields

    def get_from_user(self, obj: Escalation) -> Any:
        return _name(obj.from_user)

    def get_to_user(self, obj: Escalation) -> Any:
        return _name(obj.to_user)


class ApprovalTaskDetailSerializer(ApprovalTaskSerializer):
    """One task with what the review screen needs next to the application."""

    gate_failures = s.SerializerMethodField()
    open_clarification = s.SerializerMethodField()
    escalations = s.SerializerMethodField()
    can_escalate = s.SerializerMethodField()
    can_reassign = s.SerializerMethodField()
    fitness = s.SerializerMethodField()
    limits = s.SerializerMethodField()
    chassis_review = s.SerializerMethodField()
    reject_min_chars = s.SerializerMethodField()

    class Meta(ApprovalTaskSerializer.Meta):
        fields = [
            *ApprovalTaskSerializer.Meta.fields,
            "gate_failures",
            "open_clarification",
            "escalations",
            "can_escalate",
            "can_reassign",
            "fitness",
            "limits",
            "chassis_review",
            "reject_min_chars",
        ]
        read_only_fields = fields

    def get_reject_min_chars(self, obj: ApprovalTask) -> int:
        return approvals.reject_min_chars()

    @extend_schema_field(dict)
    def get_chassis_review(self, obj: ApprovalTask) -> Any:
        return chassis_review.build(obj.application, final_step=obj.step.is_final)

    def get_limits(self, obj: ApprovalTask) -> Any:
        """Per-NID limit and zone quota as the approver sees them on a NEW/REGULARISE task."""
        app = obj.application
        if app.type not in (ApplicationType.NEW, ApplicationType.REGULARISE):
            return None
        person = app.applicant_person
        nid = (
            limits.check_nid(person, exclude_application=app)
            if person is not None and person.has_nid
            else None
        )
        plate_zone = zones.zone_of(app)  # where the plate is issued: the quota that counts
        quota = limits.check_quota(plate_zone, exclude_application=app) if plate_zone else None
        return {
            "nid": (
                # X2.6: + the other cities' counts and whether the national hub answered
                {**nid.as_dict(), "ack_required": bool(obj.step.is_final and nid.warns)}
                if nid
                else None
            ),
            "quota": (
                {"used": quota.used, "quota": quota.quota, "full": quota.full} if quota else None
            ),
            "plate_zone": plate_zone.code if plate_zone else None,
            "acknowledged": obj.limit_warning_acknowledged,
        }

    def get_fitness(self, obj: ApprovalTask) -> Any:
        """Inspection and certificate of this application (Inspector and Traffic steps)."""
        return fitness.summary(obj.application, self._user())

    def get_gate_failures(self, obj: ApprovalTask) -> Any:
        return approvals.gate_failures(obj.application, obj.step)

    def get_open_clarification(self, obj: ApprovalTask) -> Any:
        item = Clarification.objects.filter(task=obj, answered_at__isnull=True).first()
        return ClarificationSerializer(item).data if item else None

    def get_escalations(self, obj: ApprovalTask) -> Any:
        rows = Escalation.objects.filter(application=obj.application).select_related(
            "from_user", "to_user"
        )
        return EscalationSerializer(rows, many=True).data

    def get_can_escalate(self, obj: ApprovalTask) -> bool:
        user = self._user()
        return bool(user and user_has_permission(user, "approval.escalate"))

    def get_can_reassign(self, obj: ApprovalTask) -> bool:
        user = self._user()
        return bool(user and user_has_permission(user, "approval.reassign"))


class ChassisDecisionSerializer(s.Serializer[None]):
    """The final approver's answer for a manually entered chassis (R3.2)."""

    add_to_master = s.BooleanField()
    manufacturer = s.UUIDField(required=False)
    reason = s.CharField(required=False, allow_blank=True, max_length=500)


class CommentSerializer(s.Serializer[None]):
    comment = s.CharField(required=False, allow_blank=True, max_length=1000, default="")
    # the final approver confirms they reviewed the per-NID limit warning (BUSINESS_RULES §6)
    limit_acknowledged = s.BooleanField(required=False, default=False)
    chassis_decision = ChassisDecisionSerializer(required=False)


class RejectSerializer(s.Serializer[None]):
    reason_bn = s.CharField(max_length=2000)
    reason_en = s.CharField(max_length=2000)


class ReasonSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=1000, allow_blank=True)


class QuestionSerializer(s.Serializer[None]):
    question = s.CharField(max_length=2000, allow_blank=True)


class TargetSerializer(s.Serializer[None]):
    to_user_id = s.UUIDField()
    reason = s.CharField(max_length=1000, required=False, allow_blank=True, default="")


class AnswerSerializer(s.Serializer[None]):
    answer = s.CharField(max_length=4000, allow_blank=True)
    file_ids = s.ListField(child=s.UUIDField(), required=False, default=list, max_length=10)


class DocumentVerifySerializer(s.Serializer[None]):
    status = s.ChoiceField(choices=["VERIFIED", "REJECTED"])
    remarks = s.CharField(max_length=500, required=False, allow_blank=True, default="")


class GarageChangeSerializer(s.Serializer[None]):
    garage = s.UUIDField()
    reason = s.CharField(max_length=500)


class NoteSerializer(s.Serializer[None]):
    note = s.CharField(max_length=1000, required=False, allow_blank=True, default="")


class AddDocumentSerializer(s.Serializer[None]):
    doc_type = s.CharField(max_length=20)
    file_id = s.UUIDField()
    subtype = s.CharField(max_length=30, required=False, allow_blank=True, default="")


# ------------------------------------------------------------------ policies


class PolicyStepSerializer(s.ModelSerializer[ApprovalStep]):
    role_code = s.CharField(source="role.code", read_only=True, default="")
    role_name_bn = s.CharField(source="role.name_bn", read_only=True, default="")
    role_name_en = s.CharField(source="role.name_en", read_only=True, default="")

    class Meta:
        model = ApprovalStep
        fields = [
            "id",
            "step_no",
            "name_bn",
            "name_en",
            "role",
            "role_code",
            "role_name_bn",
            "role_name_en",
            "mode",
            "min_approvals",
            "sla_working_days",
            "gates",
            "allow_reject",
            *STAGE_FIELDS,
        ]
        read_only_fields = ["id", "role_code", "role_name_bn", "role_name_en"]


class PolicySerializer(s.ModelSerializer[ApprovalPolicy]):
    steps = PolicyStepSerializer(many=True, read_only=True)
    zone_code = s.CharField(source="op_zone.code", default=None, read_only=True)

    class Meta:
        model = ApprovalPolicy
        fields = [
            "id",
            "application_type",
            "op_zone",
            "zone_code",
            "version",
            "is_active",
            "name_bn",
            "name_en",
            "steps",
            "updated_at",
        ]
        read_only_fields = fields


class PolicyStepInput(s.Serializer[None]):
    step_no = s.IntegerField(min_value=1)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    role = s.CharField(max_length=60, required=False, allow_blank=True, default="")  # code or id
    mode = s.ChoiceField(choices=StepMode.choices, default=StepMode.ANY_ONE)
    min_approvals = s.IntegerField(min_value=1, required=False, default=1)
    sla_working_days = s.IntegerField(min_value=1, max_value=365, default=5)
    gates = s.ListField(child=s.CharField(max_length=40), required=False, default=list)
    allow_reject = s.BooleanField(required=False, default=False)
    # W5.1 stage columns (an edit keeps them; leaving them out makes an officer task)
    code = s.CharField(max_length=30, required=False, allow_blank=True, default="")
    stage_kind = s.ChoiceField(choices=StageKind.choices, default=StageKind.TASK)
    organisation_kind = s.ChoiceField(
        choices=StageOrganisation.choices, default=StageOrganisation.DSCC
    )
    fee_code = s.CharField(max_length=30, required=False, allow_blank=True, default="")
    auto_skip_rule = s.CharField(max_length=40, required=False, allow_blank=True, default="")
    system_action = s.CharField(max_length=40, required=False, allow_blank=True, default="")
    entry_state = s.ChoiceField(
        choices=ApplicationState.choices, required=False, allow_blank=True, default=""
    )
    done_state = s.ChoiceField(
        choices=ApplicationState.choices, required=False, allow_blank=True, default=""
    )
    reject_state = s.ChoiceField(
        choices=ApplicationState.choices, required=False, allow_blank=True, default=""
    )


class PolicyInput(s.Serializer[None]):
    application_type = s.ChoiceField(choices=ApplicationType.choices)
    op_zone = s.UUIDField(required=False, allow_null=True, default=None)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    is_active = s.BooleanField(required=False, default=True)
    steps = PolicyStepInput(many=True)


class PolicyValidateInput(s.Serializer[None]):
    steps = PolicyStepInput(many=True, allow_empty=True)
