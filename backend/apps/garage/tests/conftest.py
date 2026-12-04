"""The garage and charging point module's own fixtures (X7.1).

The geography is made here (a zone and two wards with a square boundary) so the premises pin
resolves to a ward without the whole sample geography — the tests only need a point inside the
city's bounding box.
"""

import pytest
from django.core.management import call_command

from apps.geo import geometry
from apps.geo.models import OpZone, Ward


def _square(x: float, y: float, size: float = 0.02) -> dict:
    return {
        "type": "Polygon",
        "coordinates": [[[x, y], [x + size, y], [x + size, y + size], [x, y + size], [x, y]]],
    }


@pytest.fixture
def zone(db) -> OpZone:
    return OpZone.objects.create(
        code="Z9",
        area_code_bn="ক",
        area_code_en="KA",
        name_bn="পরীক্ষা অঞ্চল",
        name_en="Test Zone",
        colour_name_bn="নীল",
        colour_name_en="Blue",
        colour_hex="#1F6FD1",
    )


@pytest.fixture
def ward(zone) -> Ward:
    """A ward around (90.41, 23.71) — inside the city's bounding box."""
    w = Ward(number=9, name_bn="ওয়ার্ড ০৯", name_en="Ward 09", op_zone=zone)
    w.boundary = geometry.to_multi(_square(90.40, 23.70), geometry.POLYGONS)
    w.save()
    return w


@pytest.fixture
def other_ward(zone) -> Ward:
    """A ward far away from the first one: a pin in the first is not in this one."""
    w = Ward(number=10, name_bn="ওয়ার্ড ১০", name_en="Ward 10", op_zone=zone)
    w.boundary = geometry.to_multi(_square(90.45, 23.75), geometry.POLYGONS)
    w.save()
    return w


@pytest.fixture
def seeded_geo(db, ward):
    """The rules the geography reads (the slow area's speed)."""
    call_command("seed_rules", verbosity=0)
    return ward
