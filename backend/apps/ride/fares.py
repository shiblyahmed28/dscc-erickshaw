"""The fare engine (spec §4). ``quote`` is pure: the tariff, the distance and the time go in, the
fare and its breakdown come out. The app, the homepage and the trip all use this one function."""

from dataclasses import dataclass
from datetime import datetime, time
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Any

from django.utils import timezone

from .models import Tariff

CENT = Decimal("0.01")
ONE = Decimal("1")


@dataclass(frozen=True)
class Fare:
    """The fare and the steps to it, in taka."""

    fare: Decimal
    base_fare: Decimal
    distance_fare: Decimal  # per_km x the kilometres after base_km
    min_fare_applied: bool
    night: bool
    night_multiplier: Decimal
    zone_multiplier: Decimal
    booking_fee: Decimal
    prebook_fee: Decimal
    rounding_added: Decimal

    def as_dict(self) -> dict[str, Any]:
        return {
            "base_fare": str(self.base_fare),
            "distance_fare": str(self.distance_fare),
            "min_fare_applied": self.min_fare_applied,
            "night": self.night,
            "night_multiplier": str(self.night_multiplier),
            "zone_multiplier": str(self.zone_multiplier),
            "booking_fee": str(self.booking_fee),
            "prebook_fee": str(self.prebook_fee),
            "rounding_added": str(self.rounding_added),
            "fare": str(self.fare),
        }


def is_night(at: time, start: time, end: time) -> bool:
    """``start`` belongs to the night, ``end`` does not; the window may cross midnight. The same
    start and end mean no night rate."""
    if start == end:
        return False
    if start < end:
        return start <= at < end
    return at >= start or at < end


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _round_up(value: Decimal, step: int) -> Decimal:
    return ((value / step).to_integral_value(rounding=ROUND_CEILING) * step).quantize(CENT)


def quote(
    tariff: Tariff,
    *,
    distance_m: int,
    when: datetime,
    zone_code: str | None = None,
    prebook: bool = False,
) -> Fare:
    """The fare for a road distance at a pickup time, from the zone of the pickup."""
    km = Decimal(distance_m) / 1000
    distance_fare = tariff.per_km * max(Decimal("0"), km - tariff.base_km)
    travel = tariff.base_fare + distance_fare
    floored = max(travel, tariff.min_fare)
    night = is_night(timezone.localtime(when).time(), tariff.night_start, tariff.night_end)
    night_by = tariff.night_multiplier if night else ONE
    zone_by = Decimal(str((tariff.zone_multiplier or {}).get(zone_code or "", ONE)))
    prebook_fee = tariff.prebook_fee if prebook else Decimal("0.00")
    # not rounded before the last step: a part of a paisa counts for the rounding up too
    exact = floored * night_by * zone_by + tariff.booking_fee + prebook_fee
    fare = _round_up(exact, tariff.rounding)
    return Fare(
        fare=fare,
        base_fare=tariff.base_fare,
        distance_fare=_cents(distance_fare),
        min_fare_applied=floored > travel,
        night=night,
        night_multiplier=night_by,
        zone_multiplier=zone_by,
        booking_fee=tariff.booking_fee,
        prebook_fee=prebook_fee,
        rounding_added=fare - _cents(exact),
    )
