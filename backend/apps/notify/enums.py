"""Notification enums (DATABASE.md §13)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Channel(models.TextChoices):
    EMAIL = "EMAIL", _("Email")
    SMS = "SMS", _("SMS")
    IN_APP = "IN_APP", _("In-app")
    PUSH = "PUSH", _("Mobile push")  # stored PENDING_DEVICE until the app registers devices (W2.2)


class MessageStatus(models.TextChoices):
    QUEUED = "QUEUED", _("Queued")
    SENT = "SENT", _("Sent")
    FAILED = "FAILED", _("Failed")
    PENDING_DEVICE = "PENDING_DEVICE", _("Waiting for a device")  # PUSH, no provider yet


# fixed audience names; ZONE_ROLE:<role>, USER:<id> and PERMISSION:<code> take a suffix
AUDIENCES = (
    "APPLICANT",
    "OWNER",
    "NEW_OWNER",
    "VEHICLE_OWNER",  # X4.1: told about a case of their vehicle that somebody else pays
    "INVOLVED_DRIVER",  # X4.2: the driver identified in an accident
    "DRIVERS",
    "TASK_ASSIGNEES",
    "TASK_CLAIMANT",
    "ESCALATION_TARGET",
    "ESCALATION_SOURCE",
    "EVENT_ORGANISATION",  # the users of the organisation the event is about (W4.1)
    "ASSIGNED_OFFICERS",  # the officers put on the appointment the event is about (X3.3)
    "COMMITTEE_MEMBERS",  # the sitting members of the committee of the round (X3.4)
)
AUDIENCE_PREFIXES = ("ZONE_ROLE:", "ROLE:", "ORGANISATION:", "USER:", "PERMISSION:")
