"""Compliance: checklists, inspections, fitness certificates (DATABASE.md §8, P3.3).

A checklist is versioned: a new version applies only to inspections started after it takes effect.
A measured item's limit is read from the regulatory rules when the inspection is done and stored on
the result, so a later rule change never rewrites an old inspection. Annual cycles arrive in P4.1.
"""

from django.contrib.gis.db import models as gis
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import BaseModel, MasterModel

from .enums import CentreKind, CertStatus, CycleStatus, InspectionKind, InspectionResultCode


class InspectionCentre(MasterModel):
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    kind = models.CharField(max_length=8, choices=CentreKind.choices, default=CentreKind.DSCC)
    address = models.CharField(max_length=300, blank=True)
    location = gis.PointField(srid=4326, null=True, blank=True)
    is_sample = models.BooleanField(default=False)  # not yet decided by DSCC

    class Meta:
        ordering = ["name_en"]

    def __str__(self) -> str:
        return self.name_en


class Checklist(BaseModel):
    version = models.CharField(max_length=20, unique=True)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    approved_ref = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["-effective_from"]

    def __str__(self) -> str:
        return self.version


class ChecklistItem(BaseModel):
    checklist = models.ForeignKey(Checklist, on_delete=models.PROTECT, related_name="items")
    code = models.CharField(max_length=40)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    criteria_bn = models.TextField(blank=True)
    criteria_en = models.TextField(blank=True)
    is_mandatory = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    measure_unit = models.CharField(max_length=10, blank=True)  # e.g. dB, km/h
    # the regulatory rule that gives the limit of a measured item (e.g. HORN_MAX_DB)
    limit_rule = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["sort_order", "code"]
        constraints = [
            models.UniqueConstraint(fields=["checklist", "code"], name="compliance_item_unique")
        ]


class Inspection(BaseModel):
    """One inspection of a vehicle. Open (``completed_at`` empty) until ``complete_inspection``."""

    inspection_no = models.CharField(max_length=30, unique=True)
    vehicle = models.ForeignKey(
        "fleet.Vehicle", on_delete=models.PROTECT, related_name="inspections"
    )
    centre = models.ForeignKey(InspectionCentre, on_delete=models.PROTECT, related_name="+")
    inspector = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    checklist = models.ForeignKey(Checklist, on_delete=models.PROTECT, related_name="inspections")
    kind = models.CharField(max_length=12, choices=InspectionKind.choices)
    inspected_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    result = models.CharField(max_length=4, choices=InspectionResultCode.choices, blank=True)
    defects_summary = models.TextField(blank=True)
    # a plain id: compliance sits below workflow and never imports it
    application_id = models.UUIDField(null=True, blank=True, db_index=True)
    needs_reinspection = models.BooleanField(default=False)
    # the FITNESS invoice of this inspection (P4.1); empty when no fee was active or for a
    # re-inspection of the same application
    invoice = models.ForeignKey(
        "finance.Invoice",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="inspections",
    )
    defect_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # W6.2: what the inspector checked besides the checklist: the three ticks (documents, NID,
    # chassis against the manufacturer's data) and free notes; a pass of an application's
    # inspection needs all three ticks
    verification = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-inspected_at"]
        indexes = [
            models.Index(fields=["vehicle", "-inspected_at"], name="compliance_insp_vehicle")
        ]

    def __str__(self) -> str:
        return self.inspection_no


class InspectionResult(BaseModel):
    inspection = models.ForeignKey(Inspection, on_delete=models.PROTECT, related_name="results")
    item = models.ForeignKey(ChecklistItem, on_delete=models.PROTECT, related_name="+")
    passed = models.BooleanField(null=True, blank=True)  # empty until recorded
    measured_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    limit_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    remarks = models.CharField(max_length=300, blank=True)
    photo_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["inspection", "item"], name="compliance_result_unique")
        ]


class FitnessCertificate(BaseModel):
    """Created on a PASS (waiting for countersignature); valid only once the Traffic Division has
    countersigned. ``issued_on`` is the countersignature date, not the inspection date."""

    cert_no = models.CharField(max_length=30, unique=True)
    vehicle = models.ForeignKey(
        "fleet.Vehicle", on_delete=models.PROTECT, related_name="fitness_certs"
    )
    inspection = models.OneToOneField(
        Inspection, on_delete=models.PROTECT, related_name="certificate"
    )
    status = models.CharField(
        max_length=20, choices=CertStatus.choices, default=CertStatus.PENDING_COUNTERSIGN
    )
    issued_on = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    countersigned_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    countersigned_at = models.DateTimeField(null=True, blank=True)
    refusal_reason = models.TextField(blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    revoke_reason = models.TextField(blank=True)
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    fee_status = models.CharField(max_length=10, default="PENDING")  # mirrors the invoice (P4.1)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["vehicle", "status"], name="compliance_cert_vehicle")]
        constraints = [
            models.CheckConstraint(
                condition=~Q(status="VALID")
                | Q(issued_on__isnull=False, valid_until__isnull=False),
                name="compliance_valid_cert_has_dates",
            )
        ]

    def __str__(self) -> str:
        return self.cert_no


class AnnualCycle(BaseModel):
    """One anniversary year of a registration (cycle 1 is created at issuance; later cycles are
    generated in P4.1). Cycle 1 is covered by the registration fee and the initial fitness."""

    registration = models.ForeignKey(
        "fleet.Registration", on_delete=models.PROTECT, related_name="cycles"
    )
    cycle_no = models.PositiveSmallIntegerField()
    period_start = models.DateField()
    period_end = models.DateField()
    renewal_due_on = models.DateField(null=True, blank=True)  # = period_start for cycle >= 2
    fitness_certificate = models.ForeignKey(
        FitnessCertificate, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    invoice = models.ForeignKey(
        "finance.Invoice", null=True, blank=True, on_delete=models.PROTECT, related_name="cycles"
    )
    # the number of this year's renewal request (``REN-…``), given when the cycle opens
    request_no = models.CharField(max_length=30, blank=True)
    reminders_sent = models.JSONField(default=list, blank=True)  # day thresholds already sent
    overdue_notified = models.BooleanField(default=False)
    waive_reason = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=CycleStatus.choices, default=CycleStatus.OPEN)

    class Meta:
        ordering = ["registration", "cycle_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["registration", "cycle_no"], name="compliance_cycle_unique"
            ),
            models.UniqueConstraint(
                fields=["request_no"],
                condition=~Q(request_no=""),
                name="compliance_cycle_request_no",
            ),
            models.CheckConstraint(
                condition=Q(period_end__gt=models.F("period_start")),
                name="compliance_cycle_range",
            ),
        ]
