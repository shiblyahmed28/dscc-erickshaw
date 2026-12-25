"""Per-NID limits for every licence kind, across city corporations (X2.6, ADR-X29).

``NidLimitService.check(person, kind)`` reads; ``.reserve(...)`` locks the person row first, inside
the caller's transaction, so two parallel applications of one NID cannot both pass the limit (the
caller writes its application in the same transaction). The count of a kind is

* the **local** count: a counter each app registers for its kind (e-rickshaws: workflow, live
  registrations + open NEW/REGULARISE applications, X1.1 allowlist; driving licences: active
  licences; garages: active garages the person owns; charging and manufacturer licences: X5/X7
  register theirs), plus
* the **other cities'** counts from the national hub (``integrations.intercc``), asked by the
  national NID hash.

The limit and mode come from the regulatory rule ``MAX_REG_PER_NID`` (e-rickshaws) or the settings
``NID_LIMIT_<KIND>`` / ``NID_LIMIT_<KIND>_MODE`` (group ``nid_limits``), read when the check runs.
When the hub cannot be answered ``HUB_FAIL_MODE`` decides: ALLOW goes on with ``hub_warning`` (the
application gets the ``HUB_UNAVAILABLE`` flag), BLOCK refuses.

``report_later(person)`` sends this city's local counts to the hub after the transaction commits
(Celery task with retry); only the national hash, the kind, the count and the city code go out.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from apps.core import city, pii, rules, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair

from .enums import HubFailMode, LimitMode, NidLimitKind
from .models import Person

logger = logging.getLogger(__name__)
_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_HUB_DOWN_KEY = "hub:down"  # set for HUB_DOWN_SECONDS after a failed call

# (person, *, exclude_application, registered_only, on) -> {part: count}. A part whose name starts
# with "declared" is the person's own statement about other cities: counted, never reported.
Counter = Callable[..., dict[str, int]]
_counters: dict[str, Counter] = {}

KIND_NAMES: dict[str, tuple[str, str]] = {
    NidLimitKind.ERICKSHAW: ("ই-রিকশা নিবন্ধন", "e-rickshaw registrations"),
    NidLimitKind.DRIVING: ("ড্রাইভিং লাইসেন্স", "driving licences"),
    NidLimitKind.GARAGE: ("গ্যারেজ লাইসেন্স", "garage licences"),
    NidLimitKind.CHARGING: ("চার্জিং স্টেশন লাইসেন্স", "charging station licences"),
    NidLimitKind.MANUFACTURER: ("প্রস্তুতকারক লাইসেন্স", "manufacturer licences"),
}


def register_counter(kind: str, counter: Counter) -> None:
    """An app that owns a kind registers how to count it locally (in its ``AppConfig.ready``)."""
    if kind not in NidLimitKind.values:
        raise ValueError(f"unknown NID limit kind {kind}")
    _counters[kind] = counter


# X3.2: further parts of a kind's count, from apps above this one (open licence applications,
# active licence records); each returns {part: count} and is added to the main counter's parts
_extra_parts: dict[str, list[Counter]] = {}


def register_part(kind: str, counter: Counter) -> None:
    """Another app adds a part to a kind's local count (in its ``AppConfig.ready``)."""
    if kind not in NidLimitKind.values:
        raise ValueError(f"unknown NID limit kind {kind}")
    parts = _extra_parts.setdefault(kind, [])
    if counter not in parts:
        parts.append(counter)


def _local(person: Person, kind: str, **kw: Any) -> dict[str, int]:
    counter = _counters.get(kind)
    out = dict(counter(person, **kw)) if counter is not None else {}
    for extra in _extra_parts.get(kind, []):
        for part, n in extra(person, **kw).items():
            out[part] = out.get(part, 0) + n
    return out


def counted_kinds() -> list[str]:
    return [k for k in NidLimitKind.values if k in _counters or k in _extra_parts]


