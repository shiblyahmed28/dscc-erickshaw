"""One licence record for every module (X3.1, REVISION_X §7).

A ``Licence`` is held by a person and/or an organisation (the manufacturer company for the
MANUFACTURER and MODEL kinds) and may be about a *subject* (an approved model, a garage, a charging
point) through a generic link. Its number comes from the setting ``LICENCE_NUMBER_PATTERN_<KIND>``
and its validity from ``LICENCE_VALIDITY_<KIND>``. A MODEL licence has a quota and a parent
MANUFACTURER licence; its validity follows the parent's. History is never deleted: every change of
status, validity or quota writes a ``LicenceEvent`` (and an audit row).
"""

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.core.models import BaseModel, MasterModel

from .enums import (
    HOLDING_STATUSES,
    AppointmentAction,
    AppointmentPurpose,
    AppointmentStatus,
    ChecklistItemType,
    ChecklistKind,
    ChecklistResult,
    ChecklistRunStatus,
    CommitteePurpose,
    CommitteeRole,
    LicenceEventType,
    LicenceKind,
    LicenceStatus,
    RoundPurpose,
    RoundStatus,
    VoteChoice,
)

_ORG_KINDS = [LicenceKind.MANUFACTURER, LicenceKind.MODEL]
_HOLDING = list(HOLDING_STATUSES)


class Licence(BaseModel):
    kind = models.CharField(max_length=12, choices=LicenceKind.choices)
    licence_no = models.CharField(max_length=60, unique=True)
    holder_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="licences"
    )
    organisation = models.ForeignKey(
        "iam.Organisation",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="licences",
    )
    subject_type = models.ForeignKey(
        "contenttypes.ContentType",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    subject_id = models.UUIDField(null=True, blank=True)
    subject = GenericForeignKey("subject_type", "subject_id")
    # where the licensed premises are (garage, charging point); filters and zone scope use it
    ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    status = models.CharField(
        max_length=10, choices=LicenceStatus.choices, default=LicenceStatus.ACTIVE
    )
    status_reason = models.CharField(max_length=300, blank=True)
    status_changed_at = models.DateTimeField(null=True, blank=True)
    issued_at = models.DateTimeField(default=timezone.now)
    valid_from = models.DateField()
    # empty only for a MODEL licence: it is valid while its parent MANUFACTURER licence is
    valid_until = models.DateField(null=True, blank=True)
    issued_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    quota_total = models.PositiveIntegerField(null=True, blank=True)
    quota_used = models.PositiveIntegerField(default=0)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )
    source_application = models.ForeignKey(
        "workflow.Application",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="licences",
    )
    pdf_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # X6.3: the old W9.2 driver card this licence came from, as "DRIVER_CARD:<uuid>"; empty for
    # every licence made in the new system. It is how a migrated card is recognised again.
    legacy_reference = models.CharField(max_length=80, blank=True, default="")

    class Meta:
        db_table = "licensing_licence"
        ordering = ["-issued_at"]
        indexes = [
            models.Index(fields=["kind", "status"], name="licensing_kind_status_idx"),
            models.Index(fields=["valid_until"], name="licensing_valid_until_idx"),
            models.Index(fields=["subject_type", "subject_id"], name="licensing_subject_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(holder_person__isnull=False) | Q(organisation__isnull=False),
                name="licensing_has_holder",
            ),
            models.CheckConstraint(
                condition=~Q(kind__in=_ORG_KINDS) | Q(organisation__isnull=False),
                name="licensing_org_kinds_have_organisation",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=_ORG_KINDS) | Q(holder_person__isnull=False),
                name="licensing_person_kinds_have_person",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__isnull=False) | Q(kind=LicenceKind.MODEL),
                name="licensing_valid_until_unless_model",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__isnull=True) | Q(valid_until__gte=F("valid_from")),
                name="licensing_valid_range",
            ),
            models.CheckConstraint(
                condition=Q(kind=LicenceKind.MODEL) | Q(quota_total__isnull=True, quota_used=0),
                name="licensing_quota_only_model",
            ),
            models.CheckConstraint(
                condition=Q(quota_total__isnull=True) | Q(quota_used__lte=F("quota_total")),
                name="licensing_quota_not_over",
            ),
            models.CheckConstraint(
                condition=~Q(kind=LicenceKind.MODEL) | Q(parent__isnull=False),
                name="licensing_model_has_parent",
            ),
            models.CheckConstraint(
                condition=Q(subject_type__isnull=True, subject_id__isnull=True)
                | Q(subject_type__isnull=False, subject_id__isnull=False),
                name="licensing_subject_pair",
            ),
            # one live company licence per organisation, one live licence per subject and kind
            models.UniqueConstraint(
                fields=["organisation"],
                condition=Q(kind=LicenceKind.MANUFACTURER, status__in=_HOLDING),
                name="licensing_one_live_manufacturer_per_org",
            ),
            models.UniqueConstraint(
                fields=["kind", "subject_type", "subject_id"],
                condition=Q(status__in=_HOLDING, subject_id__isnull=False),
                name="licensing_one_live_per_subject",
            ),
        ]

    def __str__(self) -> str:
        return self.licence_no


