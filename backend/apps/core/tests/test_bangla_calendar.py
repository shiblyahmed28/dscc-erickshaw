"""R5.1: the revised Bangla calendar: fixed vectors and 1,000 random dates against a reference."""

import random
from datetime import date, timedelta

import pytest

from apps.core.bangla_calendar import format_date_bn, format_gregorian_bn, to_bangla

VECTORS = {
    date(2021, 6, 30): "১৬ আষাঢ় ১৪২৮ বঙ্গাব্দ",
    date(2026, 4, 14): "১ বৈশাখ ১৪৩৩ বঙ্গাব্দ",
    date(2026, 12, 16): "১ পৌষ ১৪৩৩ বঙ্গাব্দ",
    date(2027, 2, 21): "৮ ফাল্গুন ১৪৩৩ বঙ্গাব্দ",
    date(2027, 3, 26): "১২ চৈত্র ১৪৩৩ বঙ্গাব্দ",
    date(2026, 4, 13): "৩০ চৈত্র ১৪৩২ বঙ্গাব্দ",
    date(2028, 2, 29): "১৬ ফাল্গুন ১৪৩৪ বঙ্গাব্দ",
    date(2028, 3, 14): "৩০ ফাল্গুন ১৪৩৪ বঙ্গাব্দ",
}


@pytest.mark.parametrize(("day", "text"), VECTORS.items())
def test_known_dates(day, text):
    assert format_date_bn(day) == text


def test_gregorian_bangla_date():
    assert format_gregorian_bn(date(2021, 6, 30)) == "৩০ জুন ২০২১ খ্রিস্টাব্দ"


def reference(day: date) -> tuple[int, int, int]:
    """Written differently on purpose: count the days from 14 April, month by month."""
    start = date(day.year if (day.month, day.day) >= (4, 14) else day.year - 1, 4, 14)
    falgun_year = start.year + 1
    leap = falgun_year % 4 == 0 and (falgun_year % 100 != 0 or falgun_year % 400 == 0)
    lengths = [31] * 6 + [30] * 4 + [30 if leap else 29, 30]
    left = (day - start).days
    month = 0
    while left >= lengths[month]:
        left -= lengths[month]
        month += 1
    return left + 1, month + 1, start.year - 593


def test_a_thousand_random_dates_agree_with_the_reference():
    rng = random.Random(593)  # noqa: S311 (a fixed seed for a test)
    first = date(1990, 1, 1)
    for _ in range(1000):
        day = first + timedelta(days=rng.randrange(0, 365 * 80))
        assert to_bangla(day) == reference(day), day


def test_every_day_of_a_leap_cycle_is_continuous():
    day, prev = date(2027, 4, 14), None
    for _ in range(366):
        d, m, _ = to_bangla(day)
        if prev is not None:
            assert (d, m) == (1, prev[1] % 12 + 1) or (d == prev[0] + 1 and m == prev[1])
        prev = (d, m)
        day += timedelta(days=1)
