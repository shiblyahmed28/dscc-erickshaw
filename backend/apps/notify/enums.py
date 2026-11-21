"""Notification enums (DATABASE.md §13)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Channel(models.TextChoices):
    EMAIL = "EMAIL", _("Email")
    SMS = "SMS", _("SMS")
    IN_APP = "IN_APP", _("In-app")


class MessageStatus(models.TextChoices):
    QUEUED = "QUEUED", _("Queued")
    SENT = "SENT", _("Sent")
    FAILED = "FAILED", _("Failed")


# fixed audience names; ZONE_ROLE:<role>, USER:<id> and PERMISSION:<code> take a suffix
AUDIENCES = (
    "APPLICANT",
    "OWNER",
    "NEW_OWNER",
    "DRIVERS",
    "TASK_ASSIGNEES",
    "TASK_CLAIMANT",
    "ESCALATION_TARGET",
    "ESCALATION_SOURCE",
)
AUDIENCE_PREFIXES = ("ZONE_ROLE:", "USER:", "PERMISSION:")
