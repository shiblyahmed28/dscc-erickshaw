"""Applications (DATABASE.md §9): the application, its documents and its append-only timeline.

A DRAFT counter application keeps the whole wizard state in ``form_data``; the applicant, vehicle
and zone stay empty until submit (persons, vehicles and garages are created only then). The
approval engine (policy, steps, tasks, escalations, clarifications) is below (P3.2).
"""

import uuid

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import BaseModel

from .enums import (
    AppealDecision,
    AppealSubject,
    ApplicationState,
    ApplicationType,
    Channel,
    ChassisDecision,
    Decision,
    DocStatus,
    DocType,
    EventType,
    SlaState,
    StepMode,
    StepStatus,
    TaskStatus,
)


class Application(BaseModel):
    application_no = models.CharField(max_length=30, unique=True)
    type = models.CharField(max_length=20, choices=ApplicationType.choices)
    channel = models.CharField(max_length=8, choices=Channel.choices, default=Channel.COUNTER)
    applicant_person = models.ForeignKey(
        "person.Person",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="applications",
    )
    vehicle = models.ForeignKey(
        "fleet.Vehicle",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="applications",
    )
    # plain id until the fleet registration table exists (P3.4)
    registration_id = models.UUIDField(null=True, blank=True)
    op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="applications"
    )
    # R1.3: the owner's present-address area snapshotted at submit; it decides ``op_zone`` (the
    # officer queue scope) and, from R5.1, the ward digits and zone part of the number
    registration_area = models.ForeignKey(
        "geo.Area", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    registration_ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    registration_ward_overridden = models.BooleanField(default=False)
    form_data = models.JSONField(default=dict, blank=True)
    state = models.CharField(
        max_length=20, choices=ApplicationState.choices, default=ApplicationState.DRAFT
    )
    flags = ArrayField(models.CharField(max_length=30), default=list, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    sla_due_on = models.DateField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision = models.CharField(max_length=10, choices=Decision.choices, blank=True)
    decision_reason_bn = models.TextField(blank=True)
    decision_reason_en = models.TextField(blank=True)
    # R3.2: the approver's answer to "add this manual chassis to the master?"
    chassis_decision = models.CharField(max_length=15, choices=ChassisDecision.choices, blank=True)
    chassis_decision_reason = models.TextField(blank=True)
    rejection_letter_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    rejection_notice_due_on = models.DateField(null=True, blank=True)
    rejection_letter_issued_at = models.DateTimeField(null=True, blank=True)
    assisted_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # P3.2: the chain this application runs on (a policy, copied into ``ApplicationStep``), and the
    # step number where work restarts after a return for correction
    policy = models.ForeignKey(
        "workflow.ApprovalPolicy", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    restart_step_no = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["state", "op_zone"], name="workflow_app_state_zone"),
            models.Index(fields=["applicant_person"], name="workflow_app_applicant"),
            models.Index(
                fields=["sla_due_on"],
                condition=Q(state__in=["SUBMITTED", "IN_REVIEW"]),
                name="workflow_app_sla_open",
            ),
        ]

    def __str__(self) -> str:
        return self.application_no


class ApplicationDocument(BaseModel):
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name="documents")
    doc_type = models.CharField(max_length=20, choices=DocType.choices)
    subtype = models.CharField(max_length=30, blank=True)  # e.g. SIGNED_FORM for doc_type OTHER
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reference = models.CharField(max_length=60, blank=True)  # e.g. the counter receipt number
    status = models.CharField(max_length=10, choices=DocStatus.choices, default=DocStatus.PENDING)
    verified_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["doc_type", "created_at"]


