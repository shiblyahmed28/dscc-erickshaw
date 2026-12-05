"""Notification API shapes. Templates and rules are validated on save: both languages present,
only the variables the event offers, only allowed template tags, known audiences and channels."""

from typing import Any

from rest_framework import serializers as s

from . import catalogue, rendering
from .enums import AUDIENCE_PREFIXES, AUDIENCES, Channel
from .models import EventRule, Message, SmsMessage, Template

#: what the SMS log shows instead of the text of a one-time code (X8.2)
OTP_HIDDEN = "OTP (hidden)"


def _problem(exc: rendering.TemplateProblem) -> s.ValidationError:
    return s.ValidationError({"code": exc.code, "detail": exc.detail})


class TemplateSerializer(s.ModelSerializer[Template]):
    class Meta:
        model = Template
        fields = [
            "id",
            "event_code",
            "channel",
            "subject_bn",
            "subject_en",
            "body_bn",
            "body_en",
            "is_active",
            "is_edited",
            "updated_at",
        ]
        read_only_fields = ["id", "is_edited", "updated_at"]

    def validate_event_code(self, value: str) -> str:
        if value not in catalogue.codes():
            raise s.ValidationError("Unknown event.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        merged = {**{f: getattr(self.instance, f, "") for f in self.Meta.fields}, **attrs}
        code = merged["event_code"]
        for lang in ("bn", "en"):
            if not str(merged.get(f"body_{lang}", "")).strip():
                raise s.ValidationError({f"body_{lang}": "Both languages are required."})
            needs_subject = merged["channel"] == Channel.EMAIL or (
                merged["channel"] == Channel.IN_APP and lang == "bn"
            )
            if needs_subject and not str(merged.get(f"subject_{lang}", "")).strip():
                raise s.ValidationError({f"subject_{lang}": "Both languages are required."})
        for field in ("subject_bn", "subject_en", "body_bn", "body_en"):
            try:
                rendering.validate(str(merged.get(field, "")), code)
            except rendering.TemplateProblem as exc:
                raise s.ValidationError({field: {"code": exc.code, "detail": exc.detail}}) from exc
        for lang in ("bn", "en"):
            sample = " ".join(
                rendering.render(
                    str(merged.get(f"subject_{lang}", "")), catalogue.sample_values(code), lang
                ).split()
            )
            if len(sample) > rendering.SUBJECT_MAX:
                raise s.ValidationError(
                    {f"subject_{lang}": "Subject is longer than 120 characters."}
                )
        return attrs

    def update(self, instance: Template, validated_data: dict[str, Any]) -> Template:
        """Mark the row as edited when the text changed (X8.2).

        The seed never overwrites an edited row, so an administrator's own words survive a
        re-run of ``seed_templates``.
        """
        changed = any(
            validated_data.get(field, getattr(instance, field)) != getattr(instance, field)
            for field in ("subject_bn", "subject_en", "body_bn", "body_en")
        )
        if changed:
            validated_data["is_edited"] = True
        return super().update(instance, validated_data)


class EventRuleSerializer(s.ModelSerializer[EventRule]):
    class Meta:
        model = EventRule
        fields = ["id", "event_code", "audience", "channels", "is_active", "updated_at"]
        read_only_fields = ["id", "updated_at"]

    def validate_event_code(self, value: str) -> str:
        if value not in catalogue.codes():
            raise s.ValidationError("Unknown event.")
        return value

    def validate_audience(self, value: str) -> str:
        if value not in AUDIENCES and not value.startswith(AUDIENCE_PREFIXES):
            raise s.ValidationError("Unknown audience.")
        if value.endswith(":"):
            raise s.ValidationError("The audience needs a value after the colon.")
        return value

    def validate_channels(self, value: list[str]) -> list[str]:
        if not value or any(c not in Channel.values for c in value):
            raise s.ValidationError("Choose one or more of EMAIL, SMS, IN_APP, PUSH.")
        return sorted(set(value))


class MessageSerializer(s.ModelSerializer[Message]):
    recipient_name = s.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id",
            "event_code",
            "channel",
            "to_address",
            "recipient_name",
            "language",
            "subject",
            "body",
            "status",
            "attempts",
            "next_attempt_at",
            "error",
            "sent_at",
            "read_at",
            "created_at",
        ]

    def get_recipient_name(self, obj: Message) -> str:
        if obj.recipient_user:
            return str(obj.recipient_user.full_name_en or obj.recipient_user.full_name_bn or "")
        return (
            str(obj.recipient_person.name_en or obj.recipient_person.name_bn)
            if obj.recipient_person
            else ""
        )


class InboxSerializer(s.ModelSerializer[Message]):
    class Meta:
        model = Message
        fields = ["id", "event_code", "subject", "body", "link", "created_at", "read_at"]


class SmsMessageSerializer(s.ModelSerializer[Message]):
    """One row of the SMS log (X8.2).

    The phone is shown **in full** (ADR-X01: no masking on the officer's screens). The text of a
    one-time code is never shown: the row says "OTP (hidden)" instead, so a code cannot be read
    off the screen of somebody who walks past it.
    """

    text = s.SerializerMethodField()
    is_otp = s.BooleanField(read_only=True)

    class Meta:
        model = SmsMessage
        fields = [
            "id",
            "event_code",
            "purpose",
            "to_number",
            "sender",
            "text",
            "is_otp",
            "status",
            "attempts",
            "provider_response",
            "error",
            "next_attempt_at",
            "sent_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_text(self, obj: SmsMessage) -> str:
        return OTP_HIDDEN if obj.is_otp else obj.text


class MatrixCellSerializer(s.Serializer[None]):
    event_code = s.CharField(max_length=60)
    audience = s.CharField(max_length=80)
    channels = s.ListField(child=s.ChoiceField(choices=Channel.choices), allow_empty=True)


class DeviceSerializer(s.Serializer[None]):
    platform = s.ChoiceField(choices=["ANDROID", "IOS", "WEB"])
    token = s.CharField(max_length=4096, write_only=True)
    name = s.CharField(max_length=80, required=False, allow_blank=True, default="")


class PreviewSerializer(s.Serializer[None]):
    event_code = s.CharField()
    channel = s.ChoiceField(choices=Channel.choices, default=Channel.EMAIL)
    lang = s.ChoiceField(choices=["bn", "en"], default="bn")
    subject = s.CharField(allow_blank=True, required=False, default="")
    body = s.CharField(allow_blank=True)
