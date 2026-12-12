"""Fleet enums (values UPPER_SNAKE, DATABASE.md §7 and §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class ManufacturerStatus(models.TextChoices):
    ACTIVE = "ACTIVE", _("Active")
    SUSPENDED = "SUSPENDED", _("Suspended")


class ModelStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending DSCC approval")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
    WITHDRAWN = "WITHDRAWN", _("Withdrawn")


class VehicleStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    REGISTERED = "REGISTERED", _("Registered")
    SUSPENDED = "SUSPENDED", _("Suspended")
    CANCELLED = "CANCELLED", _("Cancelled")
    END_OF_LIFE = "END_OF_LIFE", _("End of life")


class PhotoView(models.TextChoices):
    FRONT = "FRONT", _("Front")
    BACK = "BACK", _("Back")
    LEFT = "LEFT", _("Left")
    RIGHT = "RIGHT", _("Right")
    CHASSIS_NO = "CHASSIS_NO", _("Chassis number")
    MOTOR_NO = "MOTOR_NO", _("Motor number")


class AcquiredBy(models.TextChoices):
    NEW = "NEW", _("New")
    TRANSFER = "TRANSFER", _("Transfer")
    INHERITANCE = "INHERITANCE", _("Inheritance")
    MIGRATION = "MIGRATION", _("Migration of an existing vehicle")


class Shift(models.TextChoices):
    DAY = "DAY", _("Day")
    NIGHT = "NIGHT", _("Night")
    FULL = "FULL", _("Full day")


class RegistrationStatus(models.TextChoices):
    ACTIVE = "ACTIVE", _("Active")
    SUSPENDED = "SUSPENDED", _("Suspended")
    CANCELLED = "CANCELLED", _("Cancelled")
    EXPIRED = "EXPIRED", _("Expired")


# a vehicle has at most one registration in these states (partial unique index)
LIVE_REGISTRATION_STATUSES = (RegistrationStatus.ACTIVE, RegistrationStatus.SUSPENDED)


class QrTargetType(models.TextChoices):
    VEHICLE = "VEHICLE", _("Vehicle (plate)")
    OWNER = "OWNER", _("Owner (card)")
    LICENCE = "LICENCE", _("Licence")  # X3.1: any licence of the licensing app


class ChassisStatus(models.TextChoices):
    AVAILABLE = "AVAILABLE", _("Available")
    RESERVED = "RESERVED", _("Reserved by an application")
    USED = "USED", _("Used by a vehicle")
    BLOCKED = "BLOCKED", _("Blocked")


class BatteryType(models.TextChoices):
    LEAD_ACID = "LEAD_ACID", _("Lead-acid")
    LITHIUM_ION = "LITHIUM_ION", _("Lithium-ion")
    LIFEPO4 = "LIFEPO4", _("LiFePO4")
    OTHER = "OTHER", _("Other")


class ChassisPhotoView(models.TextChoices):
    FRONT = "FRONT", _("Front")
    BACK = "BACK", _("Back")
    LEFT = "LEFT", _("Left")
    RIGHT = "RIGHT", _("Right")
    CHASSIS_PLATE = "CHASSIS_PLATE", _("Chassis plate")
    OTHER = "OTHER", _("Other")


class ChassisBatchStatus(models.TextChoices):
    APPLIED = "APPLIED", _("Applied")
    ROLLED_BACK = "ROLLED_BACK", _("Rolled back")


class ChassisApproval(models.TextChoices):
    """Where a manufacturer's chassis stands before it can be picked in Form-1 (W4.1, W4.2).
    Records DSCC staff add themselves are APPROVED at once."""

    DRAFT = "DRAFT", _("Draft")
    SUBMITTED = "SUBMITTED", _("Submitted")
    VERIFIED = "VERIFIED", _("Verified")
    RETURNED = "RETURNED", _("Returned")
    REJECTED = "REJECTED", _("Rejected")
    APPROVED = "APPROVED", _("Approved")


class SubmissionStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    SUBMITTED = "SUBMITTED", _("Submitted")


class ChassisSource(models.TextChoices):
    MASTER = "MASTER", _("From the DSCC chassis master")
    MANUAL = "MANUAL", _("Entered manually")


class FreezeReason(models.TextChoices):
    """Why a chassis is frozen (X5.4). A frozen chassis moves nowhere until an officer unfreezes
    it."""

    FAILED_ATTEMPTS = "FAILED_ATTEMPTS", _("Repeated failed checks")
    DUPLICATE_SERIAL = "DUPLICATE_SERIAL", _("Duplicate chassis or motor number")
    CHIP_MISMATCH = "CHIP_MISMATCH", _("Chassis chip does not match (X13.2)")


class SaleMethod(models.TextChoices):
    CODE = "CODE", _("One-time sale code")
    NID = "NID", _("Buyer's NID")


class DocumentPrintType(models.TextChoices):
    PLATE = "PLATE", _("Licence plate")
    CARD = "CARD", _("Registration card")


class HandoverStatus(models.TextChoices):
    STARTED = "STARTED", _("Code sent")
    DELIVERED = "DELIVERED", _("Delivered")
    CANCELLED = "CANCELLED", _("Cancelled")


class HandoverItem(models.TextChoices):
    """What the owner receives at the desk (W7.2); anything else is written as ``others``."""

    PLATE = "PLATE", _("Licence plate")
    CARD = "CARD", _("Registration card")
    BLUE_BOOK = "BLUE_BOOK", _("Blue Book")
