"""Enforcement: Rule 19 cases, evidence and fines (W10.1); Rule 18 accidents (W10.2).

Police case officers file cases against a vehicle, driver or owner, attach append-only evidence
and, where set, impose a fine payable to the Government treasury through the finance invoice
flow. Police also record accidents; DSCC is notified automatically and the accident appears on
the vehicle, owner and driver profiles.
"""

from decimal import Decimal

from django.db import models
from django.db.models import F, Q

from apps.core.models import BaseModel

from .enums import (
    CLOSED_ACCIDENT_STATUSES,
    CLOSED_CASE_STATUSES,
    AccidentStatus,
    CaseStatus,
    Injury,
    PayerRole,
    PersonRole,
    SubjectType,
)


class EnfOffenceType(BaseModel):
    """A Rule 19 offence: what it is called and where the law names it. Its fine lives in
    ``EnfOffenceFine`` versions (X1.3), edited by the police administrator in Police settings; a
    case keeps the version it was filed under."""

    offence_code = models.CharField(max_length=20, unique=True)
    title_bn = models.CharField(max_length=150)
    title_en = models.CharField(max_length=150)
    description_bn = models.CharField(max_length=300, blank=True)
    description_en = models.CharField(max_length=300, blank=True)
    rule_ref = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "enf_offence_type"
        ordering = ["offence_code"]

    def __str__(self) -> str:
        return f"{self.offence_code} — {self.title_en}"


class EnfOffenceFine(BaseModel):
    """One effective-dated version of an offence's fine (X1.3, ADR-017 rules: versions of one
    ``code`` never overlap, those in effect are never edited). ``code`` repeats the offence code
    so ``core.versioning`` works on it. VAT goes on the fine only when this flag *and* the FINE
    fee row allow it (ADR-X19)."""

    code = models.CharField(max_length=20)
    offence_type = models.ForeignKey(EnfOffenceType, on_delete=models.PROTECT, related_name="fines")
    fine_amount = models.DecimalField(max_digits=12, decimal_places=2)
    repeat_amount = models.DecimalField(max_digits=12, decimal_places=2)
    vat_applicable = models.BooleanField(default=False)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "enf_offence_fine"
        ordering = ["code", "effective_from"]
        constraints = [
            models.CheckConstraint(
                condition=Q(fine_amount__gte=0) & Q(repeat_amount__gte=0),
                name="enf_offence_fine_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True) | Q(effective_to__gt=F("effective_from")),
                name="enf_offence_fine_period_valid",
            ),
        ]
        indexes = [models.Index(fields=["code", "effective_from"], name="enf_offence_fine_code")]

    def __str__(self) -> str:
        end = self.effective_to or "…"
        return f"{self.code} {self.fine_amount} [{self.effective_from} → {end})"


