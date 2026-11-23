"""Geography enums (values UPPER_SNAKE, DATABASE.md §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class BoundarySource(models.TextChoices):
    OFFICIAL = "OFFICIAL", _("Official")
    OSM = "OSM", _("OpenStreetMap")
    DSCC_MAP_TRACED = "DSCC_MAP_TRACED", _("Traced from the DSCC zone map")
    SAMPLE = "SAMPLE", _("Sample")


class RouteStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    APPROVED = "APPROVED", _("Approved")
    SUSPENDED = "SUSPENDED", _("Suspended")


class RestrictedReason(models.TextChoices):
    NATIONAL_HIGHWAY = "NATIONAL_HIGHWAY", _("National highway")
    EXPRESSWAY = "EXPRESSWAY", _("Expressway")
    ELEVATED_EXPRESSWAY = "ELEVATED_EXPRESSWAY", _("Elevated expressway")
    BRT_CORRIDOR = "BRT_CORRIDOR", _("BRT corridor")
    MAIN_BUS_ROUTE = "MAIN_BUS_ROUTE", _("Main bus route")
    DECLARED = "DECLARED", _("Declared by the authority")


class SlowAreaKind(models.TextChoices):
    SCHOOL = "SCHOOL", _("School")
    HOSPITAL = "HOSPITAL", _("Hospital")
    WORSHIP = "WORSHIP", _("Place of worship")
    CROWDED = "CROWDED", _("Crowded area")


class GarageStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    APPROVED = "APPROVED", _("Approved")
    SUSPENDED = "SUSPENDED", _("Suspended")
    CLOSED = "CLOSED", _("Closed")


class WardAssignmentSource(models.TextChoices):
    """How a ward got its default colour zone (R-D2)."""

    MAP_JUDGEMENT = "MAP_JUDGEMENT", _("Judged from the DSCC zone map")
    CONFIRMED = "CONFIRMED", _("Confirmed by DSCC")
    MANUAL = "MANUAL", _("Set in master settings")


class AreaSource(models.TextChoices):
    """Where an area (mahalla) row came from (R1.2)."""

    MAP_EXTRACT = "MAP_EXTRACT", _("Extracted from the map")
    MANUAL = "MANUAL", _("Typed in master settings")
    IMPORT = "IMPORT", _("Imported from Excel/CSV")
    OFFICER_ADDED = "OFFICER_ADDED", _("Added by an officer")


class ImportBatchStatus(models.TextChoices):
    APPLIED = "APPLIED", _("Applied")
    ROLLED_BACK = "ROLLED_BACK", _("Rolled back")


class UnlistedStatus(models.TextChoices):
    PENDING = "PENDING", _("Waiting")
    ADDED = "ADDED", _("Added to the ward list")
    DISMISSED = "DISMISSED", _("Dismissed")
