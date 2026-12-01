"""Person enums (values UPPER_SNAKE, DATABASE.md §6 and §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Gender(models.TextChoices):
    MALE = "MALE", _("Male")
    FEMALE = "FEMALE", _("Female")
    THIRD_GENDER = "THIRD_GENDER", _("Third gender")


class MaritalStatus(models.TextChoices):
    SINGLE = "SINGLE", _("Single")
    MARRIED = "MARRIED", _("Married")
    WIDOWED = "WIDOWED", _("Widowed")
    DIVORCED = "DIVORCED", _("Divorced")
    SEPARATED = "SEPARATED", _("Separated")


class Education(models.TextChoices):
    # Schedule I item 9 (W5.3): None, PSC, JSC, SSC, HSC, Diploma, Honours, Masters, PhD, Other
    NONE = "NONE", _("None")
    PSC = "PSC", _("PSC")
    JSC = "JSC", _("JSC")
    SSC = "SSC", _("SSC")
    HSC = "HSC", _("HSC")
    DIPLOMA = "DIPLOMA", _("Diploma")
    HONOURS = "HONOURS", _("Honours")
    MASTERS = "MASTERS", _("Masters")
    PHD = "PHD", _("PhD")
    OTHER = "OTHER", _("Other")


class NidVerifyStatus(models.TextChoices):
    UNVERIFIED = "UNVERIFIED", _("Unverified")
    MANUAL_VERIFIED = "MANUAL_VERIFIED", _("Verified manually")
    API_VERIFIED = "API_VERIFIED", _("Verified by the NID service")
    FAILED = "FAILED", _("Verification failed")


class NidCheckResult(models.TextChoices):
    VERIFIED = "VERIFIED", _("NID verified")
    PARTIAL = "PARTIAL", _("Partially matched")
    NOT_FOUND = "NOT_FOUND", _("NID not verified")
    BLOCKED = "BLOCKED", _("NID blocked at the source")


class BloodGroup(models.TextChoices):
    A_POS = "A+", "A+"
    A_NEG = "A-", "A-"
    B_POS = "B+", "B+"
    B_NEG = "B-", "B-"
    AB_POS = "AB+", "AB+"
    AB_NEG = "AB-", "AB-"
    O_POS = "O+", "O+"
    O_NEG = "O-", "O-"


class TrainingStatus(models.TextChoices):
    NONE = "NONE", _("None")
    ENROLLED = "ENROLLED", _("Enrolled")
    COMPLETED = "COMPLETED", _("Completed")


class CardStatus(models.TextChoices):
    NOT_ISSUED = "NOT_ISSUED", _("Not issued")
    ACTIVE = "ACTIVE", _("Active")
    LOST = "LOST", _("Lost")
    REVOKED = "REVOKED", _("Revoked")


class DocumentType(models.TextChoices):
    NID_COPY = "NID_COPY", _("NID copy")
    PHOTO = "PHOTO", _("Photo")
    TRAINING_CERT = "TRAINING_CERT", _("Training certificate")
    MEDICAL = "MEDICAL", _("Medical certificate")
    OTHER = "OTHER", _("Other")


class DocumentStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    VERIFIED = "VERIFIED", _("Verified")
    REJECTED = "REJECTED", _("Rejected")


class LicenceStatus(models.TextChoices):
    ACTIVE = "ACTIVE", _("Active")
    SUSPENDED = "SUSPENDED", _("Suspended")
    CANCELLED = "CANCELLED", _("Cancelled")
    EXPIRED = "EXPIRED", _("Expired")


class NidLimitKind(models.TextChoices):
    """X2.6: what a per-NID limit counts. The same codes go to the national hub."""

    ERICKSHAW = "ERICKSHAW", _("E-rickshaw registrations")
    DRIVING = "DRIVING", _("Driving licences")
    GARAGE = "GARAGE", _("Garage licences")
    CHARGING = "CHARGING", _("Charging station licences")
    MANUFACTURER = "MANUFACTURER", _("Manufacturer licences")


class LimitMode(models.TextChoices):
    BLOCK = "BLOCK", _("Refuse")
    WARN = "WARN", _("Warn")


class HubFailMode(models.TextChoices):
    """X2.6: what happens when the national hub cannot be reached (``HUB_FAIL_MODE``)."""

    ALLOW = "ALLOW", _("Allow with a warning")
    BLOCK = "BLOCK", _("Refuse")
