"""DSCC's real geography from the Nov 2026 zone map (R1.1): 4 colour zones, 10 administrative
zones, 75 wards. Pure data helpers; the writes live in ``services`` and ``seed_geo``."""

from typing import Any

from apps.core.i18n import bn_digits

from . import sample
from .models import WARD_COUNT


def parse_ward_list(text: str) -> list[int]:
    """``"1-6,8-13"`` → ``[1, 2, 3, 4, 5, 6, 8, ...]``."""
    out: list[int] = []
    for part in text.split(","):
        lo, _, hi = part.strip().partition("-")
        out.extend(range(int(lo), int(hi or lo) + 1))
    return out


def load() -> dict[str, Any]:
    return sample.load_json("dscc_geography.json")


def admin_zone_wards() -> dict[int, list[int]]:
    return {z["number"]: parse_ward_list(z["wards"]) for z in load()["admin_zones"]}


def ward_admin_zone() -> dict[int, int]:
    """Ward number → administrative zone number (every ward 1-75 exactly once)."""
    out: dict[int, int] = {}
    for zone, wards in admin_zone_wards().items():
        for ward in wards:
            if ward in out:
                raise ValueError(f"ward {ward} listed in two administrative zones")
            out[ward] = zone
    if sorted(out) != list(range(1, WARD_COUNT + 1)):
        raise ValueError("the administrative zones must list wards 1-75 exactly once")
    return out


def ward_colour_zone() -> dict[int, str]:
    """Ward number → default colour-zone code (R-D2: judged from the map)."""
    by_admin = {a: z["code"] for z in load()["colour_zones"] for a in z["admin_zones"]}
    return {ward: by_admin[admin] for ward, admin in ward_admin_zone().items()}


def admin_zone_names(number: int) -> tuple[str, str]:
    return f"জোন {bn_digits(f'{number:02d}')}", f"Zone {number:02d}"


def ward_names(number: int) -> tuple[str, str]:
    return f"ওয়ার্ড {bn_digits(number)}", f"Ward {number}"
