"""Small builders for fleet tests: geography, vehicles and garages created straight through the ORM
(constraint tests) or through the services (everything else)."""

import itertools
from datetime import date, timedelta
from typing import Any

from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone

from apps.fleet.models import Vehicle, open_period
from apps.geo.models import SRID, Garage, OpZone, Ward
from apps.person.tests.factories import make_person

_n = itertools.count(1)


def make_zone(code: str = "Z9", bn: str = "গ", en: str = "GA") -> OpZone:
    return OpZone.objects.create(
        code=code,
        area_code_bn=bn,
        area_code_en=en,
        name_bn="অঞ্চল",
        name_en=f"Zone {code}",
        colour_name_bn="নীল",
        colour_name_en="Blue",
        colour_hex="#1F6FD1",
    )


def make_ward(number: int, zone: OpZone, x: float = 90.40, y: float = 23.70) -> Ward:
    """A ward whose square covers (x..x+0.01, y..y+0.01), so ``ward_for_point`` can find it."""
    ring = [(x, y), (x + 0.01, y), (x + 0.01, y + 0.01), (x, y + 0.01), (x, y)]
    ward = Ward(number=number, name_bn=f"ওয়ার্ড {number}", name_en=f"Ward {number}", op_zone=zone)
    ward.boundary = MultiPolygon(Polygon(ring, srid=SRID), srid=SRID)
    ward.save()
    return ward


def make_garage(
    ward: Ward, owner: Any = None, *, licensed: bool = True, actor: Any = None, **over: Any
) -> Garage:
    """A garage row created straight through the ORM.

    X7.3: a garage is created only by a licence, so the builder gives it one — a garage without
    a live licence cannot be picked in a registration and cannot take a vehicle. ``licensed=False``
    builds one without a licence (a test that needs the unlicensed case says so)."""
    from apps.licensing import services as licensing_services

    n = next(_n)
    values: dict[str, Any] = {
        "garage_no": f"GAR-T{n:05d}",
        "name_bn": "গ্যারেজ",
        "name_en": f"Garage {n}",
        "ward": ward,
        "location": Point(90.405, 23.705, srid=SRID),
        "owner_person": owner,
    }
    values.update(over)
    garage = Garage.objects.create(**values)
    if licensed:
        # A garage licence needs a person as its holder (the owner). When the test named no
        # owner, the builder makes one **for the licence only** — it does not make that person
        # the garage's owner, because the garage's own owner is the test's to decide.
        holder = owner if owner is not None else make_person(actor)
        # The licence's first day is **today** by default; a test that travels back in time
        # (the SLA and the clock tests do) would then find the garage unlicensed. The builder
        # backdates it, the way the world's maker licence is backdated (X3.1, ADR-X31).
        licence = licensing_services.issue(
            actor=actor,
            kind="GARAGE",
            holder_person=holder,
            subject=garage,
            ward=ward,
            valid_from=timezone.localdate() - timedelta(days=90),
        )
        garage.licence_no = licence.licence_no
        garage.licence_valid_to = licence.valid_until
        garage.save(update_fields=["licence_no", "licence_valid_to", "updated_at"])
    return garage


def make_row_vehicle(**over: Any) -> Vehicle:
    """A vehicle row created directly (no ownership); chassis/motor are unique per call."""
    n = next(_n)
    values: dict[str, Any] = {
        "chassis_no": f"CH{n:08d}",
        "motor_no": f"MT{n:08d}",
        "passenger_capacity": 4,
    }
    values.update(over)
    return Vehicle.objects.create(**values)


def make_driver(actor: Any, **over: Any):
    """A person old enough to drive, with a driver profile."""
    return make_person(actor, as_driver=True, date_of_birth=date(1990, 5, 1), **over)


__all__ = [
    "make_driver",
    "make_garage",
    "make_person",
    "make_row_vehicle",
    "make_ward",
    "make_zone",
    "open_period",
]
