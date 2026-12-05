"""Notifications (P3.6): templates and event rules are data an admin edits; every message sent or
shown is a ``Message`` row, which is also the delivery log. Nothing here is ever deleted."""

from django.db import models
from django.db.models import Q
from django.db.models.functions import Now
from django.utils import timezone

from apps.core.models import BaseModel

from .enums import Channel, MessageStatus, SmsStatus


class Event(BaseModel):
    """One event that can notify (``notify_event``): registered from the code, never typed in.
    ``module`` is the part of the code before the dot; the names show in the matrix."""

    code = models.CharField(max_length=60, unique=True)
    module = models.CharField(max_length=40)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    has_context = models.BooleanField(default=True)  # False: internal event, no message text built
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["module", "code"]

    def __str__(self) -> str:
        return self.code


PLATFORMS = [("ANDROID", "Android"), ("IOS", "iOS"), ("WEB", "Web")]


class Device(BaseModel):
    """A phone or browser that can receive push messages (``notify_device``). The app registers it
    after sign-in; until there is a push provider nothing is sent to it (W2.2)."""

    user = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    platform = models.CharField(max_length=8, choices=PLATFORMS)
    token_hash = models.CharField(max_length=64)  # SHA-256 of the push token; the token is not kept
    label = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-last_seen_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "token_hash"], name="notify_device_unique")
        ]


class SmsOutbox(models.Model):
    """What the mock SMS provider "sent" (development and demos only): the dev outbox page."""

    to = models.CharField(max_length=20)
    sender = models.CharField(max_length=20)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"SMS to {self.to}"


class SmsMessage(models.Model):
    """One real text message and how it went (X8.2): the SMS outbox and the delivery log.

    Every SMS the system sends gets a row here before it is handed to the gateway, so a message
    that never arrives can be seen, retried and explained. The phone is kept **in full**
    (ADR-X01: staff see personal data unmasked on screens).

    A one-time code is marked ``is_otp``: the row keeps the text so a retry can go out, but the
    SMS log shows "OTP (hidden)" and never the code itself. The authoritative copy of the code is
    the hash in ``iam_otp``.
    """

    id = models.BigAutoField(primary_key=True)
    event = models.ForeignKey(
        "core.EventLog", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    event_code = models.CharField(max_length=60, db_index=True, blank=True)
    purpose = models.CharField(max_length=30, blank=True)  # OTP_SIGNUP, OTP_RESET, EVENT …
    channel = models.CharField(max_length=6, choices=Channel.choices, default=Channel.SMS)
    recipient_user = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    recipient_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    recipient_key = models.CharField(max_length=60, blank=True)  # "user:<id>" / "person:<id>"
    to_number = models.CharField(max_length=20)  # the phone, in full (ADR-X01)
    sender = models.CharField(max_length=20, blank=True)
    text = models.TextField(blank=True)  # empty for an OTP: the code is never stored
    is_otp = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=SmsStatus.choices, default=SmsStatus.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    provider_response = models.TextField(blank=True)  # what the gateway answered
    error = models.TextField(blank=True)
    next_attempt_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["status", "next_attempt_at"],
                condition=Q(status=SmsStatus.PENDING),
                name="notify_sms_due",
            ),
        ]

    def __str__(self) -> str:
        return f"SMS #{self.pk} → {self.to_number} ({self.status})"


class Template(BaseModel):
    """Bilingual subject and body (restricted template syntax) of one event on one channel."""

    event_code = models.CharField(max_length=60)
    channel = models.CharField(max_length=6, choices=Channel.choices)
    subject_bn = models.CharField(max_length=200, blank=True)
    subject_en = models.CharField(max_length=200, blank=True)
    body_bn = models.TextField()
    body_en = models.TextField()
    is_active = models.BooleanField(default=True)
    #: True once an administrator has changed the text. The seed then leaves the row alone, so a
    #: re-run never overwrites a word the administrator wrote (X8.2).
    is_edited = models.BooleanField(default=False)

    class Meta:
        ordering = ["event_code", "channel"]
        constraints = [
            models.UniqueConstraint(fields=["event_code", "channel"], name="notify_template_unique")
        ]

    def __str__(self) -> str:
        return f"{self.event_code}/{self.channel}"


class EventRule(BaseModel):
    """Who gets a notification for an event, on which channels."""

    event_code = models.CharField(max_length=60)
    audience = models.CharField(
        max_length=80
    )  # APPLICANT, ZONE_ROLE:verification_officer, PERMISSION:…
    channels = models.JSONField(default=list)  # subset of Channel values
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["event_code", "audience"]
        constraints = [
            models.UniqueConstraint(fields=["event_code", "audience"], name="notify_rule_unique")
        ]

    def __str__(self) -> str:
        return f"{self.event_code} → {self.audience}"


class Message(BaseModel):
    """One message to one recipient on one channel. UNIQUE(event, recipient, channel) makes a retry
    or a re-delivery of the same event harmless."""

    event = models.ForeignKey("core.EventLog", on_delete=models.PROTECT, related_name="+")
    event_code = models.CharField(max_length=60, db_index=True)
    recipient_user = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    recipient_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    recipient_key = models.CharField(max_length=60)  # "user:<id>" or "person:<id>"
    channel = models.CharField(max_length=6, choices=Channel.choices)
    to_address = models.CharField(max_length=254, blank=True)  # shown in full (ADR-X01)
    language = models.CharField(max_length=2, default="bn")
    subject = models.CharField(max_length=200, blank=True)
    body = models.TextField()
    link = models.CharField(max_length=300, blank=True)
    status = models.CharField(
        max_length=14, choices=MessageStatus.choices, default=MessageStatus.QUEUED
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now, db_default=Now())
    provider_ref = models.CharField(max_length=120, blank=True)
    error = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "recipient_key", "channel"], name="notify_message_dedup"
            )
        ]
        indexes = [
            models.Index(
                fields=["recipient_user", "-created_at"],
                condition=Q(channel="IN_APP"),
                name="notify_inbox",
            ),
            models.Index(
                fields=["next_attempt_at"],
                condition=Q(status="QUEUED"),
                name="notify_due",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.event_code} → {self.recipient_key} ({self.channel})"
