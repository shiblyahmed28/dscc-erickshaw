"""Choices of the shared licence record (X3.1, REVISION_X §7)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class LicenceKind(models.TextChoices):
    MANUFACTURER = "MANUFACTURER", _("Manufacturer licence")
    MODEL = "MODEL", _("Model approval")
    LEARNER = "LEARNER", _("Learner permit")
    DRIVING = "DRIVING", _("Driving licence")
    GARAGE = "GARAGE", _("Garage licence")
    CHARGING = "CHARGING", _("Charging point licence")


# kinds whose holder is an organisation (the manufacturer company); the others are held by a person
ORGANISATION_KINDS = (LicenceKind.MANUFACTURER, LicenceKind.MODEL)


class LicenceStatus(models.TextChoices):
    ACTIVE = "ACTIVE", _("Active")
    EXPIRED = "EXPIRED", _("Expired")
    SUSPENDED = "SUSPENDED", _("Suspended")
    CANCELLED = "CANCELLED", _("Cancelled")
    CLOSED = "CLOSED", _("Closed")


# a licence in one of these states still "holds" its subject (one per subject and kind)
HOLDING_STATUSES = (LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED)
# end states: nothing moves a licence out of them
FINAL_STATUSES = (LicenceStatus.CANCELLED, LicenceStatus.CLOSED)


class LicenceEventType(models.TextChoices):
    ISSUED = "ISSUED", _("Issued")
    ADOPTED = "ADOPTED", _("Recorded from earlier data")
    RENEWED = "RENEWED", _("Validity changed")
    SUSPENDED = "SUSPENDED", _("Suspended")
    REINSTATED = "REINSTATED", _("Reinstated")
    CANCELLED = "CANCELLED", _("Cancelled")
    EXPIRED = "EXPIRED", _("Expired")
    CLOSED = "CLOSED", _("Closed")
    QUOTA_USED = "QUOTA_USED", _("Quota used")
    REMINDED = "REMINDED", _("Expiry reminder sent")
    PDF_MADE = "PDF_MADE", _("PDF made")