class LicenceEvent(BaseModel):
    """What happened to a licence: issued, suspended, reinstated, cancelled, expired, quota used,
    a reminder sent. ``dedupe_key`` makes a job's write happen once (a reminder per day count)."""

    licence = models.ForeignKey(Licence, on_delete=models.PROTECT, related_name="events")
    type = models.CharField(max_length=12, choices=LicenceEventType.choices)
    actor = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=300, blank=True)
    data = models.JSONField(default=dict, blank=True)
    at = models.DateTimeField(default=timezone.now)
    dedupe_key = models.CharField(max_length=120, null=True, blank=True, unique=True)

    class Meta:
        db_table = "licensing_licence_event"
        ordering = ["-at", "-created_at"]
        indexes = [models.Index(fields=["licence", "type"], name="licensing_event_type_idx")]

    def __str__(self) -> str:
        return f"{self.licence_id} {self.type}"


# ------------------------------------------------------------------ X3.3: appointments


class AppointmentPlace(MasterModel):
    """A DSCC place appointments are held at (an exam centre, an office a visit starts from)."""

    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    address_bn = models.CharField(max_length=255, blank=True)
    address_en = models.CharField(max_length=255, blank=True)
    ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    purposes = ArrayField(
        models.CharField(max_length=16, choices=AppointmentPurpose.choices), default=list
    )

    class Meta:
        db_table = "licensing_appointment_place"
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en


class AppointmentSlot(BaseModel):
    """A published time at a place: ``capacity`` appointments at once. ``booked`` is changed only
    under the slot's row lock, and the database keeps it within the capacity."""

    place = models.ForeignKey(AppointmentPlace, on_delete=models.PROTECT, related_name="slots")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    capacity = models.PositiveSmallIntegerField(default=1)
    booked = models.PositiveSmallIntegerField(default=0)
    is_open = models.BooleanField(default=True)

    class Meta:
        db_table = "licensing_appointment_slot"
        ordering = ["date", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["place", "date", "start_time"], name="licensing_slot_unique_time"
            ),
            models.CheckConstraint(
                condition=Q(capacity__gte=1), name="licensing_slot_capacity_pos"
            ),
            models.CheckConstraint(
                condition=Q(booked__lte=F("capacity")), name="licensing_slot_not_overbooked"
            ),
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")), name="licensing_slot_time_order"
            ),
        ]


class Appointment(BaseModel):
    """An exam or a visit for a licence application. A slot, or (visits only) a free date."""

    application = models.ForeignKey(
        "workflow.Application", on_delete=models.PROTECT, related_name="appointments"
    )
    purpose = models.CharField(max_length=16, choices=AppointmentPurpose.choices)
    status = models.CharField(
        max_length=10, choices=AppointmentStatus.choices, default=AppointmentStatus.SCHEDULED
    )
    slot = models.ForeignKey(
        AppointmentSlot,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    place = models.ForeignKey(
        AppointmentPlace, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    location = models.CharField(max_length=255, blank=True)  # a visit away from a DSCC place
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    officers = models.ManyToManyField("iam.User", blank=True, related_name="appointments")
    note = models.CharField(max_length=300, blank=True)
    reason = models.CharField(max_length=300, blank=True)  # why it was cancelled
    reschedule_count = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "licensing_appointment"
        ordering = ["date", "start_time", "created_at"]
        indexes = [models.Index(fields=["date", "status"], name="licensing_appt_date_idx")]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "purpose"],
                condition=Q(status=AppointmentStatus.SCHEDULED),
                name="licensing_one_open_appointment",
            ),
        ]


