"""The watch list: what a read means for the police (X13.4, ADR-X114).

Every stored read is judged by up to eight rules, each behind a Police setting (all on by default).
A hit becomes a ``WatchEvent``: repeats of the same rule on the same vehicle or tag inside the
dedupe window add to one event. **Only a person closes an event.** No later read, authenticated or
not, acknowledges, dismisses or downgrades one, and a read without proof never completes the
plate-and-body pair, so a copied EPC cannot clear a mismatch.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from math import asin, cos, radians, sin, sqrt
from typing import Any

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.core import audit, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.iam.enums import ScopeType
from apps.iam.selectors import effective_access

from .enums import (
    OPEN_WATCH_STATUSES,
    BoundType,
    ReaderKind,
    Reason,
    TagKind,
    TagStatus,
    WatchRule,
    WatchStatus,
)
from .models import Reader, ReaderRead, Tag, WatchEvent
from .verification import TagCheck

ENTITY = "tags.watch_event"
PAGE = "page.watch"
MANAGE = "watch.manage"
CLONE_LOOKBACK = timedelta(hours=24)
DEAD = (TagStatus.BLOCKED, TagStatus.RETIRED)


# ------------------------------------------------------------------ what a read points at


def registration_of(tag: Tag | None) -> Any:
    """The registration a plate or body tag stands for: a plate tag is bound to the registration,
    a body tag to the vehicle (whose live registration it is)."""
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration

    if tag is None or not tag.bound_id:
        return None
    if tag.bound_type == BoundType.PLATE:
        return (
            Registration.objects.select_related("vehicle", "op_zone")
            .filter(pk=tag.bound_id)
            .first()
        )
    if tag.bound_type == BoundType.BODY:
        return (
            Registration.objects.select_related("vehicle", "op_zone")
            .filter(vehicle_id=tag.bound_id, status__in=LIVE_REGISTRATION_STATUSES)
            .first()
        )
    return None


def _distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance (haversine)."""
    lat1, lon1, lat2, lon2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * asin(sqrt(h))


def _where(row: ReaderRead) -> tuple[float, float] | None:
    """Where a read happened: its own GPS fix (a handheld), else its reader's pin."""
    lat = row.latitude if row.latitude is not None else row.reader.latitude
    lon = row.longitude if row.longitude is not None else row.reader.longitude
    return (float(lat), float(lon)) if lat is not None and lon is not None else None


def _on(key: str) -> bool:
    return bool(settings_store.get_value(key))


# ------------------------------------------------------------------ the rules

Hit = tuple[str, dict[str, Any]]


def _tag_rules(row: ReaderRead, check: TagCheck) -> list[Hit]:
    reason = check.reason
    if reason == Reason.UNKNOWN_TAG:
        prefix = str(settings_store.get_value("READ_EPC_PREFIX") or "").upper()
        if row.epc.startswith(prefix) and (row.epc or row.tid):
            return [(WatchRule.TAG_UNKNOWN, {"epc": row.epc, "tid": row.tid})]
        return []
    if reason in (Reason.TAG_BLOCKED, Reason.TAG_RETIRED):
        return [(WatchRule.TAG_BLOCKED, {"reason": reason})]
    if reason in (Reason.BAD_TAM, Reason.TID_MISMATCH):
        return [(WatchRule.TAG_FAKE, {"reason": reason})]
    return []


def _registration_rules(row: ReaderRead, today: Any) -> list[Hit]:
    from apps.compliance.selectors import valid_certificate
    from apps.enforcement import blocks
    from apps.fleet.enums import RegistrationStatus

    reg = row.registration
    if reg is None:
        return []
    hits: list[Hit] = []
    if _on("READ_RULE_REGISTRATION") and (
        reg.status != RegistrationStatus.ACTIVE or reg.valid_until < today
    ):
        hits.append(
            (
                WatchRule.REG_NOT_LIVE,
                {"status": reg.status, "valid_until": reg.valid_until.isoformat()},
            )
        )
    if _on("READ_RULE_FITNESS") and valid_certificate(reg.vehicle, today) is None:
        hits.append((WatchRule.FITNESS_EXPIRED, {}))
    if _on("READ_RULE_FINES"):
        least = Decimal(str(settings_store.get_value("ENF_READ_ALERT_MIN_DUE")))
        due = Decimal("0")
        numbers: list[str] = []
        for case in blocks.unpaid_cases(vehicle=reg.vehicle).select_related("fine_invoice"):
            invoice = case.fine_invoice
            if invoice is not None:
                due += max(Decimal("0"), Decimal(invoice.total) - Decimal(invoice.paid_total))
                numbers.append(case.case_no)
        if numbers and due >= least:
            hits.append((WatchRule.FINES_DUE, {"due": str(due), "cases": numbers[:5]}))
    return hits


