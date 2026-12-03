"""Core enums (values UPPER_SNAKE, DATABASE.md §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class FilePurpose(models.TextChoices):
    PERSON_DOC = "PERSON_DOC", _("Person document")
    APPLICATION_DOC = "APPLICATION_DOC", _("Application document")
    VEHICLE_PHOTO = "VEHICLE_PHOTO", _("Vehicle photo")
    GARAGE_PHOTO = "GARAGE_PHOTO", _("Garage photo")
    EVIDENCE = "EVIDENCE", _("Evidence")
    STAFF_PHOTO = "STAFF_PHOTO", _("Staff photo")
    STAFF_SIGNATURE = "STAFF_SIGNATURE", _("Staff signature")
    GENERATED_PDF = "GENERATED_PDF", _("Generated PDF")
    IMPORT = "IMPORT", _("Import file")
    REPORT_EXPORT = "REPORT_EXPORT", _("Report export")
    CHECKLIST_PHOTO = "CHECKLIST_PHOTO", _("Checklist photo")  # X3.3
    COMMITTEE_FILE = "COMMITTEE_FILE", _("Committee file")  # X3.4: minutes attachments
    SPEEDOMETER_CERT = "SPEEDOMETER_CERT", _("Speedometer certificate")  # X5.1
    OTHER = "OTHER", _("Other")


class AuditAction(models.TextChoices):
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    RETURN = "RETURN"
    ESCALATE = "ESCALATE"
    SUBMIT = "SUBMIT"
    ISSUE = "ISSUE"
    CANCEL = "CANCEL"
    SUSPEND = "SUSPEND"
    REINSTATE = "REINSTATE"
    PAYMENT = "PAYMENT"
    REFUND = "REFUND"
    VIEW_SENSITIVE = "VIEW_SENSITIVE"
    EXPORT = "EXPORT"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    CONFIG_CHANGE = "CONFIG_CHANGE"
    IMPORT = "IMPORT"


class ActorType(models.TextChoices):
    USER = "USER", _("User")
    CITIZEN = "CITIZEN", _("Citizen")
    SYSTEM = "SYSTEM", _("System")