class ApplicationEvent(models.Model):
    """Append-only timeline: rows are never updated or deleted."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name="events")
    event = models.CharField(max_length=30, choices=EventType.choices)
    actor = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    actor_type = models.CharField(max_length=10, default="USER")
    data = models.JSONField(default=dict, blank=True)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["at", "id"]
        indexes = [models.Index(fields=["application", "at"], name="workflow_event_app_at")]

    def __str__(self) -> str:
        return f"{self.event} @ {self.at:%Y-%m-%d %H:%M}"


# ---------------------------------------------------------------- approval engine (P3.2)


class ApprovalPolicy(BaseModel):
    """A chain of steps for one application type, optionally for one operating zone only.

    One active policy per (type, zone); a zone policy wins over the all-zones one (zone NULL).
    Running applications use their own snapshot (``ApplicationStep``), so editing a policy never
    changes work in progress."""

    application_type = models.CharField(max_length=20, choices=ApplicationType.choices)
    op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    version = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)

    class Meta:
        ordering = ["application_type", "op_zone_id", "-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["application_type"],
                condition=Q(is_active=True, op_zone__isnull=True),
                name="workflow_policy_one_active_all_zones",
            ),
            models.UniqueConstraint(
                fields=["application_type", "op_zone"],
                condition=Q(is_active=True, op_zone__isnull=False),
                name="workflow_policy_one_active_per_zone",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.application_type} v{self.version}"


class ApprovalStep(BaseModel):
    """One step of a policy; steps with the same ``step_no`` run in parallel."""

    policy = models.ForeignKey(ApprovalPolicy, on_delete=models.CASCADE, related_name="steps")
    step_no = models.PositiveSmallIntegerField()
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    role = models.ForeignKey("iam.Role", on_delete=models.PROTECT, related_name="+")
    mode = models.CharField(max_length=8, choices=StepMode.choices, default=StepMode.ANY_ONE)
    min_approvals = models.PositiveSmallIntegerField(default=1)
    sla_working_days = models.PositiveSmallIntegerField(default=5)
    gates = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    allow_reject = models.BooleanField(default=False)

    class Meta:
        ordering = ["step_no", "created_at"]


class ApplicationStep(BaseModel):
    """The policy's steps copied onto an application when it is submitted."""

    application = models.ForeignKey(
        Application, on_delete=models.PROTECT, related_name="workflow_steps"
    )
    step_no = models.PositiveSmallIntegerField()
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    role = models.ForeignKey("iam.Role", on_delete=models.PROTECT, related_name="+")
    mode = models.CharField(max_length=8, choices=StepMode.choices)
    min_approvals = models.PositiveSmallIntegerField(default=1)
    sla_working_days = models.PositiveSmallIntegerField(default=5)
    gates = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    allow_reject = models.BooleanField(default=False)
    is_final = models.BooleanField(default=False)  # the last step number of the chain
    status = models.CharField(max_length=10, choices=StepStatus.choices, default=StepStatus.PENDING)
    activated_on = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["step_no", "created_at"]
        indexes = [models.Index(fields=["application", "step_no"], name="workflow_astep_app_no")]


class ApprovalTask(BaseModel):
    """Work for officers: assigned to a role (anyone eligible may claim it) or to one user."""

    application = models.ForeignKey(
        Application, on_delete=models.PROTECT, related_name="approval_tasks"
    )
    step = models.ForeignKey(ApplicationStep, on_delete=models.PROTECT, related_name="tasks")
    assignee_user = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    assignee_role = models.ForeignKey(
        "iam.Role", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    status = models.CharField(max_length=10, choices=TaskStatus.choices, default=TaskStatus.PENDING)
    activated_on = models.DateField(default=timezone.localdate)
    due_on = models.DateField(null=True, blank=True)
    claimed_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    claimed_until = models.DateTimeField(null=True, blank=True)
    paused_at = models.DateTimeField(null=True, blank=True)
    paused_days = models.PositiveSmallIntegerField(default=0)  # working days spent waiting
    sla_state = models.CharField(max_length=6, choices=SlaState.choices, default=SlaState.GREEN)
    decided_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    comment = models.TextField(blank=True)
    limit_warning_acknowledged = models.BooleanField(default=False)
    # after an overturned appeal the final step reopens for someone other than the approver who
    # rejected
    excluded_user = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["due_on", "created_at"]
        indexes = [
            models.Index(fields=["status", "due_on"], name="workflow_task_status_due"),
            models.Index(fields=["application", "status"], name="workflow_task_app_status"),
        ]


class Escalation(BaseModel):
    """A task handed to someone of higher rank (history, never deleted)."""

    application = models.ForeignKey(Application, on_delete=models.PROTECT, related_name="+")
    task = models.ForeignKey(ApprovalTask, on_delete=models.PROTECT, related_name="escalations")
    from_user = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    to_user = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    reason = models.TextField()


class Clarification(BaseModel):
    """A question to the applicant and the answer (with files); the task SLA is paused meanwhile."""

    application = models.ForeignKey(
        Application, on_delete=models.PROTECT, related_name="clarifications"
    )
    task = models.ForeignKey(
        ApprovalTask, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    asked_by = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    question = models.TextField()
    answer = models.TextField(blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)
    answered_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    answer_files = ArrayField(models.UUIDField(), default=list, blank=True)

    class Meta:
        ordering = ["created_at"]


class Appeal(BaseModel):
    """An appeal against a rejection (Rule 4(7)), decided once by a higher authority."""

    appeal_no = models.CharField(max_length=30, unique=True)
    subject_type = models.CharField(
        max_length=12, choices=AppealSubject.choices, default=AppealSubject.APPLICATION
    )
    subject_id = models.UUIDField()
    # for an application appeal the application itself (one appeal per application)
    application = models.OneToOneField(
        Application, null=True, blank=True, on_delete=models.PROTECT, related_name="appeal"
    )
    filed_by_person = models.ForeignKey(
        "person.Person", null=True, on_delete=models.PROTECT, related_name="+"
    )
    filed_by_user = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )  # the counter officer who filed it for the applicant
    rejected_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )  # whose rank the decider must exceed
    filed_on = models.DateField()
    deadline_on = models.DateField()
    grounds = models.TextField()
    file_ids = models.JSONField(default=list, blank=True)
    decision = models.CharField(max_length=10, choices=AppealDecision.choices, blank=True)
    decided_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True)
    letter_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.appeal_no
