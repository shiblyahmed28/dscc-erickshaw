"""Compliance enums (DATABASE.md §8)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class CentreKind(models.TextChoices):
    DSCC = "DSCC", _("DSCC")
    PARTNER = "PARTNER", _("Partner")
    BUET = "BUET", _("BUET")


class InspectionKind(models.TextChoices):
    INITIAL = "INITIAL", _("Initial")
    ANNUAL = "ANNUAL", _("Annual")
    REINSPECTION = "REINSPECTION", _("Re-inspection")
    DEFECT_CHECK = "DEFECT_CHECK", _("Defect check")


class InspectionResultCode(models.TextChoices):
    PASS = "PASS", _("Pass")
    FAIL = "FAIL", _("Fail")


class CertStatus(models.TextChoices):
    PENDING_COUNTERSIGN = "PENDING_COUNTERSIGN", _("Waiting for countersignature")
    VALID = "VALID", _("Valid")
    EXPIRED = "EXPIRED", _("Expired")
    REVOKED = "REVOKED", _("Revoked")


# inspections linked to an application count for the approval gates
APPLICATION_KINDS = (
    InspectionKind.INITIAL,
    InspectionKind.ANNUAL,  # W6.3: the inspection of a fitness renewal
    InspectionKind.REINSPECTION,
)


class CycleStatus(models.TextChoices):
    UPCOMING = "UPCOMING", _("Upcoming")
    OPEN = "OPEN", _("Open")
    COMPLIANT = "COMPLIANT", _("Compliant")
    OVERDUE = "OVERDUE", _("Overdue")
    WAIVED = "WAIVED", _("Waived")