def _pair_rule(row: ReaderRead, reader: Reader) -> Hit | None:
    """A handheld read of a plate (or a body sticker): its partner must be read with it. A read
    without proof never completes the pair when the setting asks for proof."""
    tag = row.tag
    if (
        reader.kind != ReaderKind.HANDHELD
        or tag is None
        or tag.kind not in (TagKind.PLATE_UHF, TagKind.BODY_UHF)
        or row.registration is None
        or tag.status in DEAD
    ):
        return None
    vehicle_id = row.registration.vehicle_id
    wants_body = Tag.objects.filter(
        kind=TagKind.BODY_UHF, bound_type=BoundType.BODY, bound_id=vehicle_id
    ).exclude(status__in=DEAD)
    if not wants_body.exists():
        return None  # no body sticker was ever fitted: nothing to pair
    needs_proof = _on("READ_PAIR_NEEDS_PROOF")
    if needs_proof and not row.authenticated:
        return (WatchRule.MOVED_PLATE, {"missing": "proof", "kind": tag.kind})
    partner = TagKind.BODY_UHF if tag.kind == TagKind.PLATE_UHF else TagKind.PLATE_UHF
    window = timedelta(seconds=int(settings_store.get_value("READ_PAIR_WINDOW_SECONDS")))
    near = ReaderRead.objects.filter(
        reader=reader,
        tag__kind=partner,
        read_at__gte=row.read_at - window,
        read_at__lte=row.read_at + window,
    ).select_related("registration", "tag")
    if needs_proof:
        near = near.filter(authenticated=True)
    seen: set[Any] = set()
    for other in near:
        if other.tag is not None and other.tag.kind == TagKind.BODY_UHF:
            seen.add(other.tag.bound_id)  # a body tag is bound to its vehicle
        elif other.registration is not None:
            seen.add(other.registration.vehicle_id)
    if vehicle_id in seen:
        return None
    return (
        WatchRule.MOVED_PLATE,
        {"missing": "partner", "kind": tag.kind, "other_vehicle_seen": bool(seen)},
    )


def _clone_rule(row: ReaderRead) -> Hit | None:
    """The same tag in two places too far apart for the time between the two reads."""
    if row.tag is None:
        return None
    here = _where(row)
    if here is None:
        return None
    max_kmh = float(settings_store.get_value("READ_CLONE_MAX_SPEED_KMH"))
    min_km = float(Decimal(str(settings_store.get_value("READ_CLONE_MIN_KM"))))
    others = ReaderRead.objects.filter(tag=row.tag).exclude(pk=row.pk).select_related("reader")
    before = others.filter(
        read_at__lte=row.read_at, read_at__gte=row.read_at - CLONE_LOOKBACK
    ).order_by("-read_at")[:1]
    after = others.filter(
        read_at__gt=row.read_at, read_at__lte=row.read_at + CLONE_LOOKBACK
    ).order_by("read_at")[:1]
    for other in (*before, *after):
        there = _where(other)
        if there is None:
            continue
        km = _distance_km(here, there)
        if km < min_km:
            continue
        seconds = max(abs((row.read_at - other.read_at).total_seconds()), 1.0)
        kmh = km / (seconds / 3600)
        if kmh > max_kmh:
            return (
                WatchRule.CLONE_DISTANCE,
                {
                    "km": round(km, 2),
                    "minutes": round(seconds / 60, 1),
                    "kmh": round(kmh),
                    "other_reader": other.reader.code,
                },
            )
    return None


