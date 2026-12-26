"""Going online and the position of a driver (spec §5.4, §7.1). A position comes every few seconds
from every driver, so it touches Redis only; the database is asked when a driver goes online and
when a crumb of a route is due."""

import threading
import time
from dataclasses import dataclass
from typing import Any

from django.contrib.gis.geos import Point
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.geo.models import SRID

from . import dispatch, live, onboarding, selectors, signals_out
from .account_models import RideDriver
from .enums import TripState
from .trip_models import TripPoint

CRUMB_S = 10
AREAS_S = 30


@dataclass(frozen=True)
class Answer:
    online: bool
    problem: str = ""


_mine = threading.local()  # a prepared shape must not be used by two threads at once


def _areas() -> list[tuple[str, Any]]:
    tick = int(time.time() // AREAS_S)
    if getattr(_mine, "tick", None) != tick:
        _mine.rows = [(a.code, a.boundary.prepared) for a in selectors.service_areas()]
        _mine.tick = tick
    return list(_mine.rows)


def area_of(point: Point) -> str | None:
    for code, shape in _areas():
        if shape.intersects(point):
            return code
    return None


def go_online(*, driver: RideDriver, vehicle_id: Any) -> None:
    """Every check of the onboarding again (spec §3.3 step 7), then the driver is on duty."""
    selectors.need_ride_on()
    link = driver.links.filter(vehicle_id=vehicle_id, revoked_at__isnull=True).first()
    if link is None:
        raise BusinessRuleError.from_code("RIDE_LINK_ENDED")
    problems = onboarding.problems(driver, link)
    if problems:
        first = problems[0]
        raise BusinessRuleError(first.code, first.message_bn, first.message_en)
    if dispatch.vehicle_busy(vehicle_id) and not dispatch.is_busy(driver.pk):
        raise BusinessRuleError.from_code("RIDE_VEHICLE_BUSY")
    live.set_duty(driver.pk, vehicle_id)


def go_offline(*, driver: RideDriver) -> None:
    if dispatch.is_busy(driver.pk):
        raise BusinessRuleError.from_code("RIDE_TRIP_OPEN")
    live.end_duty(driver.pk)


def take_offline(driver_id: Any) -> None:
    """At once, when the office or the owner says so. A trip under way is still driven to its end;
    a new one needs every check again."""
    if not dispatch.is_busy(driver_id):
        transaction.on_commit(lambda: live.end_duty(driver_id), robust=True)


def report(*, driver_id: Any, lng: float, lat: float, accuracy: float) -> Answer:
    """One position. One that is not believed is only answered, never stored."""
    vehicle = live.duty(driver_id)
    if vehicle is None:
        return Answer(False, "RIDE_OFFLINE")
    now = timezone.now()
    why = live.problem(live.spot(driver_id), lng, lat, accuracy, now.timestamp())
    if why:
        return Answer(True, why)
    point = Point(lng, lat, srid=SRID)
    trip = live.trip_of(driver_id)
    area = area_of(point)
    if area is None and trip is None:
        live.drop(driver_id)
        return Answer(True, "RIDE_LOCATION_OUTSIDE")
    live.set_duty(driver_id, vehicle)
    live.put(driver=driver_id, vehicle=vehicle, area=area or "", lng=lng, lat=lat)
    if trip is not None:
        signals_out.driver_moved(trip, lng, lat)
        if trip["state"] == TripState.ON_TRIP and live.crumb_due(trip["trip"], CRUMB_S):
            TripPoint.objects.create(trip_id=trip["trip"], location=point, at=now)
    return Answer(True)
