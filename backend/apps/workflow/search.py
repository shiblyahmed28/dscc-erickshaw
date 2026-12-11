"""Global search (top bar, Ctrl/⌘+K): persons, vehicles and applications, at most 5 each.

* At least 3 characters. Every group is scoped like its own list (vehicles and applications by the
  caller's zone scope) and shows the name, numbers and NID.
* A full NID is matched by the keyed hash, never by text, and only through ``POST`` so it cannot
  end up in a URL or an access log; ``GET`` refuses a query that looks like a full NID.
"""

from typing import Any

from django.db.models import Q

from apps.core import city, pii
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import user_has_permission
from apps.fleet import numbering_format
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration
from apps.person import selectors as person_selectors

from . import selectors

MIN_CHARS = 3
GROUP_SIZE = 5
NID_LENGTHS = {10, 13, 17}


def looks_like_nid(term: str) -> bool:
    digits = pii.normalise_nid(term)
    return digits.isascii() and digits.isdigit() and len(digits) in NID_LENGTHS


def _can(user: Any, *codes: str) -> bool:
    return any(user_has_permission(user, c) for c in codes)


def _person(p: Any) -> dict[str, Any]:
    owner = getattr(p, "owner_profile", None)
    driver = getattr(p, "driver_profile", None)
    return {
        "id": str(p.pk),
        "name_bn": p.name_bn,
        "name_en": p.name_en,
        "nid": pii.plain_nid(p),
        "owner_no": owner.owner_no if owner else None,
        "driver_no": driver.driver_no if driver else None,
        "link": f"/owners/{p.pk}"
        if owner and not driver
        else (f"/drivers/{p.pk}" if driver and not owner else f"/persons/{p.pk}"),
    }


def vehicle_matches(scoped: Any, term: str) -> Any:
    """The vehicles of ``scoped`` that ``term`` names: a registration number or plate, a chassis
    or motor number, or the current owner's name."""
    qs = fleet_selectors.vehicle_search(scoped, q=term)
    by_plate = fleet_selectors.registration_search(
        Registration.objects.filter(vehicle__in=scoped), term
    )
    if numbering_format.looks_like_number(term) or term.upper().startswith(
        city.registration_prefix()
    ):
        qs = scoped.filter(Q(pk__in=by_plate.values("vehicle_id")) | Q(pk__in=qs.values("pk")))
    return qs


def search(user: Any, term: str, *, by_nid: bool = False) -> dict[str, list[dict[str, Any]]]:
    term = term.strip()
    if not by_nid and len(term) < MIN_CHARS:
        raise BusinessRuleError.from_code("SEARCH_TOO_SHORT", min=MIN_CHARS)
    persons: list[dict[str, Any]] = []
    vehicles: list[dict[str, Any]] = []
    applications: list[dict[str, Any]] = []

    if _can(user, "page.owners", "page.drivers"):
        if by_nid:
            found = person_selectors.lookup_by_nid(term)
            persons = [_person(found)] if found else []
        else:
            persons = [_person(p) for p in person_selectors.search_persons(q=term)[:GROUP_SIZE]]

    if not by_nid and _can(user, "page.vehicles"):
        qs = vehicle_matches(fleet_selectors.scope_vehicles(user), term)
        vehicles = [
            {
                "id": str(v.pk),
                "chassis_no": v.chassis_no,
                "motor_no": v.motor_no,
                "status": v.status,
                "zone": v.op_zone.code if v.op_zone else None,
                "link": f"/vehicles/{v.pk}",
            }
            for v in qs.select_related("op_zone")[:GROUP_SIZE]
        ]
        plate_of = {
            str(r.vehicle_id): r
            for r in Registration.objects.filter(
                vehicle_id__in=[v["id"] for v in vehicles], status__in=LIVE_REGISTRATION_STATUSES
            )
        }
        for row in vehicles:
            reg = plate_of.get(row["id"])
            row["plate_no_bn"] = reg.plate_no_bn if reg else None
            row["plate_no_en"] = reg.plate_no_en if reg else None

    if not by_nid and _can(user, "page.applications"):
        app_qs = selectors.application_search(selectors.scope_applications(user), q=term)
        applications = [
            {
                "id": str(a.pk),
                "application_no": a.application_no,
                "state": a.state,
                "type": a.type,
                "link": f"/applications/{a.pk}",
            }
            for a in app_qs.order_by("-created_at")[:GROUP_SIZE]
        ]
    return {"persons": persons, "vehicles": vehicles, "applications": applications}
