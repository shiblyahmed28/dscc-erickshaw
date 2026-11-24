"""The revised Bangla calendar of Bangladesh (2019): the dates printed on plates and cards.

The year begins on 14 April (1 Boishakh). Boishakh to Ashwin have 31 days, Kartik to Magh and
Chaitra 30, and Falgun 29 (30 when the Gregorian year it falls in is a leap year). The year is the
Gregorian year minus 593 on or after 14 April and minus 594 before it.
"""

from calendar import isleap
from datetime import date

from .i18n import bn_digits

MONTHS_BN = (
    "বৈশাখ", "জ্যৈষ্ঠ", "আষাঢ়", "শ্রাবণ", "ভাদ্র", "আশ্বিন",
    "কার্তিক", "অগ্রহায়ণ", "পৌষ", "মাঘ", "ফাল্গুন", "চৈত্র",
)  # fmt: skip
GREGORIAN_MONTHS_BN = (
    "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
)  # fmt: skip
NEW_YEAR = (4, 14)


def month_lengths(start_year: int) -> tuple[int, ...]:
    """Days of the twelve months of the Bangla year that begins on 14 April of ``start_year``."""
    falgun = 30 if isleap(start_year + 1) else 29
    return (31, 31, 31, 31, 31, 31, 30, 30, 30, 30, falgun, 30)


def to_bangla(day: date) -> tuple[int, int, int]:
    """(day of month, month 1..12, Bangla year) of a Gregorian date."""
    start_year = day.year if day >= date(day.year, *NEW_YEAR) else day.year - 1
    offset = (day - date(start_year, *NEW_YEAR)).days
    for month, length in enumerate(month_lengths(start_year), start=1):
        if offset < length:
            return offset + 1, month, start_year - 593
        offset -= length
    raise ValueError("date outside the Bangla year")  # pragma: no cover (lengths sum to 365/366)


def format_date_bn(day: date) -> str:
    """``১৬ আষাঢ় ১৪২৮ বঙ্গাব্দ``."""
    d, m, y = to_bangla(day)
    return f"{bn_digits(d)} {MONTHS_BN[m - 1]} {bn_digits(y)} বঙ্গাব্দ"


def format_gregorian_bn(day: date) -> str:
    """``৩০ জুন ২০২১ খ্রিস্টাব্দ``."""
    return (
        f"{bn_digits(day.day)} {GREGORIAN_MONTHS_BN[day.month - 1]} {bn_digits(day.year)} খ্রিস্টাব্দ"
    )
