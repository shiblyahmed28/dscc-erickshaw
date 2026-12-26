"""Where the drivers are now (spec §7.1): Redis only, never PostgreSQL. A driver counts while the
last position is young; the set of an area may still hold an old name, so every read checks."""

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

import redis
from django.conf import settings
from django.utils import timezone

from . import routing

TTL_S = 60  # a driver who sends nothing for a minute is gone
FRESH_S = 30  # and is offered no trip after half a minute
MAX_ACCURACY_M = 100
MAX_KMH = 60


@dataclass(frozen=True)
class Spot:
    driver: str
    vehicle: str
    area: str
    lng: float
    lat: float
    at: float  # seconds since 1970


@lru_cache(maxsize=1)
def client() -> redis.Redis:
    return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_timeout=2)


def _k(*parts: object) -> str:
    return ":".join(("ride", settings.RIDE_LIVE_PREFIX, *map(str, parts)))


def spot(driver: UUID | str) -> Spot | None:
    raw = client().get(_k("at", driver))
    return Spot(**json.loads(str(raw))) if raw else None


def problem(before: Spot | None, lng: float, lat: float, accuracy: float, now: float) -> str:
    """Why this position is not believed, or nothing."""
    if accuracy > MAX_ACCURACY_M:
        return "RIDE_LOCATION_ROUGH"
    if before is not None:
        metres = routing.straight_line_m((before.lng, before.lat), (lng, lat))
        seconds = max(now - before.at, 1.0)
        # two rough points may lie apart although nobody moved
        if metres > MAX_ACCURACY_M and metres / seconds * 3.6 > MAX_KMH:
            return "RIDE_LOCATION_JUMP"
    return ""


def put(*, driver: UUID | str, vehicle: UUID | str, area: str, lng: float, lat: float) -> Spot:
    """The driver is here now. An older area forgets them."""
    row = Spot(str(driver), str(vehicle), area, lng, lat, timezone.now().timestamp())
    before = spot(driver)
    pipe = client().pipeline()
    if before is not None and before.area != area:
        pipe.zrem(_k("area", before.area), row.driver)
    if area:  # on a trip the way may leave the service area for a moment
        pipe.geoadd(_k("area", area), (lng, lat, row.driver))
    pipe.set(_k("at", driver), json.dumps(row.__dict__), ex=TTL_S)
    pipe.execute()
    return row


def drop(driver: UUID | str) -> None:
    before = spot(driver)
    if before is not None:
        client().zrem(_k("area", before.area), str(driver))
    client().delete(_k("at", driver))


def near(
    *, area: str, lng: float, lat: float, radius_m: int, most: int = 50
) -> list[tuple[Spot, int]]:
    """The drivers around a point, nearest first, with a young position only."""
    found: Any = client().geosearch(
        _k("area", area), longitude=lng, latitude=lat, radius=radius_m, unit="m",
        sort="ASC", count=most, withdist=True,
    )  # fmt: skip
    if not found:
        return []
    raws: Any = client().mget([_k("at", name) for name, _ in found])
    oldest = timezone.now().timestamp() - FRESH_S
    out, gone = [], []
    for (name, metres), raw in zip(found, raws, strict=True):
        if raw is None:
            gone.append(name)
            continue
        row = Spot(**json.loads(raw))
        if row.at >= oldest:
            out.append((row, round(float(metres))))
    if gone:
        client().zrem(_k("area", area), *gone)
    return out


# ---------------------------------------------------------------- duty, trips and sockets
DUTY_S = 600  # a driver silent for ten minutes must go online again (and is checked again)


def set_duty(driver: UUID | str, vehicle: UUID | str) -> None:
    client().set(_k("duty", driver), str(vehicle), ex=DUTY_S)


def duty(driver: UUID | str) -> str | None:
    """The e-rickshaw this driver is on duty with."""
    vehicle = client().get(_k("duty", driver))
    return str(vehicle) if vehicle else None


def end_duty(driver: UUID | str) -> None:
    drop(driver)
    client().delete(_k("duty", driver))


def set_trip(driver: UUID | str, trip: dict[str, str] | None) -> None:
    """Who follows this driver now, so that a position every few seconds needs no database."""
    key = _k("trip", driver)
    if trip is None:
        client().delete(key)
    else:
        client().set(key, json.dumps(trip), ex=24 * 3600)


def trip_of(driver: UUID | str) -> dict[str, str] | None:
    raw = client().get(_k("trip", driver))
    return dict(json.loads(str(raw))) if raw else None


def crumb_due(trip_id: str, seconds: int) -> bool:
    """True once in this many seconds: a crumb of the route is stored."""
    return bool(client().set(_k("crumb", trip_id), "1", nx=True, ex=seconds))


def socket_seen(account_id: UUID | str, seconds: int = 60) -> None:
    client().set(_k("socket", account_id), "1", ex=seconds)


def socket_gone(account_id: UUID | str) -> None:
    client().delete(_k("socket", account_id))


def connected(account_id: UUID | str) -> bool:
    return bool(client().exists(_k("socket", account_id)))
