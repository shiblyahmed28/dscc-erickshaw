"""The notification matrix (W2.2): rows are events, columns are recipient kinds, each cell is the
set of channels that recipient gets for that event. Stored as ``notify_event_rule`` rows (one per
event and audience) so the dispatcher needs no second source; this module only reads and writes
them for the admin page, with an audit row for every change."""

from typing import Any

from django.db import transaction

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.iam.models import Organisation, Role
from apps.iam.registry import PERMISSIONS

from . import registration
from .enums import AUDIENCE_PREFIXES, AUDIENCES, Channel, gets_sms
from .models import Event, EventRule, Template
from .sms_texts import SMS_TEXTS

# the recipient kinds every matrix shows, then the roles and organisations an admin added
FIXED_COLUMNS = ("APPLICANT", "OWNER", "NEW_OWNER", "DRIVERS")
COLUMN_NAMES = {
    "APPLICANT": ("আবেদনকারী", "Applicant"),
    "OWNER": ("মালিক", "Owner"),
    "NEW_OWNER": ("নতুন মালিক", "New owner"),
    "VEHICLE_OWNER": ("যানবাহনের মালিক (তথ্যের জন্য)", "Vehicle owner (for information)"),
    "INVOLVED_DRIVER": ("সংশ্লিষ্ট চালক", "Driver involved"),
    "DRIVERS": ("চালক", "Drivers"),
    "TASK_ASSIGNEES": ("কাজ পাওয়া কর্মকর্তা", "Task assignees"),
    "TASK_CLAIMANT": ("কাজ গ্রহণকারী", "Task claimant"),
    "ESCALATION_TARGET": ("ঊর্ধ্বতন (যার কাছে)", "Escalation target"),
    "ESCALATION_SOURCE": ("কর্মকর্তা (যার কাছ থেকে)", "Escalation source"),
    "ASSIGNED_OFFICERS": ("দায়িত্বপ্রাপ্ত কর্মকর্তা", "Assigned officers"),
    "COMMITTEE_MEMBERS": ("কমিটির সদস্য", "Committee members"),
    "ACCOUNT_HOLDER": ("অ্যাকাউন্টের মালিক", "Account holder"),
    "WATCH_DUTY": ("ডিউটি অফিসার (নজরদারি)", "Duty officers (watch list)"),
    "DIVISION_STAFF": ("পুলিশ বিভাগের কর্মকর্তা", "Officers of the police division"),
    "EVENT_ORGANISATION": ("সংশ্লিষ্ট প্রতিষ্ঠানের ব্যবহারকারী", "Users of the organisation concerned"),
    "EVENT_REQUESTER": ("যিনি অনুরোধ করেছেন", "The person who asked"),
    "TAG_ALERT": ("চিপ সতর্কতার প্রাপক রোল", "Roles that receive tag alerts"),
}
PERMISSION_NAMES = {p.code: (p.name_bn, p.name_en) for p in PERMISSIONS}


def is_valid_audience(value: str) -> bool:
    return (value in AUDIENCES or value.startswith(AUDIENCE_PREFIXES)) and not value.endswith(":")


def column_label(audience: str) -> dict[str, str]:
    if audience in COLUMN_NAMES:
        bn, en = COLUMN_NAMES[audience]
        return {"bn": bn, "en": en}
    kind, _, code = audience.partition(":")
    if kind in ("ROLE", "ZONE_ROLE"):
        role = Role.objects.filter(code=code).first()
        name = (role.name_bn, role.name_en) if role else (code, code)
        zone = (" (অঞ্চলের)", " (in the zone)") if kind == "ZONE_ROLE" else ("", "")
        return {"bn": f"{name[0]}{zone[0]}", "en": f"{name[1]}{zone[1]}"}
    if kind == "ORGANISATION":
        org = Organisation.objects.filter(code=code).first()
        return {
            "bn": org.name_bn if org else code,
            "en": org.name_en if org else code,
        }
    if kind == "PERMISSION":
        permission = PERMISSION_NAMES.get(code)
        if permission:
            return {
                "bn": f"অনুমতি আছে যাঁদের: {permission[0]}",
                "en": f"Everyone allowed to: {permission[1]}",
            }
    return {"bn": audience, "en": audience}