class EnfCase(BaseModel):
    """One enforcement case filed against a vehicle, driver, owner or driving licence, for one
    offence. Status moves FILED →
    SETTLED / FORWARDED_TO_COURT / WITHDRAWN; the only way back is SETTLED → FILED when the fine
    payment is reversed or refunded (X1.3)."""

    case_no = models.CharField(max_length=30, unique=True)
    offence_type = models.ForeignKey(EnfOffenceType, on_delete=models.PROTECT, related_name="cases")
    # the fine version the case was filed under, and whether the repeat amount applied (X1.3)
    offence_fine = models.ForeignKey(
        EnfOffenceFine, null=True, blank=True, on_delete=models.PROTECT, related_name="cases"
    )
    is_repeat = models.BooleanField(default=False)
    subject_type = models.CharField(max_length=20, choices=SubjectType.choices)
    subject_id = models.UUIDField()
    registration = models.ForeignKey(
        "fleet.Registration", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # a vehicle with no registration yet: its open application, for zone scope and revenue
    application = models.ForeignKey(
        "workflow.Application", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    driver_profile = models.ForeignKey(
        "person.DriverProfile",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    # the person who pays the fine, as found at filing (a later transfer does not move it)
    owner_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    payer_role = models.CharField(max_length=10, choices=PayerRole.choices, blank=True)
    # X4.1: the vehicle's owner at filing; told about the case when somebody else pays
    vehicle_owner_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # the number of a DRIVING_LICENCE subject, as filed; ``subject_id`` is the licence itself
    licence_no = models.CharField(max_length=60, blank=True)
    # X4.1: where and when the offence happened, and what the officer noted
    occurred_at = models.DateTimeField(null=True, blank=True)
    place = models.CharField(max_length=200, blank=True)
    ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    notes = models.CharField(max_length=500, blank=True)
    # the day the last fine reminder was sent (the job's claim)
    reminded_on = models.DateField(null=True, blank=True)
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


class EnfAccident(BaseModel):
    """One traffic accident recorded by police (Rule 18). Who and what was involved is in
    ``EnfAccidentVehicle`` and ``EnfAccidentPerson``; photos in ``EnfAccidentFile``. DSCC is
    notified automatically and the accident appears on the vehicle, owner and driver profiles."""

    accident_no = models.CharField(max_length=30, unique=True)
    police_division = models.ForeignKey(
        "police.PoliceDivision", on_delete=models.PROTECT, related_name="enf_accidents"
    )
    police_station = models.CharField(max_length=150, blank=True)
    accident_date = models.DateField()
    accident_time = models.TimeField(null=True, blank=True)
    ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    location_bn = models.CharField(max_length=200)
    location_en = models.CharField(max_length=200)
    description_bn = models.CharField(max_length=500, blank=True)
    description_en = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=20, choices=AccidentStatus.choices, default=AccidentStatus.REPORTED
    )
    related_case = models.ForeignKey(
        "enforcement.EnfCase",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="accidents",
    )
    reported_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="enf_accidents_filed"
    )
    reported_at = models.DateTimeField(auto_now_add=True)
    resolved_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_note = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "enf_accident"
        ordering = ["-accident_date", "-reported_at"]
        indexes = [
            models.Index(fields=["status", "police_division"], name="enf_accident_status_div"),
            models.Index(fields=["reported_by", "reported_at"], name="enf_accident_filer"),
        ]

    def __str__(self) -> str:
        return self.accident_no

    @property
    def is_closed(self) -> bool:
        return self.status in CLOSED_ACCIDENT_STATUSES


class EnfAccidentVehicle(BaseModel):
    """A vehicle in an accident: a registered e-rickshaw with its owner on that day and the driver
    if identified, or another vehicle described in words."""

    accident = models.ForeignKey(EnfAccident, on_delete=models.PROTECT, related_name="vehicles")
    vehicle = models.ForeignKey(
        "fleet.Vehicle", null=True, blank=True, on_delete=models.PROTECT, related_name="accidents"
    )
    description = models.CharField(max_length=150, blank=True)
    driver_profile = models.ForeignKey(
        "person.DriverProfile",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="accidents",
    )
    owner_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="accidents"
    )

    class Meta:
        db_table = "enf_accident_vehicle"
        ordering = ["created_at", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(vehicle__isnull=False)
                | ~Q(description="")
                | Q(driver_profile__isnull=False)
                | Q(owner_person__isnull=False),
                name="enf_accident_vehicle_named",
            ),
            models.UniqueConstraint(
                fields=["accident", "vehicle"],
                condition=Q(vehicle__isnull=False),
                name="enf_accident_vehicle_once",
            ),
        ]


class EnfAccidentPerson(BaseModel):
    """Somebody involved or hurt: a person of the register, or a name typed by the officer. No NID
    is ever typed here."""

    accident = models.ForeignKey(EnfAccident, on_delete=models.PROTECT, related_name="people")
    person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    name = models.CharField(max_length=150, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=12, choices=PersonRole.choices)
    injury = models.CharField(max_length=10, choices=Injury.choices, default=Injury.NONE)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "enf_accident_person"
        ordering = ["created_at", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(person__isnull=False) | ~Q(name=""),
                name="enf_accident_person_named",
            ),
        ]


class EnfAccidentFile(BaseModel):
    """A photo or paper of an accident. Append-only, like case evidence."""

    accident = models.ForeignKey(EnfAccident, on_delete=models.PROTECT, related_name="files")
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    sha256 = models.CharField(max_length=64)

    class Meta:
        db_table = "enf_accident_file"
        ordering = ["created_at", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["accident", "file"], name="enf_accident_file_once"),
        ]
