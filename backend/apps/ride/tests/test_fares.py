"""The fare engine against worked examples (spec §4)."""

from datetime import datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from apps.ride import fares
from apps.ride.models import Tariff

DHAKA = ZoneInfo("Asia/Dhaka")
NOON = datetime(2026, 12, 26, 12, 0, tzinfo=DHAKA)


def tariff(**kw):
    values = {
        "base_fare": Decimal("30"),
        "base_km": Decimal("1"),
        "per_km": Decimal("12.50"),
        "min_fare": Decimal("30"),
        "booking_fee": Decimal("0"),
        "prebook_fee": Decimal("10"),
        "night_start": time(22, 0),
        "night_end": time(6, 0),
        "night_multiplier": Decimal("1.25"),
        "zone_multiplier": {},
        "rounding": 1,
    }
    return Tariff(**{**values, **kw})


@pytest.mark.parametrize(
    ("metres", "kw", "expected"),
    [
        (800, {}, "30.00"),  # inside the base distance
        (1000, {}, "30.00"),
        (3000, {}, "55.00"),  # 30 + 2 x 12.50
        (800, {"base_fare": Decimal("20")}, "30.00"),  # the minimum fare
        (3000, {"booking_fee": Decimal("3")}, "58.00"),
        (3100, {}, "57.00"),  # 56.25, up to the next taka
        (3100, {"rounding": 5}, "60.00"),
        (3100, {"rounding": 10}, "60.00"),
        (3500, {"rounding": 10}, "70.00"),  # 61.25
        (3000, {"per_km": Decimal("12.502"), "rounding": 1}, "56.00"),  # 55.004: always up
        (3000, {"rounding": 5}, "55.00"),  # already a round fare: nothing is added
    ],
)
def test_the_fare_by_distance(metres, kw, expected):
    fare = fares.quote(tariff(**kw), distance_m=metres, when=NOON)
    assert fare.fare == Decimal(expected)


@pytest.mark.parametrize(
    ("hour", "minute", "night"),
    [(21, 59, False), (22, 0, True), (23, 59, True), (0, 0, True), (5, 59, True), (6, 0, False)],
)
def test_the_night_rate_crosses_midnight(hour, minute, night):
    when = NOON.replace(hour=hour, minute=minute)
    fare = fares.quote(tariff(), distance_m=3000, when=when)
    assert fare.night is night
    assert fare.fare == Decimal("69.00" if night else "55.00")  # 55 x 1.25 = 68.75


def test_the_night_is_the_night_of_dhaka():
    # 17:00 in UTC is 23:00 in Dhaka
    when = datetime(2026, 12, 26, 17, 0, tzinfo=ZoneInfo("UTC"))
    assert fares.quote(tariff(), distance_m=3000, when=when).night is True


@pytest.mark.parametrize(
    ("at", "night"), [(time(12, 0), False), (time(13, 0), True), (time(15, 0), False)]
)
def test_a_window_inside_one_day_and_an_empty_one(at, night):
    assert fares.is_night(at, time(13, 0), time(15, 0)) is night
    assert fares.is_night(at, time(13, 0), time(13, 0)) is False


def test_the_zone_of_the_pickup_multiplies_the_fare():
    table = tariff(zone_multiplier={"Z1": "1.20"})
    assert fares.quote(table, distance_m=3000, when=NOON, zone_code="Z1").fare == Decimal("66.00")
    assert fares.quote(table, distance_m=3000, when=NOON, zone_code="Z2").fare == Decimal("55.00")
    assert fares.quote(table, distance_m=3000, when=NOON).fare == Decimal("55.00")


def test_fees_are_added_after_the_multipliers():
    table = tariff(booking_fee=Decimal("2"), zone_multiplier={"Z1": "2.00"})
    fare = fares.quote(table, distance_m=3000, when=NOON, zone_code="Z1", prebook=True)
    assert fare.fare == Decimal("122.00")  # 55 x 2 + 2 + 10
    assert fare.prebook_fee == Decimal("10")


def test_the_breakdown_adds_up():
    fare = fares.quote(tariff(rounding=5), distance_m=3100, when=NOON)
    assert fare.as_dict() == {
        "base_fare": "30",
        "distance_fare": "26.25",
        "min_fare_applied": False,
        "night": False,
        "night_multiplier": "1",
        "zone_multiplier": "1",
        "booking_fee": "0",
        "prebook_fee": "0.00",
        "rounding_added": "3.75",
        "fare": "60.00",
    }