def build() -> dict[str, Any]:
    """Everything the page needs in one answer."""
    if Event.objects.filter(is_active=True).count() != len(registration.all_codes()):
        registration.sync_events()  # a new event arrived with a deploy: no seed run needed
    rules = list(EventRule.objects.all())
    columns = list(FIXED_COLUMNS)
    for rule in rules:
        if rule.audience not in columns:
            columns.append(rule.audience)
    templates = {(t.event_code, t.channel) for t in Template.objects.filter(is_active=True)}
    return {
        "channels": list(Channel.values),
        "events": [
            {
                "code": e.code,
                "module": e.module,
                "name_bn": e.name_bn,
                "name_en": e.name_en,
                "has_context": e.has_context,
            }
            for e in Event.objects.filter(is_active=True)
        ],
        "columns": [{"audience": c, "label": column_label(c)} for c in columns],
        "cells": {
            f"{r.event_code}|{r.audience}": {
                "channels": list(r.channels) if r.is_active else [],
                "rule_id": str(r.pk),
            }
            for r in rules
        },
        "templates": sorted(f"{code}|{channel}" for code, channel in templates),
        "add_options": {
            "roles": [
                {"code": r.code, "name_bn": r.name_bn, "name_en": r.name_en}
                for r in Role.objects.filter(is_active=True).order_by("code")
            ],
            "organisations": [
                {"code": o.code, "name_bn": o.name_bn, "name_en": o.name_en}
                for o in Organisation.objects.filter(is_active=True).order_by("code")
            ],
        },
    }


def _ensure_template(actor: Any, event: Event, channel: str) -> None:
    """A channel switched on needs text: copy the in-app (else email, else any) text of the event,
    or fall back to the event name. The admin then edits it on the templates page.

    For a text message the short English text of the event is used when there is one (X8.2): the
    e-mail body is far too long for a message, and the gateway charges by the character.
    """
    if Template.objects.filter(event_code=event.code, channel=channel).exists():
        return
    if channel == Channel.SMS:
        english = SMS_TEXTS.get(event.code)
        if english is not None:
            row = Template(
                event_code=event.code,
                channel=channel,
                subject_bn=english,
                subject_en=english,
                body_bn=english,
                body_en=english,
            )
            row.stamp(actor)
            row.save()
            audit.record(
                actor=actor,
                action=AuditAction.CREATE,
                entity="notify.template",
                entity_id=row.pk,
                after={"event_code": event.code, "channel": channel, "from": "matrix"},
            )
            return
    source = (
        Template.objects.filter(event_code=event.code, channel=Channel.IN_APP).first()
        or Template.objects.filter(event_code=event.code, channel=Channel.EMAIL).first()
        or Template.objects.filter(event_code=event.code).first()
    )
    short = channel in (Channel.SMS, Channel.PUSH)  # the subject carries the key facts: use it
    fields = (
        {
            "subject_bn": "" if short else source.subject_bn,
            "subject_en": "" if short else source.subject_en,
            "body_bn": f"{source.subject_bn}. {source.body_bn}" if short else source.body_bn,
            "body_en": f"{source.subject_en}. {source.body_en}" if short else source.body_en,
        }
        if source
        else {
            "subject_bn": event.name_bn,
            "subject_en": event.name_en,
            "body_bn": f"{event.name_bn}। {{{{ link }}}}",
            "body_en": f"{event.name_en}. {{{{ link }}}}",
        }
    )
    row = Template(event_code=event.code, channel=channel, **fields)
    row.stamp(actor)
    row.save()
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="notify.template",
        entity_id=row.pk,
        after={"event_code": event.code, "channel": channel, "from": "matrix"},
    )


@transaction.atomic
def set_cell(
    *, actor: Any, event_code: str, audience: str, channels: list[str], request: Any = None
) -> dict[str, Any]:
    """Set the channels of one cell. An empty list switches the rule off (the row stays)."""
    event = Event.objects.filter(code=event_code, is_active=True).first()
    if event is None or not event.has_context:
        raise BusinessRuleError.from_code("NOTIFY_EVENT_UNKNOWN")
    if not is_valid_audience(audience):
        raise BusinessRuleError.from_code("NOTIFY_AUDIENCE_UNKNOWN")
    if any(c not in Channel.values for c in channels):
        raise BusinessRuleError.from_code("validation")
    if Channel.SMS in channels and not gets_sms(audience):
        # a recipient who is told for information only is not texted (X8.2): a message on the phone
        # of a person who owes nothing is a nuisance.
        raise BusinessRuleError.from_code("validation")
    wanted = sorted(set(channels))
    rule = (
        EventRule.objects.select_for_update()
        .filter(event_code=event_code, audience=audience)
        .first()
    )
    before = (
        {"channels": list(rule.channels), "is_active": rule.is_active} if rule is not None else None
    )
    if rule is None:
        rule = EventRule(event_code=event_code, audience=audience)
    rule.channels = wanted
    rule.is_active = bool(wanted)
    rule.stamp(actor)
    rule.save()
    for channel in wanted:
        _ensure_template(actor, event, channel)
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE if before else AuditAction.CREATE,
        entity="notify.event_rule",
        entity_id=rule.pk,
        before=before,
        after={
            "event_code": event_code,
            "audience": audience,
            "channels": wanted,
            "is_active": rule.is_active,
        },
        request=request,
    )
    return {"rule_id": str(rule.pk), "channels": wanted}
