"""Plate numbers (Schedule III, docs/BUSINESS_RULES.md §7): formatting, Bangla digits and the
normalisation used by search. Pure functions: no database."""

import re

from apps.core.i18n import bn_digits

AREA_BN = "ঢাকা দক্ষিণ"
AREA_EN = "Dhaka South"
MIN_DIGITS = 4  # zero-padded; grows beyond 4 when the serial does

_BN_TO_EN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_DASHES = re.compile("[\\-\\u2010-\\u2015\\u2212_\\s]+")


def serial_text(serial: int) -> str:
    return f"{serial:0{MIN_DIGITS}d}"


def plate_no_bn(area_bn: str, serial: int) -> str:
    return f"{AREA_BN}-{area_bn}-{bn_digits(serial_text(serial))}"


def plate_no_en(area_en: str, serial: int) -> str:
    return f"{AREA_EN}-{area_en.upper()}-{serial_text(serial)}"


def normalise(text: str) -> str:
    """Search key for a plate or part of one: ASCII digits, upper case, one dash between parts, and
    without the "Dhaka South" prefix, so ``গ-০০০১`` and ``গ ০০০১`` give one key and ``GA-0001`` and
    ``ga 0001`` another."""
    t = text.strip().translate(_BN_TO_EN)
    for prefix in (AREA_BN, AREA_EN):
        t = t.replace(prefix, "")
    t = _DASHES.sub("-", t).strip("-")
    return t.upper()


def looks_like_plate(text: str) -> bool:
    """A search term that is an area code and a serial (``গ-০০০১``, ``GA-0001``, ``GA 12``)."""
    return bool(re.fullmatch(r"[^\W\d_]{1,4}-\d{1,8}", normalise(text)))
