# ruff: noqa: F811
"""Shared fixtures for the scan and reporting tests: the issued registration of the workflow test
world, with square zone boundaries around Dhaka so that points can be placed in or out of a zone."""

import pytest
from django.contrib.gis.geos import LineString, MultiLineString, MultiPolygon, Polygon

from apps.fleet.tests.factories import make_zone
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_requests import issued  # noqa: F401

# zone of the world: lon 90.40-90.41; second zone: lon 90.41-90.42; both lat 23.70-23.71
IN_ZONE = (90.405, 23.705)
IN_OTHER_ZONE = (90.415, 23.705)
OUTSIDE_DSCC = (91.0, 24.0)


def square(lon0: float, lat0: float, lon1: float, lat1: float) -> MultiPolygon:
    return MultiPolygon(
        Polygon(((lon0, lat0), (lon1, lat0), (lon1, lat1), (lon0, lat1), (lon0, lat0)), srid=4326),
        srid=4326,
    )


@pytest.fixture
def geo(issued):
    """The registration's zone gets a boundary; a second zone borders it on the east."""
    zone = issued["reg"].op_zone
    zone.boundary = square(90.40, 23.70, 90.41, 23.71)
    zone.save()
    other = make_zone("Z8", "খ", "KHA")
    other.boundary = square(90.41, 23.70, 90.42, 23.71)
    other.save()
    return {"zone": zone, "other": other, **issued}


@pytest.fixture
def restricted_road(db):
    from apps.geo.models import RestrictedRoad

    return RestrictedRoad.objects.create(
        name_bn="সড়ক",
        name_en="Test road",
        reason="NATIONAL_HIGHWAY",
        geom=MultiLineString(LineString((90.402, 23.702), (90.408, 23.702)), srid=4326),
    )


@pytest.fixture(autouse=True)
def _rules(db):
    """Rules (MIN_AGE, SLA, windows) and the working calendar, as every workflow test needs."""
    from django.core.management import call_command
    from django.utils import timezone

    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)