@dataclass(frozen=True)
class LimitResult:
    kind: str
    count: int
    limit: int
    mode: str  # BLOCK | WARN
    breakdown: dict[str, int] = field(default_factory=dict)  # local parts + "other_cc"
    cities: dict[str, int] = field(default_factory=dict)  # other cities' counts of this kind
    hub_ok: bool = True
    hub_fail_mode: str = HubFailMode.ALLOW

    @property
    def exceeds(self) -> bool:
        """One more would pass the limit."""
        return self.count + 1 > self.limit

    @property
    def hub_blocks(self) -> bool:
        return not self.hub_ok and self.hub_fail_mode == HubFailMode.BLOCK

    @property
    def hub_warning(self) -> bool:
        return not self.hub_ok and self.hub_fail_mode != HubFailMode.BLOCK

    @property
    def blocks(self) -> bool:
        return (self.exceeds and self.mode == LimitMode.BLOCK) or self.hub_blocks

    @property
    def warns(self) -> bool:
        return self.exceeds and self.mode != LimitMode.BLOCK

    def as_dict(self) -> dict[str, Any]:
        """What an officer screen shows (never sent to a citizen)."""
        return {
            "kind": self.kind,
            "count": self.count,
            "limit": self.limit,
            "mode": self.mode,
            "exceeds": self.exceeds,
            "breakdown": dict(self.breakdown),
            "cities": dict(self.cities),
            "hub_ok": self.hub_ok,
            "hub_warning": self.hub_warning,
        }

    def cities_text(self) -> tuple[str, str]:
        """ " (অন্য সিটি কর্পোরেশন: DNCC ২)" / " (other city corporations: DNCC 2)" for an
        officer's message; empty when no other city holds any."""
        if not self.cities:
            return "", ""
        bn = ", ".join(f"{c} {str(n).translate(_BN_DIGITS)}" for c, n in self.cities.items())
        en = ", ".join(f"{c} {n}" for c, n in self.cities.items())
        return f" (অন্য সিটি কর্পোরেশন: {bn})", f" (other city corporations: {en})"

    def refusal(self, *, citizen: bool = False) -> BusinessRuleError:
        """The error for a blocked check: the neutral text for a citizen (rule 19), the counts per
        part and per city for an officer."""
        if citizen:
            return neutral_refusal()
        if self.hub_blocks:
            return BusinessRuleError.from_code("NID_HUB_UNAVAILABLE")
        data = {"breakdown": dict(self.breakdown), "cities": dict(self.cities), "kind": self.kind}
        if self.kind == NidLimitKind.ERICKSHAW:
            err = BusinessRuleError.from_code(
                "NID_LIMIT_EXCEEDED", count=self.count, limit=self.limit, data=data
            )
        else:
            bn, en = KIND_NAMES[self.kind]
            err = BusinessRuleError.from_code(
                "NID_KIND_LIMIT_EXCEEDED",
                count=self.count,
                limit=self.limit,
                kind_bn=bn,
                kind_en=en,
                data=data,
            )
        extra_bn, extra_en = self.cities_text()  # the officer sees the counts per city (X2.6)
        return BusinessRuleError(
            err.code, err.message_bn + extra_bn, err.message_en + extra_en, data=data
        )


def neutral_refusal() -> BusinessRuleError:
    """The one refusal a citizen sees (rule 19): text from the DSCC settings, never data."""
    bn, en = message_pair("CITIZEN_NEUTRAL_REFUSAL")
    return BusinessRuleError(
        "CITIZEN_NEUTRAL_REFUSAL",
        str(settings_store.get_value("CITIZEN_NEUTRAL_REFUSAL_TEXT_BN") or bn),
        str(settings_store.get_value("CITIZEN_NEUTRAL_REFUSAL_TEXT_EN") or en),
    )


def limit_of(kind: str, on: date | None = None) -> tuple[int, str]:
    """(limit, mode) of a kind, read now."""
    if kind == NidLimitKind.ERICKSHAW:
        rule = rules.nid_limit(on)
        return rule.limit, rule.mode
    limit = int(settings_store.get_value(f"NID_LIMIT_{kind}", on))
    mode = str(settings_store.get_value(f"NID_LIMIT_{kind}_MODE", on))
    return limit, mode


def _fail_mode() -> str:
    mode = str(getattr(settings, "HUB_FAIL_MODE", HubFailMode.ALLOW)).upper()
    return mode if mode in HubFailMode.values else HubFailMode.ALLOW


def national_hash(person: Person) -> str:
    """The person's hash at the national hub; "" without a stored NID."""
    nid = pii.plain_nid(person)
    return pii.national_nid_hash(nid) if nid else ""