def evaluate(*, reader: Reader, rows: list[tuple[ReaderRead, TagCheck]], now: datetime) -> int:
    """Judge the stored reads of one request; returns how many watch events were touched."""
    today = timezone.localdate(now)
    touched = 0
    for row, check in rows:
        hits: list[Hit] = []
        if _on("READ_RULE_TAG"):
            hits += _tag_rules(row, check)
        hits += _registration_rules(row, today)
        if _on("READ_RULE_MOVED_PLATE") and (pair := _pair_rule(row, reader)):
            hits.append(pair)
        if _on("READ_RULE_CLONE") and (clone := _clone_rule(row)):
            hits.append(clone)
        for rule, detail in hits:
            raise_event(rule=rule, detail=detail, row=row, reader=reader)
            touched += 1
    return touched


# ------------------------------------------------------------------ events


def raise_event(
    *, rule: str, detail: dict[str, Any], row: ReaderRead, reader: Reader
) -> WatchEvent:
    """A new event, or one more read added to the open event of the same rule and subject."""
    window = timedelta(minutes=int(settings_store.get_value("WATCH_DEDUPE_MINUTES")))
    reg = row.registration
    subject = (
        Q(registration=reg)
        if reg is not None
        else Q(tag=row.tag)
        if row.tag is not None
        else Q(uid=row.tid or row.epc)
    )
    where = _where(row)
    with transaction.atomic():
        event = (
            WatchEvent.objects.select_for_update()
            .filter(subject, rule=rule, status__in=OPEN_WATCH_STATUSES)
            .filter(last_seen_at__gte=row.read_at - window)
            .order_by("-last_seen_at")
            .first()
        )
        if event is not None:
            event.read_count += 1
            event.last_seen_at = max(event.last_seen_at, row.read_at)
            event.authentic = event.authentic or row.authenticated
            event.save(update_fields=["read_count", "last_seen_at", "authentic", "updated_at"])
            return event
        event = WatchEvent.objects.create(
            rule=rule,
            registration=reg,
            tag=row.tag,
            uid=(row.tid or row.epc) if row.tag is None else "",
            reader=reader,
            zone=reg.op_zone if reg is not None else None,
            police_division=reader.police_division,
            latitude=Decimal(str(round(where[0], 6))) if where else None,
            longitude=Decimal(str(round(where[1], 6))) if where else None,
            first_seen_at=row.read_at,
            last_seen_at=row.read_at,
            authentic=row.authenticated,
            detail=detail,
        )
        audit.record(
            actor=None,
            action=AuditAction.CREATE,
            entity=ENTITY,
            entity_id=event.pk,
            after={
                "rule": rule,
                "reader": reader.code,
                "registration": str(reg.pk) if reg is not None else None,
            },
        )
        _announce(event, reader)
    return event


# the reason of an event in words, for a message (the screens hold the same words)
RULE_TEXT: dict[str, tuple[str, str]] = {
    WatchRule.TAG_UNKNOWN: ("রেজিস্ট্রিতে নেই এমন ট্যাগ", "Tag unknown to the registry"),
    WatchRule.TAG_BLOCKED: ("আটকানো ট্যাগ", "Blocked tag"),
    WatchRule.TAG_FAKE: ("ট্যাগ প্রমাণে ব্যর্থ", "Tag failed its proof"),
    WatchRule.REG_NOT_LIVE: ("নিবন্ধন কার্যকর নয়", "Registration not in force"),
    WatchRule.FITNESS_EXPIRED: ("ফিটনেসের মেয়াদ শেষ", "Fitness expired"),
    WatchRule.FINES_DUE: ("অপরিশোধিত জরিমানা", "Unpaid fines"),
    WatchRule.MOVED_PLATE: ("বডির ট্যাগ ছাড়া প্লেট", "Plate without its body tag"),
    WatchRule.CLONE_DISTANCE: ("একই ট্যাগ অসম্ভব দূরে", "Same tag too far apart"),
}


