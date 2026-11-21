"""Operations enums (DATABASE.md §13)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class ScanSource(models.TextChoices):
    FIELD_APP = "FIELD_APP", _("Field app")
    CHECKPOINT = "CHECKPOINT", _("Checkpoint")
    DEMO = "DEMO", _("Demo")


class ScanResult(models.TextChoices):
    OK = "OK", _("Eligible, in zone")
    NOT_ELIGIBLE = "NOT_ELIGIBLE", _("Not legally eligible")
    OUT_OF_ZONE = "OUT_OF_ZONE", _("Outside the authorised zone")
    REVOKED_QR = "REVOKED_QR", _("Revoked QR code")
    UNKNOWN_QR = "UNKNOWN_QR", _("Unknown QR code")
