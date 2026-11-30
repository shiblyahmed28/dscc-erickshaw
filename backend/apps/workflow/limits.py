"""Per-NID registration limit (Rule 4(8)) and zone quota (Rule 3): the single place that counts.

``check_nid`` / ``check_quota`` only read; callers that decide something lock first
(``select_for_update`` on the person row, then the zone row, then the vehicle: always this order)
and call them inside the same transaction. The limit and its mode (WARN / BLOCK) are read **when
the check runs**, so a rule change takes effect for applications already in flight.

Two views of the count:
* the *decision* view (submission, final approval): live registrations + other open applications
  (SUBMITTED / IN_REVIEW / RETURNED / APPROVED-not-issued) + declared other-CC registrations +
  the inter-CC registry;
* the *issuance* view (``registered_only``): only what is really registered plus the declared and
  inter-CC numbers, so of two parallel issuances that would both exceed the limit only one wins.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.utils import timezone

from apps.core import rules
from apps.fleet import selectors as fleet_selectors
from apps.person import selectors as person_selectors
from apps.person.models import Person

from .enums import LIMIT_COUNTED_TYPES, LIMIT_COUNTING_STATES, ApplicationState
from .models import Application


@dataclass(frozen=True)
class NidCheck:
    count: int
    limit: int
    mode: str  # WARN | BLOCK
    breakdown: dict[str, int] = field(default_factory=dict)
    exceeds: bool = False  # count + 1 > limit: one more registration would pass the limit

    @property
    def blocks(self) -> bool:
        return self.exceeds and self.mode == "BLOCK"

    @property
    def warns(self) -> bool:
        return self.exceeds and self.mode != "BLOCK"


@dataclass(frozen=True)
class QuotaCheck:
    used: int
    quota: int | None
    breakdown: dict[str, int] = field(default_factory=dict)
    full: bool = False  # a quota is set and used + 1 > quota


def check_nid(
    person: Person,
    *,
    exclude_application: Application | None = None,
    registered_only: bool = False,
    on: date | None = None,
) -> NidCheck:
    day = on or timezone.localdate()
    rule = rules.nid_limit(day)
    declared = getattr(getattr(person, "owner_profile", None), "declared_regs_other_cc", 0)
    breakdown = {
        "registered": fleet_selectors.registrations_of_owner(person, day),
        "approved": 0,
        "open": 0,
        "declared": declared,
        "other_cc": person_selectors.intercc_count(person),
    }
    if not registered_only:
        # only NEW and REGULARISE count (an allowlist, X1.1)
        others = Application.objects.filter(
            applicant_person=person, state__in=LIMIT_COUNTING_STATES, type__in=LIMIT_COUNTED_TYPES
        )
        if exclude_application is not None:
            others = others.exclude(pk=exclude_application.pk)
        breakdown["approved"] = others.filter(state=ApplicationState.REGISTERED).count()
        breakdown["open"] = others.exclude(state=ApplicationState.REGISTERED).count()
    count = sum(breakdown.values())
    return NidCheck(count, rule.limit, rule.mode, breakdown, exceeds=count + 1 > rule.limit)


def check_quota(
    zone: Any,
    *,
    exclude_application: Application | None = None,
    registered_only: bool = False,
) -> QuotaCheck:
    """Zone usage = live registrations in the zone + (decision view) applications approved but not
    yet issued. No quota set means no limit."""
    breakdown = {"registered": fleet_selectors.live_registrations_in_zone(zone), "approved": 0}
    if not registered_only:
        from . import zones

        # only applications that register a vehicle take a place (the X1.1 allowlist)
        pending = Application.objects.filter(
            state=ApplicationState.REGISTERED, type__in=LIMIT_COUNTED_TYPES
        )
        if exclude_application is not None:
            pending = pending.exclude(pk=exclude_application.pk)
        # an approved application takes its place in the zone issuance will use (ZONE_SOURCE,
        # W7.2), not necessarily the zone written on the form
        breakdown["approved"] = sum(
            1
            for a in pending.select_related("op_zone", "vehicle")
            if getattr(zones.zone_of(a), "pk", None) == zone.pk
        )
    used = sum(breakdown.values())
    quota = zone.quota
    return QuotaCheck(used, quota, breakdown, full=quota is not None and used + 1 > quota)


def scan_owners() -> dict[str, int]:
    """The nightly scan: an owner whose registrations plus declared and inter-CC numbers already
    exceed the limit gets ``over_limit_flag`` (with the time); one who no longer does is cleared.
    Newly flagged owners emit ``nid_limit.owner_flagged`` (notifications: P3.6). Idempotent."""
    from apps.core import events
    from apps.person.models import OwnerProfile

    flagged = cleared = checked = 0
    for profile in OwnerProfile.objects.select_related("person").iterator():
        person = profile.person
        if not person.has_nid:  # the limit cannot be checked without a NID
            continue
        checked += 1
        check = check_nid(person, registered_only=True)
        over = check.count > check.limit
        if over and not profile.over_limit_flag:
            profile.over_limit_flag = True
            profile.over_limit_flagged_at = timezone.now()
            profile.save(update_fields=["over_limit_flag", "over_limit_flagged_at", "updated_at"])
            events.emit(
                "nid_limit.owner_flagged",
                payload={
                    "person_id": person.pk,
                    "count": check.count,
                    "limit": check.limit,
                    "breakdown": check.breakdown,
                },
            )
            flagged += 1
        elif not over and profile.over_limit_flag:
            profile.over_limit_flag = False
            profile.over_limit_flagged_at = None
            profile.save(update_fields=["over_limit_flag", "over_limit_flagged_at", "updated_at"])
            cleared += 1
    return {"checked": checked, "flagged": flagged, "cleared": cleared}
