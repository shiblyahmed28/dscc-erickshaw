"""X16: the chassis protections DSCC may switch on and off (ADR-X118).

This is the **only** module that reads the ``CHASSIS_PROTECT_*`` and ``CHASSIS_ALLOW_UNKNOWN``
settings. Every check that used to be always on asks ``chassis_policy.active()``. A submit, a
claim or an inspection pins the policy with ``pinned()`` so a setting changed half-way through
cannot mix two policies in one operation.

Never switchable, whatever the settings say (they are not read here, so they cannot be turned off):
a chassis or motor number is unique across every vehicle ever recorded; a registered (USED)
chassis is never picked, claimed or released again; a frozen chassis stays frozen until an officer
unfreezes it (a switch stops *new* freezes only); a rejected or disapproved chassis is never
selectable; a chassis reserved by another open application is not selectable by a second one; and
every chassis action is audited."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from django.utils import timezone

from apps.core import audit, events, settings_services, settings_store
from apps.core.enums import AuditAction

# policy field → (setting key, bn label, en label)
SWITCHES: dict[str, tuple[str, str, str]] = {
    "sale_code": ("CHASSIS_PROTECT_SALE_CODE", "বিক্রয় কোড", "The sale code"),
    "freeze_on_failed_attempts": (
        "CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS",
        "ভুল কোডে চেসিস স্থগিত",
        "Freezing after wrong sale codes",
    ),
    "freeze_on_duplicate": (
        "CHASSIS_PROTECT_FREEZE_ON_DUPLICATE",
        "সদৃশ নম্বরে চেসিস স্থগিত",
        "Freezing on a duplicate number",
    ),
    "quota": ("CHASSIS_PROTECT_QUOTA", "মডেল লাইসেন্সের কোটা", "The model licence quota"),
    "components": (
        "CHASSIS_PROTECT_COMPONENTS",
        "যন্ত্রাংশের নম্বর ও প্লেটের ছবি",
        "Component serials and the plate photo",
    ),
    "manufacturer_licence": (
        "CHASSIS_PROTECT_MANUFACTURER_LICENCE",
        "প্রস্তুতকারকের লাইসেন্স",
        "The manufacturer's licence",
    ),
    "inspection_serials": (
        "CHASSIS_PROTECT_INSPECTION_SERIALS",
        "পরিদর্শনে যন্ত্রাংশের নম্বর মেলানো",
        "Part numbers matched at inspection",
    ),
    "chip": ("CHASSIS_PROTECT_CHIP", "চেসিস চিপ পরীক্ষা", "The chassis chip check"),
}
ALLOW_UNKNOWN_KEY = "CHASSIS_ALLOW_UNKNOWN"
PROTECTION_KEYS: tuple[str, ...] = tuple(key for key, _bn, _en in SWITCHES.values())
WATCHED_KEYS = frozenset({*PROTECTION_KEYS, ALLOW_UNKNOWN_KEY})


@dataclass(frozen=True)
class Policy:
    sale_code: bool = True
    freeze_on_failed_attempts: bool = True
    freeze_on_duplicate: bool = True
    quota: bool = True
    components: bool = True
    manufacturer_licence: bool = True
    inspection_serials: bool = True
    chip: bool = True
    allow_unknown: bool = False

    @property
    def freezes_failed_attempts(self) -> bool:
        """Wrong codes freeze only while there is a sale code to get wrong."""
        return self.sale_code and self.freeze_on_failed_attempts

    @property
    def switched_off(self) -> list[str]:
        """The setting keys of every protection that is off (the unknown-chassis setting is not a
        protection)."""
        return [key for name, (key, _bn, _en) in SWITCHES.items() if not getattr(self, name)]

    @property
    def nothing_protected(self) -> bool:
        return not any(getattr(self, name) for name in SWITCHES)


_pinned: ContextVar[Policy | None] = ContextVar("chassis_policy", default=None)


def read() -> Policy:
    """The policy in the settings now (a fresh read)."""
    values: dict[str, Any] = {
        name: bool(settings_store.get_value(key)) for name, (key, _bn, _en) in SWITCHES.items()
    }
    values["allow_unknown"] = bool(settings_store.get_value(ALLOW_UNKNOWN_KEY))
    return Policy(**values)


def active() -> Policy:
    """The pinned policy of this operation, or a fresh read."""
    return _pinned.get() or read()


@contextmanager
def pinned() -> Iterator[Policy]:
    """Read the policy once and use that reading to the end of the block (a submit, a claim)."""
    current = _pinned.get()
    if current is not None:  # nested: the outer reading stands
        yield current
        return
    policy = read()
    token = _pinned.set(policy)
    try:
        yield policy
    finally:
        _pinned.reset(token)


def labels(keys: list[str]) -> list[dict[str, str]]:
    names = {key: (bn, en) for key, bn, en in SWITCHES.values()}
    return [{"key": key, "bn": names[key][0], "en": names[key][1]} for key in keys if key in names]


def banner() -> dict[str, Any] | None:
    """The yellow banner: which protections are off now (None when all are on)."""
    off = read().switched_off
    return {"off": labels(off)} if off else None


def announce_change(
    *, actor: Any, key: str, before: Any, after: Any, starts: date | None = None
) -> None:
    """A switch changed: tell the super admins and the chassis officers (after the commit)."""
    from django.db import transaction

    now = read()
    payload = {
        "key": key,
        "before": bool(before),
        "after": bool(after),
        "off": now.switched_off,
        "allow_unknown": now.allow_unknown,
        **({"starts": starts.isoformat()} if starts else {}),
    }
    transaction.on_commit(
        lambda: events.emit("chassis.protection_changed", payload=payload, actor=actor)
    )


def announce_started(today: date | None = None) -> list[str]:
    """Nightly: a switch change that was given a later date starts today, so it is announced today
    (a change made for the same day was announced when it was made). Announced once."""
    from apps.core.models import EventLog

    day = today or timezone.localdate()
    told: list[str] = []
    for key in sorted(WATCHED_KEYS):
        now_row = settings_store.row(key, day)
        if now_row is None or now_row.effective_from != day:
            continue
        if timezone.localdate(now_row.created_at) >= day:  # made today: already announced
            continue
        before = settings_store.get_value(key, day - timedelta(days=1))
        if bool(before) == bool(now_row.value):
            continue
        mark = {"key": key, "starts": day.isoformat()}
        if EventLog.objects.filter(
            code="chassis.protection_changed", payload__contains=mark
        ).exists():
            continue
        announce_change(
            actor=now_row.updated_by, key=key, before=before, after=now_row.value, starts=day
        )
        told.append(key)
    return told


def turn_all_off(*, actor: Any, reason: str = "", request: Any = None) -> list[str]:
    """Untick every protection in one transaction (one audit row, one notification). Returns the
    keys that were on and are now off. Nothing is "turned on" here: the administrator ticks what
    they want."""
    from django.db import transaction

    changed: list[str] = []
    with transaction.atomic():
        for key in PROTECTION_KEYS:
            if settings_store.get_value(key):
                settings_services.change_setting(
                    actor=actor,
                    key=key,
                    value=False,
                    reason=reason or "Turn all protection off",
                    announce=False,
                )
                changed.append(key)
        if changed:
            audit.record(
                actor=actor,
                action=AuditAction.CONFIG_CHANGE,
                entity="core.setting",
                entity_id="CHASSIS_PROTECT_ALL",
                before={"on": changed},
                after={"on": []},
                request=request,
            )
            announce_change(actor=actor, key="ALL", before=True, after=False)
    return changed


__all__ = [
    "ALLOW_UNKNOWN_KEY",
    "PROTECTION_KEYS",
    "SWITCHES",
    "WATCHED_KEYS",
    "Policy",
    "active",
    "announce_change",
    "announce_started",
    "banner",
    "labels",
    "pinned",
    "read",
    "turn_all_off",
]