class AppointmentChange(BaseModel):
    """The history of an appointment: scheduled, rescheduled, cancelled, done, missed."""

    appointment = models.ForeignKey(Appointment, on_delete=models.PROTECT, related_name="history")
    action = models.CharField(max_length=12, choices=AppointmentAction.choices)
    actor = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=300, blank=True)
    data = models.JSONField(default=dict, blank=True)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "licensing_appointment_change"
        ordering = ["at", "created_at"]


# ------------------------------------------------------------------ X3.3: scored checklists


class ChecklistTemplate(BaseModel):
    """One version of a kind's checklist. Never edited: a change publishes the next version, so a
    run keeps the questions it was filled with."""

    kind = models.CharField(max_length=14, choices=ChecklistKind.choices)
    version = models.PositiveIntegerField()
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    is_current = models.BooleanField(default=True)
    # the overall pass mark: a fixed percent, or the setting that holds it (none: no overall rule)
    pass_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pass_setting = models.CharField(max_length=64, blank=True)

    class Meta:
        db_table = "licensing_checklist_template"
        ordering = ["kind", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["kind", "version"], name="licensing_template_version"),
            models.UniqueConstraint(
                fields=["kind"], condition=Q(is_current=True), name="licensing_template_current"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.kind} v{self.version}"


class ChecklistSection(BaseModel):
    template = models.ForeignKey(
        ChecklistTemplate, on_delete=models.PROTECT, related_name="sections"
    )
    code = models.CharField(max_length=40)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    sort_order = models.PositiveSmallIntegerField(default=0)
    pass_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    pass_setting = models.CharField(max_length=64, blank=True)

    class Meta:
        db_table = "licensing_checklist_section"
        ordering = ["sort_order", "code"]
        constraints = [
            models.UniqueConstraint(fields=["template", "code"], name="licensing_section_unique")
        ]


class ChecklistTemplateItem(BaseModel):
    section = models.ForeignKey(ChecklistSection, on_delete=models.PROTECT, related_name="items")
    code = models.CharField(max_length=40)
    name_bn = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200)
    item_type = models.CharField(max_length=8, choices=ChecklistItemType.choices)
    weight = models.DecimalField(max_digits=6, decimal_places=2, default=1)
    max_score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    # limits of a measured number: fixed, or read from the named settings when the run is signed
    min_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    max_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    min_setting = models.CharField(max_length=64, blank=True)
    max_setting = models.CharField(max_length=64, blank=True)
    # a reading that must be within ± the tolerance setting (percent) of a target
    target_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    tolerance_setting = models.CharField(max_length=64, blank=True)
    unit = models.CharField(max_length=10, blank=True)
    is_mandatory = models.BooleanField(default=True)
    photo_required = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "licensing_checklist_item"
        ordering = ["sort_order", "code"]
        constraints = [
            models.UniqueConstraint(fields=["section", "code"], name="licensing_item_unique")
        ]


class ChecklistRun(BaseModel):
    """A checklist filled in for an application; frozen once signed."""

    template = models.ForeignKey(ChecklistTemplate, on_delete=models.PROTECT, related_name="runs")
    application = models.ForeignKey(
        "workflow.Application", on_delete=models.PROTECT, related_name="checklist_runs"
    )
    appointment = models.ForeignKey(
        Appointment, null=True, blank=True, on_delete=models.PROTECT, related_name="checklist_runs"
    )
    status = models.CharField(
        max_length=8, choices=ChecklistRunStatus.choices, default=ChecklistRunStatus.DRAFT
    )
    filled_by = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    total_points = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    max_points = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    result = models.CharField(max_length=4, choices=ChecklistResult.choices, blank=True)
    summary = models.JSONField(default=dict, blank=True)  # section totals and pass marks applied
    signed_at = models.DateTimeField(null=True, blank=True)
    pdf_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "licensing_checklist_run"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "template"],
                condition=Q(status=ChecklistRunStatus.DRAFT),
                name="licensing_one_draft_run",
            ),
        ]


class ChecklistAnswer(BaseModel):
    run = models.ForeignKey(ChecklistRun, on_delete=models.PROTECT, related_name="answers")
    item = models.ForeignKey(ChecklistTemplateItem, on_delete=models.PROTECT, related_name="+")
    value_yes = models.BooleanField(null=True, blank=True)
    value_number = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    value_text = models.CharField(max_length=1000, blank=True)
    remarks = models.CharField(max_length=300, blank=True)
    photo = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # written at signing: the limits applied and the points given
    limit_min = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    limit_max = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    points = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    max_points = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    passed = models.BooleanField(null=True, blank=True)

    class Meta:
        db_table = "licensing_checklist_answer"
        constraints = [
            models.UniqueConstraint(fields=["run", "item"], name="licensing_answer_unique")
        ]