def other_cities(person: Person) -> tuple[dict[str, dict[str, int]], bool]:
    """Other cities' counts per kind for this person, and whether the hub answered."""
    from integrations.intercc import HubUnavailable, get_registry

    if not person.has_nid:
        return {}, True
    try:
        digest = national_hash(person)
    except ImproperlyConfigured:
        if not settings.HUB_ENABLED:
            return {}, True  # no pepper and no hub: nothing to ask (a development setup)
        logger.warning("national hub: NATIONAL_NID_PEPPER is not set")
        return {}, False
    if not digest:
        return {}, True
    # the key is a hash of the national hash: no NID and no hub hash in the cache
    key = "hub:totals:" + hashlib.sha256(digest.encode("ascii")).hexdigest()
    ttl = int(getattr(settings, "HUB_CACHE_SECONDS", 0))
    if ttl > 0:
        cached = cache.get(key)
        if cached is not None:
            return cached, True
    down_for = int(getattr(settings, "HUB_DOWN_SECONDS", 0))
    if down_for > 0 and cache.get(_HUB_DOWN_KEY):
        return {}, False  # it failed a moment ago: do not wait for another timeout
    try:
        totals = get_registry().totals(digest)
    except HubUnavailable as exc:
        logger.warning("national hub unavailable: %s", exc)
        if down_for > 0:
            cache.set(_HUB_DOWN_KEY, True, down_for)
        return {}, False
    own = city.get_city().code
    others = {
        kind: {c: n for c, n in by_city.items() if c != own and n}
        for kind, by_city in totals.items()
    }
    if ttl > 0:
        cache.set(key, others, ttl)
    return others, True


class NidLimitService:
    """The one place that decides a per-NID limit for every kind (X2.6)."""

    @staticmethod
    def check(
        person: Person,
        kind: str,
        *,
        exclude_application: Any = None,
        registered_only: bool = False,
        on: date | None = None,
    ) -> LimitResult:
        day = on or timezone.localdate()
        limit, mode = limit_of(kind, day)
        local = _local(
            person,
            kind,
            exclude_application=exclude_application,
            registered_only=registered_only,
            on=day,
        )
        totals, hub_ok = other_cities(person)
        cities = dict(sorted(totals.get(kind, {}).items()))
        breakdown = {**local, "other_cc": sum(cities.values())}
        return LimitResult(
            kind=kind,
            count=sum(breakdown.values()),
            limit=limit,
            mode=mode,
            breakdown=breakdown,
            cities=cities,
            hub_ok=hub_ok,
            hub_fail_mode=_fail_mode(),
        )

    @staticmethod
    def reserve(
        person: Person,
        kind: str,
        *,
        exclude_application: Any = None,
        citizen: bool = False,
        on: date | None = None,
    ) -> LimitResult:
        """Lock the person row, check, and refuse when the limit blocks. Call it inside the
        transaction that writes the new application or licence, so the lock holds until that row
        exists (lock order: person first, AGENTS.md rule 16)."""
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("NidLimitService.reserve needs a transaction (transaction.atomic)")
        Person.objects.select_for_update().get(pk=person.pk)
        result = NidLimitService.check(person, kind, exclude_application=exclude_application, on=on)
        if result.blocks:
            raise result.refusal(citizen=citizen)
        return result


def local_counts(person: Person, on: date | None = None) -> dict[str, int]:
    """This city's count per kind, as the hub gets it (declared numbers left out)."""
    day = on or timezone.localdate()
    out: dict[str, int] = {}
    for kind in counted_kinds():
        parts = _local(person, kind, exclude_application=None, registered_only=False, on=day)
        out[kind] = sum(n for part, n in parts.items() if not part.startswith("declared"))
    return out


def report_now(person: Person) -> dict[str, int]:
    """Send this city's counts of one person to the hub (raises ``HubUnavailable``). Only the
    national hash, the kind, the count and the city code go out."""
    from integrations.intercc import get_registry

    digest = national_hash(person)
    if not digest:
        return {}
    registry = get_registry()
    code = city.get_city().code
    counts = local_counts(person)
    for kind, count in counts.items():
        registry.report(city=code, nid_hash=digest, kind=kind, count=count)
    return counts


def resync() -> tuple[int, int]:
    """Send the counts of every person with a NID: ``(sent, failed)``. Repairs what no event
    reports (a licence that ran out on its date, a corrected NID, a long hub outage)."""
    from integrations.intercc import HubUnavailable

    sent = failed = 0
    for person in Person.objects.exclude(nid_hash__isnull=True).iterator():
        try:
            report_now(person)
        except HubUnavailable:
            failed += 1
        else:
            sent += 1
    return sent, failed


def report_later(*person_ids: Any) -> None:
    """After the current transaction commits, queue a report for each person (a no-op unless the
    hub is enabled; nothing to do for a person without a NID)."""
    if not getattr(settings, "HUB_ENABLED", False):
        return
    ids = sorted({str(p) for p in person_ids if p})
    if not ids:
        return

    def _queue() -> None:
        from .tasks import report_nid_counts

        for pid in ids:
            report_nid_counts.delay(pid)

    transaction.on_commit(_queue)
