"""Per-NID registration limit (Rule 4(8)) and zone quota (Rule 3): the single place that counts.

``check_nid`` / ``check_quota`` only read; callers that decide something lock first
(``select_for_update`` on the person row, then the zone row, then the vehicle: always this order)
and call them inside the same transaction. The limit and its mode (WARN / BLOCK) are read **when
the check runs**, so a rule change takes effect for applications already in flight.

Two views of the count:
* the *decision* view (submission, final approval): live registrations + other open applications
  (SUBMITTED / IN_REVIEW / RETURNED / APPROVED-not-issued) + declared other-CC registrations +
  the other cities' registrations from the national hub;
* the *issuance* view (``registered_only``): only what is really registered plus the declared and
  other cities' numbers, so of two parallel issuances that would both exceed the limit only one
  wins.

X2.6: the counting itself is ``person.nid_limits.NidLimitService`` (every licence kind, hub and
fail mode); ``erickshaw_counter`` is this app's local count, ``check_nid`` its e-rickshaw view.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.utils import timezone

from apps.fleet import selectors as fleet_selectors
from apps.person import nid_limits
from apps.person.enums import NidLimitKind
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
    # X2.6: other cities' registrations from the national hub, and whether the hub answered
    cities: dict[str, int] = field(default_factory=dict)
    hub_ok: bool = True
    hub_blocks: bool = False  # the hub is down and HUB_FAIL_MODE=BLOCK
    result: nid_limits.LimitResult | None = field(default=None, compare=False, repr=False)

    @property
    def blocks(self) -> bool:
        return (self.exceeds and self.mode == "BLOCK") or self.hub_blocks

    @property
    def warns(self) -> bool:
        return self.exceeds and self.mode != "BLOCK"

    @property
    def hub_warning(self) -> bool:
        """The hub could not be asked and HUB_FAIL_MODE=ALLOW: go on, flag it for the officer."""
        return not self.hub_ok and not self.hub_blocks

    def refusal(self, *, citizen: bool = False) -> Any:
        if self.result is None:  # built by hand (a test stub): the plain e-rickshaw refusal
            return nid_limits.LimitResult(
                NidLimitKind.ERICKSHAW, self.count, self.limit, self.mode, dict(self.breakdown)
            ).refusal(citizen=citizen)
        return self.result.refusal(citizen=citizen)

    def as_dict(self) -> dict[str, Any]:
        return {
            "count": self.count,
            "limit": self.limit,
            "mode": self.mode,
            "exceeds": self.exceeds,
            "breakdown": dict(self.breakdown),
            "cities": dict(self.cities),
            "hub_ok": self.hub_ok,
            "hub_warning": self.hub_warning,
        }


@dataclass(frozen=True)
class QuotaCheck:
    used: int
    quota: int | None
    breakdown: dict[str, int] = field(default_factory=dict)
    full: bool = False  # a quota is set and used + 1 > quota


def erickshaw_counter(
    person: Person,
    *,
    exclude_application: Application | None = None,
    registered_only: bool = False,
    on: date | None = None,
) -> dict[str, int]:
    """The local e-rickshaw count of a person (registered for the NidLimitService, X2.6)."""
    day = on or timezone.localdate()
    declared = getattr(getattr(person, "owner_profile", None), "declared_regs_other_cc", 0)
    breakdown = {
        "registered": fleet_selectors.registrations_of_owner(person, day),
        "approved": 0,
        "open": 0,
        "declared": declared,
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
    return breakdown


def check_nid(
    person: Person,
    *,
    exclude_application: Application | None = None,
    registered_only: bool = False,
    on: date | None = None,
) -> NidCheck:
    """The e-rickshaw view of ``NidLimitService.check`` (kept for its many callers)."""
    result = nid_limits.NidLimitService.check(
        person,
        NidLimitKind.ERICKSHAW,
        exclude_application=exclude_application,
        registered_only=registered_only,
        on=on,
    )
    return NidCheck(
        result.count,
        result.limit,
        result.mode,
        result.breakdown,
        exceeds=result.exceeds,
        cities=result.cities,
        hub_ok=result.hub_ok,
        hub_blocks=result.hub_blocks,
        result=result,
    )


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

    flagged = cleared = checked = skipped = 0
    for profile in OwnerProfile.objects.select_related("person").iterator():
        person = profile.person
        if not person.has_nid:  # the limit cannot be checked without a NID
            continue
        check = check_nid(person, registered_only=True)
        if not check.hub_ok:
            # other cities unknown tonight: neither flag nor clear (X2.6 review)
            skipped += 1
            continue
        checked += 1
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
    return {"checked": checked, "flagged": flagged, "cleared": cleared, "skipped": skipped}
