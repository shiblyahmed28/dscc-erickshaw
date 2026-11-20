"""Schematic SAMPLE geography (ADR-016): never presented as official.

``split_outline`` cuts an outline into exactly N contiguous, non-overlapping polygons by always
halving the largest piece along its longer side; the result is deterministic.
"""

import json
from pathlib import Path
from typing import Any

from django.contrib.gis.geos import GEOSGeometry, Polygon

from .models import SRID, WARD_COUNT

FIXTURES = Path(__file__).parent / "fixtures"
ROW_BAND_DEG = 0.006  # latitude band used to number wards north→south, then west→east


def load_outline() -> Polygon:
    data = json.loads((FIXTURES / "dscc_outline.sample.geojson").read_text(encoding="utf-8"))
    geom = GEOSGeometry(json.dumps(data["geometry"]), srid=SRID)
    return geom  # type: ignore[return-value]


def _halves(piece: Polygon) -> list[Polygon]:
    x0, y0, x1, y1 = piece.extent
    if (x1 - x0) >= (y1 - y0):
        mid = (x0 + x1) / 2
        boxes = [(x0, y0, mid, y1), (mid, y0, x1, y1)]
    else:
        mid = (y0 + y1) / 2
        boxes = [(x0, y0, x1, mid), (x0, mid, x1, y1)]
    out: list[Polygon] = []
    for box in boxes:
        part = piece.intersection(Polygon.from_bbox(box))
        if part.geom_type == "Polygon" and not part.empty:
            part.srid = SRID
            out.append(part)  # type: ignore[arg-type]
    return out


def split_outline(outline: Polygon, count: int = WARD_COUNT) -> list[Polygon]:
    pieces: list[Polygon] = [outline]
    while len(pieces) < count:
        pieces.sort(key=lambda p: (-p.area, p.extent))
        largest = pieces.pop(0)
        halves = _halves(largest)
        if len(halves) < 2:  # cannot happen for a convex outline; keep the loop safe
            raise ValueError("outline cannot be split further")
        pieces.extend(halves)
    return sorted(pieces, key=lambda p: (-int(p.centroid.y / ROW_BAND_DEG), p.centroid.x))


def zone_codes(pieces: list[Polygon]) -> list[str]:
    """Zone code per piece (same order): three west→east bands; the east band is split north/south
    into Z3 and Z4. Positions are schematic and SAMPLE."""
    n = len(pieces)
    by_x = sorted(range(n), key=lambda i: (pieces[i].centroid.x, pieces[i].centroid.y))
    third = n // 3
    west, centre, east = by_x[:third], by_x[third : 2 * third], by_x[2 * third :]
    codes = [""] * n
    for i in west:
        codes[i] = "Z1"
    for i in centre:
        codes[i] = "Z2"
    east_by_y = sorted(east, key=lambda i: -pieces[i].centroid.y)
    half = (len(east_by_y) + 1) // 2
    for pos, i in enumerate(east_by_y):
        codes[i] = "Z3" if pos < half else "Z4"
    return codes


def ward_names(number: int) -> tuple[str, str]:
    from apps.core.i18n import bn_digits

    return f"ওয়ার্ড {bn_digits(number)}", f"Ward {number}"


def load_json(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data
