"""Applications (DATABASE.md §9): the application, its documents and its append-only timeline.

A DRAFT counter application keeps the whole wizard state in ``form_data``; the applicant, vehicle
and zone stay empty until submit (persons, vehicles and garages are created only then). The
approval engine (policy, steps, tasks) arrives in P3.2.
"""

import uuid

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import BaseModel

from .enums import (
    ApplicationState,
    ApplicationType,
    Channel,
    Decision,
    DocStatus,
    DocType,
    EventType,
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
    rejection_letter_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    rejection_notice_due_on = models.DateField(null=True, blank=True)
    rejection_letter_issued_at = models.DateTimeField(null=True, blank=True)
    assisted_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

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