def _announce(event: WatchEvent, reader: Reader) -> None:
    """Tell the people who watch this area (``watch.hit``). Only a **new** event announces: a
    repeat of an open one is one more read, not one more message. The message carries the reason
    and the place, never a key, a NID or the reader's credential."""
    from apps.core import events

    sms_rules = settings_store.get_value("WATCH_SMS_RULES") or []
    events.emit(
        "watch.hit",
        payload={
            "event": str(event.pk),
            "rule": event.rule,
            "registration": str(event.registration_id) if event.registration_id else "",
            "uid": event.uid or (event.tag.uid if event.tag is not None else ""),
            "reader": reader.name,
            "zone": str(event.zone_id) if event.zone_id else "",
            "police_division": str(event.police_division_id) if event.police_division_id else "",
            "authentic": event.authentic,
            "sms": event.rule in {str(r) for r in sms_rules},
        },
        actor=None,
    )


# ------------------------------------------------------------------ who sees what


def scoped_events(user: Any) -> QuerySet[WatchEvent]:
    """The events inside the user's area: all of them, or those of their zones or police
    divisions. A user with no scope for the page sees none."""
    qs = WatchEvent.objects.select_related(
        "registration", "registration__vehicle", "tag", "reader", "zone", "police_division"
    )
    scopes = effective_access(user).scopes_for(PAGE)
    if not scopes:
        return qs.none()
    if any(s.type == ScopeType.ALL for s in scopes):
        return qs
    zones = [i for s in scopes if s.type == ScopeType.OP_ZONE for i in s.ids]
    divisions = [i for s in scopes if s.type == ScopeType.POLICE_DIVISION for i in s.ids]
    cond = Q(pk__in=[])
    if zones:
        cond |= Q(zone_id__in=zones)
    if divisions:
        cond |= Q(police_division_id__in=divisions)
    return qs.filter(cond)


# ------------------------------------------------------------------ what a person does


def _lock_open(event: WatchEvent) -> WatchEvent:
    locked = WatchEvent.objects.select_for_update().get(pk=event.pk)
    if locked.status not in OPEN_WATCH_STATUSES:
        raise BusinessRuleError.from_code("WATCH_NOT_OPEN")
    return locked


def _close(actor: Any, event: WatchEvent, status: str, note: str) -> WatchEvent:
    before = {"status": event.status}
    event.status = status
    event.acted_by = actor
    event.acted_at = timezone.now()
    event.note = note.strip()[:300]
    event.stamp(actor)
    event.save(update_fields=["status", "acted_by", "acted_at", "note", "updated_at", "updated_by"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity=ENTITY,
        entity_id=event.pk,
        before=before,
        after={"status": status, "note": event.note},
    )
    return event


def acknowledge(*, actor: Any, event: WatchEvent, note: str = "") -> WatchEvent:
    with transaction.atomic():
        event = _lock_open(event)
        if event.status == WatchStatus.ACKNOWLEDGED:
            raise BusinessRuleError.from_code("WATCH_NOT_OPEN")
        return _close(actor, event, WatchStatus.ACKNOWLEDGED, note)


def dismiss(*, actor: Any, event: WatchEvent, note: str) -> WatchEvent:
    if not note.strip():
        raise BusinessRuleError.from_code("WATCH_NOTE_REQUIRED")
    with transaction.atomic():
        return _close(actor, _lock_open(event), WatchStatus.DISMISSED, note)


def open_case(*, actor: Any, event: WatchEvent, note: str = "") -> dict[str, Any]:
    """Mark the event as taken to a case and give the officer what the existing filing page needs.
    The case itself is filed there, with the filing officer's own rights and area."""
    if event.registration_id is None:
        raise BusinessRuleError.from_code("WATCH_NO_VEHICLE")
    with transaction.atomic():
        event = _lock_open(event)
        _close(actor, event, WatchStatus.CASE_OPENED, note)
    reg = event.registration
    if reg is None:  # checked above; for the type checker
        raise BusinessRuleError.from_code("WATCH_NO_VEHICLE")
    return {
        "subject_type": "VEHICLE",
        "subject_id": str(reg.vehicle_id),
        "place": event.reader.name,
        "police_division": str(event.police_division_id) if event.police_division_id else None,
    }
