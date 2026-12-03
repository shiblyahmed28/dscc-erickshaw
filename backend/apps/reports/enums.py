"""Reports builder enums (W11.1)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class DatasetKind(models.TextChoices):
    """A report dataset: a whitelisted set of columns run against a scoped queryset."""

    APPLICATIONS = "APPLICATIONS", _("Applications")
    PAYMENTS = "PAYMENTS", _("Payments")
    INVOICES_DUES = "INVOICES_DUES", _("Invoices & dues")
    FITNESS = "FITNESS", _("Fitness")
    BOOKINGS = "BOOKINGS", _("Inspection bookings")
    VEHICLES = "VEHICLES", _("Vehicles")
    OWNERS = "OWNERS", _("Owners")
    DRIVERS = "DRIVERS", _("Drivers")
    CHASSIS = "CHASSIS", _("Chassis")
    MODEL_LICENCES = "MODEL_LICENCES", _("Model licences and quota")
    CASES = "CASES", _("Enforcement cases")
    ACCIDENTS = "ACCIDENTS", _("Accidents")


class ExportFormat(models.TextChoices):
    XLSX = "XLSX", _("Excel (.xlsx)")
    CSV = "CSV", _("Comma-separated values")
    PDF = "PDF", _("PDF report")


class ExportStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    READY = "READY", _("Ready")
    FAILED = "FAILED", _("Failed")
