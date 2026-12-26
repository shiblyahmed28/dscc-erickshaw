"""Road distance between two points (spec §7.3): the routing server first; when it does not answer,
the straight line times ``RIDE_ROAD_FACTOR``, marked approximate."""

import logging
import math
from dataclasses import asdict, dataclass
from decimal import Decimal

from django.conf import settings
from django.core.cache import cache

from apps.core import settings_store
from integrations.routing.base import Router, RoutingDown, RoutingUnavailable
from integrations.routing.osrm import OsrmRouter

logger = logging.getLogger(__name__)

EARTH_M = 6_371_000
CACHE_SECONDS = 600
APPROXIMATE_CACHE_SECONDS = 30  # the server may be back soon
DOWN = "ride:routing:down"
# five decimals are about one metre: nearly the same trip asks the server once
PLACES = 5


@dataclass(frozen=True)
class Distance:
    distance_m: int
    duration_s: int
    approximate: bool


def router() -> Router | None:
    url = str(getattr(settings, "OSRM_URL", "") or "")
    return OsrmRouter(url) if url else None


def straight_line_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_M * math.asin(math.sqrt(h))


def _estimate(a: tuple[float, float], b: tuple[float, float]) -> Distance:
    factor = Decimal(str(settings_store.get_value("RIDE_ROAD_FACTOR")))
    speed = int(settings_store.get_value("RIDE_AVERAGE_SPEED_KMH"))
    metres = round(Decimal(str(straight_line_m(a, b))) * factor)
    return Distance(metres, round(metres * 3600 / (speed * 1000)), approximate=True)


def distance(a: tuple[float, float], b: tuple[float, float]) -> Distance:
    """Road distance and time from ``a`` to ``b``, both (longitude, latitude)."""
    a = (round(a[0], PLACES), round(a[1], PLACES))
    b = (round(b[0], PLACES), round(b[1], PLACES))
    # the road factor is a setting: an estimate must not outlive a change of it for long
    key = f"ride:distance:{a[0]},{a[1]}:{b[0]},{b[1]}"
    found = cache.get(key)
    if found is not None:
        return Distance(**found)
    server = router()
    result = None
    if server is not None and not cache.get(DOWN):
        try:
            route = server.route(a, b)
            result = Distance(route.distance_m, route.duration_s, approximate=False)
        except RoutingUnavailable as exc:
            if isinstance(exc, RoutingDown):  # the next trips do not wait for it as well
                cache.set(DOWN, True, APPROXIMATE_CACHE_SECONDS)
            logger.warning("Routing server gave no route (%s): straight line used", exc)
    result = result or _estimate(a, b)
    seconds = APPROXIMATE_CACHE_SECONDS if result.approximate else CACHE_SECONDS
    cache.set(key, asdict(result), seconds)
    return result


def street(point: tuple[float, float]) -> str:
    """The street at a point, or an empty text."""
    server = router()
    if server is None:
        return ""
    try:
        return server.street(point)
    except RoutingUnavailable as exc:
        logger.warning("Routing server gave no street (%s)", exc)
        return ""
