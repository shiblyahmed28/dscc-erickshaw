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


class SmsStatus(models.TextChoices):
    """The state of one real SMS in the outbox (X8.2). The four failure states say *why* the
    message did not go out, so the operator knows whether to wait, to fix the number or to fix
    the gateway."""

    PENDING = "PENDING", _("Waiting to send")
    SENT = "SENT", _("Sent")
    FAILED = "FAILED", _("Failed")  # a temporary fault; it was tried again
    FAILED_PERMANENT = "FAILED_PERMANENT", _("Rejected")  # the gateway will never take it
    FAILED_PROVIDER = "FAILED_PROVIDER", _("Gateway refused")  # a wrong key, no credit left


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
    "ACCOUNT_HOLDER",  # the citizen account an officer changed (X9.3)
    "WATCH_DUTY",  # the duty officers of the area of a reader's watch hit (X13.5)
    "TAG_ALERT",  # the holders of the roles in TAG_ALERT_ROLES (a cloned, tampered or foreign tag)
)
AUDIENCE_PREFIXES = ("ZONE_ROLE:", "ROLE:", "ORGANISATION:", "USER:", "PERMISSION:")

# The audiences that are told **for information only**: they are not the one who has to act (the
# vehicle owner when somebody else pays the fine, X4.1). They get the e-mail as a record, but no
# text message: a message on the phone of a person who owes nothing is a nuisance at best and a
# privacy problem at worst (X8.2).
INFORMATION_ONLY_AUDIENCES = ("VEHICLE_OWNER",)


def gets_sms(audience: str) -> bool:
    """Whether this kind of recipient is told by text message (X8.2)."""
    return audience not in INFORMATION_ONLY_AUDIENCES