# ------------------------------------------------------------------ X3.4: committees


class Committee(MasterModel):
    """The committee that reviews applications of one purpose (one active per purpose)."""

    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    purpose = models.CharField(max_length=12, choices=CommitteePurpose.choices)

    class Meta:
        db_table = "licensing_committee"
        ordering = ["purpose", "name_en"]
        constraints = [
            models.UniqueConstraint(
                fields=["purpose"],
                condition=Q(is_active=True),
                name="licensing_one_active_committee",
            )
        ]

    def __str__(self) -> str:
        return self.name_en


class CommitteeMembership(BaseModel):
    """A seat from ``from_at`` until ``to_at`` (empty: still sitting). Ended, never deleted."""

    committee = models.ForeignKey(Committee, on_delete=models.PROTECT, related_name="memberships")
    user = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="committee_seats")
    role = models.CharField(max_length=10, choices=CommitteeRole.choices)
    from_at = models.DateTimeField(default=timezone.now)
    to_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "licensing_committee_membership"
        ordering = ["from_at", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["committee", "user"],
                condition=Q(to_at__isnull=True),
                name="licensing_one_seat_per_user",
            ),
            models.UniqueConstraint(
                fields=["committee"],
                condition=Q(to_at__isnull=True, role=CommitteeRole.CHAIR),
                name="licensing_one_chair",
            ),
            models.UniqueConstraint(
                fields=["committee"],
                condition=Q(to_at__isnull=True, role=CommitteeRole.SECRETARY),
                name="licensing_one_secretary",
            ),
        ]


class CommitteeRound(BaseModel):
    """One vote on one application: opened by a COMMITTEE workflow stage, decided by the chair."""

    application = models.ForeignKey(
        "workflow.Application", on_delete=models.PROTECT, related_name="committee_rounds"
    )
    # empty while no committee of the purpose is active: the round waits for one
    committee = models.ForeignKey(
        Committee, null=True, blank=True, on_delete=models.PROTECT, related_name="rounds"
    )
    step = models.ForeignKey(
        "workflow.ApplicationStep", on_delete=models.PROTECT, related_name="committee_rounds"
    )
    purpose = models.CharField(max_length=10, choices=RoundPurpose.choices)
    number = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=9, choices=RoundStatus.choices, default=RoundStatus.OPEN)
    opened_at = models.DateTimeField(default=timezone.now)
    decision = models.CharField(max_length=7, choices=VoteChoice.choices, blank=True)
    decision_remarks = models.CharField(max_length=1000, blank=True)
    # X5.2: the number of vehicles the chair allows the model, set with the final approval
    quota = models.PositiveIntegerField(null=True, blank=True)
    decided_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    # the quorum applied, and who sat and how they voted, as they were at the decision
    summary = models.JSONField(default=dict, blank=True)
    closed_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    closed_at = models.DateTimeField(null=True, blank=True)
    minutes_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "licensing_committee_round"
        ordering = ["-opened_at", "-number"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "number"], name="licensing_round_number"
            ),
            models.UniqueConstraint(
                fields=["step"],
                condition=Q(status=RoundStatus.OPEN),
                name="licensing_one_open_round",
            ),
        ]


class CommitteeVote(BaseModel):
    """A member's vote in a round, changed in place until the chair decides (each change
    audited)."""

    round = models.ForeignKey(CommitteeRound, on_delete=models.PROTECT, related_name="votes")
    member = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    choice = models.CharField(max_length=7, choices=VoteChoice.choices)
    remarks = models.CharField(max_length=1000, blank=True)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "licensing_committee_vote"
        ordering = ["at"]
        constraints = [
            models.UniqueConstraint(fields=["round", "member"], name="licensing_one_vote")
        ]


class CommitteeAttachment(BaseModel):
    """A paper the member-secretary adds to the minutes of a round."""

    round = models.ForeignKey(CommitteeRound, on_delete=models.PROTECT, related_name="attachments")
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = "licensing_committee_attachment"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["round", "file"], name="licensing_round_file")
        ]
