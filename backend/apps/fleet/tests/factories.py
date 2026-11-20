"""Small builders for fleet tests: geography, vehicles and garages created straight through the ORM
(constraint tests) or through the services (everything else)."""

import itertools
from datetime import date
from typing import Any

from django.contrib.gis.geos import MultiPolygon, Point, Polygon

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


def make_garage(ward: Ward, owner: Any = None, **over: Any) -> Garage:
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
    return Garage.objects.create(**values)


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
