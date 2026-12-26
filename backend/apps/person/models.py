"""Person registry: persons (NID protected), owner and driver profiles, documents, training.

One row per human being (DATABASE.md §6, BUSINESS_RULES §9). The NID is stored only as
``nid_encrypted`` + ``nid_hash`` + ``nid_last4``; staff see it in full through ``pii.plain_nid``
(ADR-X01), and it is never stored in plain text.
"""

from datetime import date
from typing import Any

from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import Q
from django.utils.translation import get_language

from apps.core.models import BaseModel

from .enums import (
    BloodGroup,
    CardStatus,
    DocumentStatus,
    DocumentType,
    Education,
    Gender,
    LicenceStatus,
    MaritalStatus,
    NidCheckResult,
    NidVerifyStatus,
    TrainingStatus,
)


class Person(BaseModel):
    # a person may be registered without a NID (all three empty) and get one later; the hash is
    # unique among those that have one (several NULLs are allowed)
    nid_hash = models.CharField(max_length=64, unique=True, null=True, blank=True)
    nid_encrypted = models.BinaryField(null=True, blank=True)
    nid_last4 = models.CharField(max_length=4, db_index=True, blank=True, default="")
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150, blank=True)
    father_name = models.CharField(max_length=150, blank=True)
    mother_name = models.CharField(max_length=150, blank=True)
    spouse_name = models.CharField(max_length=150, blank=True)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=15, choices=Gender.choices)
    mobile = models.CharField(max_length=20, blank=True, db_index=True)
    email = models.EmailField(max_length=254, blank=True)
    occupation = models.CharField(max_length=100, blank=True)
    education = models.CharField(max_length=10, choices=Education.choices, default=Education.NONE)
    education_other = models.CharField(max_length=100, blank=True)  # the text for "Other"
    marital_status = models.CharField(max_length=10, choices=MaritalStatus.choices, blank=True)
    dependants_count = models.PositiveSmallIntegerField(null=True, blank=True)
    present_address = models.TextField(blank=True)
    permanent_address = models.TextField(blank=True)
    present_ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="residents"
    )
    # R1.3 structured addresses: ``present_address`` / ``permanent_address`` above stay as the
    # computed display string (``geo.address.resolve_address`` builds it)
    present_area = models.ForeignKey(
        "geo.Area", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    present_area_other_text = models.CharField(max_length=150, blank=True)
    present_ward_overridden = models.BooleanField(default=False)
    present_op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    present_address_line = models.CharField(max_length=200, blank=True)
    permanent_area = models.ForeignKey(
        "geo.Area", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    permanent_area_other_text = models.CharField(max_length=150, blank=True)
    permanent_ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    permanent_ward_overridden = models.BooleanField(default=False)
    permanent_op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    permanent_address_line = models.CharField(max_length=200, blank=True)
    permanent_is_outside_dscc = models.BooleanField(default=False)
    permanent_outside_text = models.CharField(
        max_length=250, blank=True
    )  # district/upazila/village
    photo_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    nid_verify_status = models.CharField(
        max_length=20, choices=NidVerifyStatus.choices, default=NidVerifyStatus.UNVERIFIED
    )
    nid_verified_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    nid_verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name_en", "name_bn"]
        indexes = [
            GinIndex(name="person_name_bn_trgm", fields=["name_bn"], opclasses=["gin_trgm_ops"]),
            GinIndex(name="person_name_en_trgm", fields=["name_en"], opclasses=["gin_trgm_ops"]),
        ]

    def __str__(self) -> str:
        return self.name_en or self.name_bn

    @property
    def shown_name(self) -> str:
        """The name in the language of the request, the other one when it is missing. For a field
        that carries one name, not a ``_bn``/``_en`` pair (as ``User.shown_name``)."""
        first, second = self.name_bn, self.name_en
        if (get_language() or "bn").startswith("en"):
            first, second = second, first
        return first or second

    def age_on(self, on: date) -> int:
        """Completed years on ``on`` (29 Feb birthdays count from 1 March in common years)."""
        years = on.year - self.date_of_birth.year
        if (on.month, on.day) < (self.date_of_birth.month, self.date_of_birth.day):
            years -= 1
        return years

    @property
    def has_nid(self) -> bool:
        return bool(self.nid_hash)

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.nid_hash:
            if len(self.nid_last4) != 4:
                raise ValueError("nid_last4 must be the last four digits")
        elif self.nid_encrypted or self.nid_last4:
            raise ValueError("a person without a NID cannot have an encrypted NID or last four")
        super().save(*args, **kwargs)


class OwnerProfile(BaseModel):
    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="owner_profile")
    owner_no = models.CharField(max_length=30, unique=True)
    declared_regs_other_cc = models.PositiveSmallIntegerField(default=0)
    over_limit_flag = models.BooleanField(default=False)
    over_limit_flagged_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return self.owner_no


class DriverProfile(BaseModel):
    person = models.OneToOneField(Person, on_delete=models.PROTECT, related_name="driver_profile")
    driver_no = models.CharField(max_length=30, unique=True)
    blood_group = models.CharField(max_length=3, choices=BloodGroup.choices, blank=True)
    other_licence_no = models.CharField(max_length=40, blank=True)
    other_licence_expiry = models.DateField(null=True, blank=True)
    training_status = models.CharField(
        max_length=10, choices=TrainingStatus.choices, default=TrainingStatus.NONE
    )
    card_no = models.CharField(max_length=30, unique=True, null=True, blank=True)
    card_issued_on = models.DateField(null=True, blank=True)
    card_status = models.CharField(
        max_length=12, choices=CardStatus.choices, default=CardStatus.NOT_ISSUED
    )

    def __str__(self) -> str:
        return self.driver_no


class PersonDocument(BaseModel):
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="documents")
    doc_type = models.CharField(max_length=15, choices=DocumentType.choices)
    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(
        max_length=10, choices=DocumentStatus.choices, default=DocumentStatus.PENDING
    )
    verified_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class TrainingRecord(BaseModel):
    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="training_records")
    provider = models.CharField(max_length=150)
    course = models.CharField(max_length=150)
    completed_on = models.DateField()
    certificate_no = models.CharField(max_length=60, blank=True)
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-completed_on"]


