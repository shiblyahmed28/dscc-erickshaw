"""Enforcement: Rule 19 cases, evidence and fines (W10.1).

Police case officers file cases against a vehicle, driver or owner, attach append-only evidence
and, where set, impose a fine payable to the Government treasury through the finance invoice
flow.
"""

from decimal import Decimal

from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel

from .enums import CLOSED_CASE_STATUSES, CaseStatus, SubjectType


class EnfOffenceType(BaseModel):
    """A Rule 19 offence with its default fine (from Police settings). Seeded once; editable by
    police admins through the settings/admin UI."""

    offence_code = models.CharField(max_length=20, unique=True)
    title_bn = models.CharField(max_length=150)
    title_en = models.CharField(max_length=150)
    description_bn = models.CharField(max_length=300, blank=True)
    description_en = models.CharField(max_length=300, blank=True)
    fine_amount = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "enf_offence_type"
        ordering = ["offence_code"]

    def __str__(self) -> str:
        return f"{self.offence_code} — {self.title_en}"


class EnfCase(BaseModel):
    """One enforcement case filed against a vehicle, driver or owner. Append-only: status moves
    FILED → SETTLED / FORWARDED_TO_COURT / WITHDRAWN and is never reversed."""

    case_no = models.CharField(max_length=30, unique=True)
    offence_type = models.ForeignKey(EnfOffenceType, on_delete=models.PROTECT, related_name="cases")
    subject_type = models.CharField(max_length=10, choices=SubjectType.choices)
    subject_id = models.UUIDField()
    registration = models.ForeignKey(
        "fleet.Registration", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    driver_profile = models.ForeignKey(
        "person.DriverProfile",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    owner_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    police_division = models.ForeignKey(
        "police.PoliceDivision", on_delete=models.PROTECT, related_name="enf_cases"
    )
    status = models.CharField(max_length=20, choices=CaseStatus.choices, default=CaseStatus.FILED)
    fine_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    fine_invoice = models.ForeignKey(
        "finance.Invoice",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    filed_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="enf_cases_filed"
    )
    filed_at = models.DateTimeField(auto_now_add=True)
    resolved_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "enf_case"
        ordering = ["-filed_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(fine_amount__gte=0),
                name="enf_case_fine_nonneg",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "police_division"], name="enf_case_status_div"),
            models.Index(fields=["subject_type", "subject_id"], name="enf_case_subject"),
            models.Index(fields=["filed_by", "filed_at"], name="enf_case_filer"),
        ]

    def __str__(self) -> str:
        return self.case_no

    @property
    def is_closed(self) -> bool:
        return self.status in CLOSED_CASE_STATUSES


class EnfEvidence(BaseModel):
    """Append-only evidence attached to a case. A row is never deleted or modified after creation;
    the sha256 of the stored file is kept so tampering is detectable."""

    case = models.ForeignKey(EnfCase, on_delete=models.PROTECT, related_name="evidence")
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    sha256 = models.CharField(max_length=64)
    captured_at = models.DateTimeField()
    captured_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="enf_evidence_captured"
    )
    description_bn = models.CharField(max_length=300, blank=True)
    description_en = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "enf_evidence"
        ordering = ["captured_at"]
        indexes = [
            models.Index(fields=["case", "captured_at"], name="enf_evidence_case"),
        ]

    def __str__(self) -> str:
        return f"evidence for {self.case.case_no}"