class DriverCard(BaseModel):
    """One issued driver ID card (history is kept). ``person_driver_profile.card_*`` mirror the
    current ACTIVE card; re-issuing marks the old one LOST or REVOKED with a reason."""

    driver_profile = models.ForeignKey(
        DriverProfile, on_delete=models.PROTECT, related_name="cards"
    )
    card_no = models.CharField(max_length=30)
    version = models.PositiveSmallIntegerField(default=1)
    issued_on = models.DateField()
    status = models.CharField(max_length=10, choices=CardStatus.choices, default=CardStatus.ACTIVE)
    status_reason = models.CharField(max_length=300, blank=True)
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["driver_profile"],
                condition=Q(status="ACTIVE"),
                name="person_one_active_card_per_driver",
            ),
            models.UniqueConstraint(
                fields=["driver_profile", "version"], name="person_card_version_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.card_no} #{self.version}"


class NidCheck(BaseModel):
    """One "Verify NID" check against the NID service (R3.3), kept as history. Advisory: it never
    blocks anything by itself. Only field names of the mismatches are stored, not the values."""

    person = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="nid_checks")
    # a plain id: person sits below workflow
    application_id = models.UUIDField(null=True, blank=True, db_index=True)
    result = models.CharField(max_length=10, choices=NidCheckResult.choices)
    matched = models.JSONField(default=list)  # field names that matched
    mismatched = models.JSONField(default=list)  # [{"field": name}]
    provider = models.CharField(max_length=20, default="mock")
    checked_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    checked_at = models.DateTimeField()

    class Meta:
        db_table = "person_nid_check"
        ordering = ["-checked_at"]


class DriverLicence(BaseModel):
    """One issued driver licence (history is kept). The licence number ``DL-YYYY-NNNNNN`` is
    unique; the PDF card is stored as a ``core_file`` and linked here."""

    driver_profile = models.ForeignKey(
        DriverProfile, on_delete=models.PROTECT, related_name="licences"
    )
    application_id = models.UUIDField(null=True, blank=True, db_index=True)
    licence_no = models.CharField(max_length=30, unique=True)
    issue_date = models.DateField()
    expiry_date = models.DateField()
    status = models.CharField(
        max_length=10, choices=LicenceStatus.choices, default=LicenceStatus.ACTIVE
    )
    status_reason = models.CharField(max_length=300, blank=True)
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "person_driver_licence"
        ordering = ["-issue_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["driver_profile"],
                condition=Q(status="ACTIVE"),
                name="person_one_active_licence_per_driver",
            ),
        ]

    def __str__(self) -> str:
        return self.licence_no
