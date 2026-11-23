"""Trace DSCC ward boundaries from the zone-map PDF (Revision R1.1, R-D4).

The map (Urban Planning Dept, Nov 2026) is drawn in WGS84 / UTM zone 46N and carries a
graticule: tick marks on the frame with labels such as ``90°22'0"E`` and ``23°46'0"N``.
Method:

1. read the vector drawing with PyMuPDF (ward lines, the four colour-zone polygons, ward numbers);
2. fit a similarity transform page → UTM 46N to the graticule ticks and report the RMS error;
3. rasterise the barrier lines (ward lines + colour-zone outlines), then give every pixel to the
   ward whose number marker is nearest *by walking distance*, where crossing a barrier is costly
   (this closes the small gaps in the dashed ward lines without inventing a boundary);
4. vectorise each ward, simplify it and convert to lon/lat.

Heavy libraries (PyMuPDF, numpy, scipy) are dev-only (``requirements/dev.txt``) and imported
lazily so the production image never needs them. Nothing here touches the database.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

WGS84_A = 6378137.0
WGS84_F = 1 / 298.257223563
UTM_K0 = 0.9996
UTM46_LON0 = 93.0  # central meridian of UTM zone 46
UTM_FALSE_EASTING = 500000.0

# --- what the DSCC zone map looks like (read from the PDF itself, see docs/geo/README.md)
WARD_LINE_COLOUR = (0.05, 0.41, 0.22)  # dash-dot green "Ward Boundary" in the legend
WARD_LINE_WIDTH = 1.01
TICK_COLOUR = (0.011, 0.016, 0.017)  # graticule tick marks on the frame
TICK_WIDTH = 1.46
ZONE_FILLS: dict[str, tuple[float, float, float]] = {  # the four colour-zone polygons
    "PURPLE": (0.57, 0.18, 0.56),
    "BLUE": (0.20, 0.23, 0.59),
    "ORANGE": (0.96, 0.61, 0.18),
    "GREEN": (0.00, 0.63, 0.31),
}
MIN_ZONE_POLYGON_PT = 600  # colour-zone paths are the only filled paths this large
LEGEND_X = 2100  # ward-number markers right of this x belong to the legend, not the map
BARRIER_COST = 60.0  # walking over a ward line costs this much more than open ground
SEED_RADIUS_PX = 10
SIMPLIFY_PT = 0.5  # ~4 m at the map scale
MIN_PART_PX = 6  # drop raster specks smaller than this from a ward
MAX_RMS_M = 30.0  # prompt R1.1: georeferencing error must be below 30 m


# ----------------------------------------------------------------------------- UTM 46N maths


def _krueger() -> tuple[float, list[float], list[float]]:
    n = WGS84_F / (2 - WGS84_F)
    big_a = WGS84_A / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    alpha = [
        n / 2 - 2 * n**2 / 3 + 5 * n**3 / 16,
        13 * n**2 / 48 - 3 * n**3 / 5,
        61 * n**3 / 240,
    ]
    beta = [
        n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96,
        n**2 / 48 + n**3 / 15,
        17 * n**3 / 480,
    ]
    return big_a, alpha, beta


def utm46_forward(lon: Any, lat: Any) -> tuple[Any, Any]:
    """(lon, lat) degrees → (easting, northing) metres, UTM zone 46N (Krüger series)."""
    import numpy as np

    big_a, alpha, _ = _krueger()
    e = math.sqrt(WGS84_F * (2 - WGS84_F))
    phi = np.radians(np.asarray(lat, float))
    lam = np.radians(np.asarray(lon, float) - UTM46_LON0)
    t = np.sinh(np.arctanh(np.sin(phi)) - e * np.arctanh(e * np.sin(phi)))
    xi_p = np.arctan2(t, np.cos(lam))
    eta_p = np.arctanh(np.sin(lam) / np.sqrt(1 + t**2))
    xi = xi_p + sum(
        a * np.sin(2 * (j + 1) * xi_p) * np.cosh(2 * (j + 1) * eta_p) for j, a in enumerate(alpha)
    )
    eta = eta_p + sum(
        a * np.cos(2 * (j + 1) * xi_p) * np.sinh(2 * (j + 1) * eta_p) for j, a in enumerate(alpha)
    )
    return UTM_FALSE_EASTING + UTM_K0 * big_a * eta, UTM_K0 * big_a * xi


def utm46_inverse(easting: Any, northing: Any) -> tuple[Any, Any]:
    """(easting, northing) metres → (lon, lat) degrees, UTM zone 46N."""
    import numpy as np

    big_a, _, beta = _krueger()
    e = math.sqrt(WGS84_F * (2 - WGS84_F))
    xi = np.asarray(northing, float) / (UTM_K0 * big_a)
    eta = (np.asarray(easting, float) - UTM_FALSE_EASTING) / (UTM_K0 * big_a)
    xi_p = xi - sum(
        b * np.sin(2 * (j + 1) * xi) * np.cosh(2 * (j + 1) * eta) for j, b in enumerate(beta)
    )
    eta_p = eta - sum(
        b * np.cos(2 * (j + 1) * xi) * np.sinh(2 * (j + 1) * eta) for j, b in enumerate(beta)
    )
    chi = np.arcsin(np.sin(xi_p) / np.cosh(eta_p))
    phi = chi.copy()
    for _ in range(6):  # isometric latitude → geodetic latitude
        phi = (
            2 * np.arctan(np.exp(np.arctanh(np.sin(chi)) + e * np.arctanh(e * np.sin(phi))))
            - math.pi / 2
        )
    lam = np.arctan2(np.sinh(eta_p), np.cos(xi_p))
    return np.degrees(lam) + UTM46_LON0, np.degrees(phi)


# ----------------------------------------------------------------------------- georeferencing


@dataclass(frozen=True)
class Tick:
    """A graticule tick: a page point that lies on meridian ``lon`` or parallel ``lat``."""

    x: float
    y: float
    lon: float | None = None
    lat: float | None = None


@dataclass
class GeoRef:
    """Similarity transform page (pt, y down) → UTM 46N (m): scale, rotation, translation."""

    scale: float
    rotation: float
    east: float
    north: float
    rms_m: float = 0.0
    max_m: float = 0.0
    residuals_m: list[float] = field(default_factory=list)

    def to_utm(self, x: Any, y: Any) -> tuple[Any, Any]:
        import numpy as np

        x, y = np.asarray(x, float), np.asarray(y, float)
        c, s = math.cos(self.rotation), math.sin(self.rotation)
        return (
            self.east + self.scale * (c * x + s * y),
            self.north + self.scale * (s * x - c * y),  # page y points down
        )

    def to_lonlat(self, x: Any, y: Any) -> tuple[Any, Any]:
        return utm46_inverse(*self.to_utm(x, y))


def _tick_residuals(params: Sequence[float], ticks: Sequence[Tick]) -> list[float]:
    ref = GeoRef(params[0], params[1], params[2], params[3])
    out: list[float] = []
    for t in ticks:
        lon, lat = ref.to_lonlat(t.x, t.y)
        if t.lon is not None:
            out.append(float(lon - t.lon) * 111320.0 * math.cos(math.radians(float(lat))))
        elif t.lat is not None:
            out.append(float(lat - t.lat) * 110574.0)
    return out


def fit_georef(
    ticks: Sequence[Tick], *, guess_lonlat: tuple[float, float] = (90.4, 23.7)
) -> GeoRef:
    """Least-squares similarity fit; returns it with the RMS and max error in metres."""
    from scipy.optimize import least_squares

    if (
        len(ticks) < 4
        or not any(t.lon is not None for t in ticks)
        or not any(t.lat is not None for t in ticks)
    ):
        raise ValueError("need at least 4 graticule ticks, with both meridians and parallels")
    cx = sum(t.x for t in ticks) / len(ticks)
    cy = sum(t.y for t in ticks) / len(ticks)
    e0, n0 = utm46_forward(*guess_lonlat)
    q0 = [8.2, 0.0, float(e0) - 8.2 * cx, float(n0) + 8.2 * cy]
    sol = least_squares(lambda q: _tick_residuals(q, ticks), q0, x_scale=[1, 0.01, 1000, 1000])
    ref = GeoRef(float(sol.x[0]), float(sol.x[1]), float(sol.x[2]), float(sol.x[3]))
    res = _tick_residuals(sol.x, ticks)
    ref.residuals_m = [round(r, 2) for r in res]
    ref.rms_m = math.sqrt(sum(r * r for r in res) / len(res))
    ref.max_m = max(abs(r) for r in res)
    return ref


_DMS = re.compile(r"(\d+)°\s*(\d+)'\s*(\d+)\"")


def parse_dms(text: str) -> float | None:
    """``90°22'0"E`` → 90.3666…; ``None`` when the text is not a degree label."""
    m = _DMS.search(text)
    if not m:
        return None
    d, mi, s = (int(g) for g in m.groups())
    return d + mi / 60 + s / 3600


# ----------------------------------------------------------------------------- PDF extraction


@dataclass
class MapVectors:
    ticks: list[Tick]
    ward_lines: list[list[tuple[float, float]]]
    zone_rings: dict[str, list[tuple[float, float]]]
    ward_markers: dict[int, tuple[float, float]]


def _near(a: Sequence[float] | None, b: Sequence[float], tol: float = 0.02) -> bool:
    return (
        a is not None
        and len(a) == len(b)
        and all(abs(x - y) < tol for x, y in zip(a, b, strict=True))
    )


def _bezier(p0: Any, p1: Any, p2: Any, p3: Any, steps: int = 8) -> list[tuple[float, float]]:
    pts = []
    for i in range(1, steps + 1):
        t = i / steps
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t**2, t**3
        pts.append(
            (
                a * p0.x + b * p1.x + c * p2.x + d * p3.x,
                a * p0.y + b * p1.y + c * p2.y + d * p3.y,
            )
        )
    return pts


def _chain(items: Iterable[Any]) -> list[list[tuple[float, float]]]:
    """Join consecutive line/curve items of one PDF path into polylines."""
    parts: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    for it in items:
        if it[0] == "l":
            start, seg = it[1], [(it[2].x, it[2].y)]
        elif it[0] == "c":
            start, seg = it[1], _bezier(it[1], it[2], it[3], it[4])
        else:
            continue
        if not cur or math.hypot(cur[-1][0] - start.x, cur[-1][1] - start.y) > 1e-6:
            if len(cur) > 1:
                parts.append(cur)
            cur = [(start.x, start.y)]
        cur.extend(seg)
    if len(cur) > 1:
        parts.append(cur)
    return parts


def read_map(pdf_path: Path) -> MapVectors:
    """Pull ward lines, colour-zone polygons, ward-number markers and graticule ticks."""
    import pymupdf

    if not pdf_path.is_file():
        raise ValueError(f"no such file: {pdf_path}")
    try:
        page = pymupdf.open(str(pdf_path))[0]
    except Exception as exc:  # PyMuPDF raises its own error classes for broken PDFs
        raise ValueError(f"cannot read {pdf_path}: {exc}") from exc
    ward_lines: list[list[tuple[float, float]]] = []
    zone_rings: dict[str, list[tuple[float, float]]] = {}
    tick_marks: list[tuple[float, float, float, float]] = []
    for d in page.get_drawings():
        kind = d["type"]
        if (
            kind == "s"
            and _near(d.get("color"), WARD_LINE_COLOUR)
            and abs(d["width"] - WARD_LINE_WIDTH) < 0.05
        ):
            ward_lines.extend(_chain(d["items"]))
        elif (
            kind == "s"
            and _near(d.get("color"), TICK_COLOUR)
            and abs(d["width"] - TICK_WIDTH) < 0.05
        ):
            if len(d["items"]) == 1 and d["items"][0][0] == "l":
                p, q = d["items"][0][1], d["items"][0][2]
                tick_marks.append((p.x, p.y, q.x, q.y))
        elif kind == "fs" and min(d["rect"].width, d["rect"].height) > MIN_ZONE_POLYGON_PT:
            for name, fill in ZONE_FILLS.items():
                if _near(d.get("fill"), fill):
                    parts = _chain(d["items"])
                    zone_rings[name] = max(parts, key=len)
    if set(zone_rings) != set(ZONE_FILLS):
        raise ValueError(
            f"colour-zone polygons not found for {sorted(set(ZONE_FILLS) - set(zone_rings))}"
        )
    markers = _ward_markers(page)
    return MapVectors(_graticule_ticks(page, tick_marks), ward_lines, zone_rings, markers)


def _ward_markers(page: Any) -> dict[int, tuple[float, float]]:
    out: dict[int, tuple[float, float]] = {}
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                text = span["text"].strip()
                if text.isdigit() and 1 <= int(text) <= 75 and span["color"] == 0xFFFFFF:
                    x0, y0, x1, y1 = span["bbox"]
                    if x1 < LEGEND_X:
                        out[int(text)] = ((x0 + x1) / 2, (y0 + y1) / 2)
    return out


def _graticule_ticks(page: Any, marks: list[tuple[float, float, float, float]]) -> list[Tick]:
    """Ticks on the frame, labelled from the nearest degree text (bottom/top: E, left: N)."""
    spans: list[tuple[float, float, float, float, str]] = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                spans.append((*span["bbox"], span["text"]))
    ticks: list[Tick] = []
    for x0, y0, x1, y1 in marks:
        vertical = abs(x0 - x1) < 0.5
        on_frame = (vertical and (min(y0, y1) > 1600 or max(y0, y1) < 55)) or (
            not vertical and abs(y0 - y1) < 0.5 and max(x0, x1) < 55
        )
        if not on_frame:
            continue
        if vertical and (y0 > 1000 or y1 > 1000):  # bottom: label sits just below, same x
            x = (x0 + x1) / 2
            text = next(
                (t for a, b, c, d, t in spans if b > 1590 and a - 5 <= x <= c + 5 and "E" in t), ""
            )
            lon = parse_dms(text)
            if lon is not None:
                ticks.append(Tick(x, max(y0, y1) - 2.5, lon=lon))
        elif vertical:  # top frame
            x = (x0 + x1) / 2
            text = next(
                (t for a, b, c, d, t in spans if d < 70 and a - 5 <= x <= c + 5 and "E" in t), ""
            )
            lon = parse_dms(text)
            if lon is not None:
                ticks.append(Tick(x, min(y0, y1) + 2.5, lon=lon))
        else:  # left frame: rotated label, characters stored bottom-up per span
            y = (y0 + y1) / 2
            chars = sorted(
                ((b, t) for a, b, c, d, t in spans if c < 70 and y - 60 <= (b + d) / 2 <= y + 60),
                reverse=True,
            )
            text = "".join(t[::-1] for _, t in chars)
            lat = parse_dms(text)
            if lat is not None:
                ticks.append(Tick(max(x0, x1) - 2.5, y, lat=lat))
    return ticks


# ----------------------------------------------------------------------------- partition


def _raster_polygon(
    draw: Any, ring: Sequence[tuple[float, float]], to_px: Callable[..., Any], fill: int
) -> None:
    draw.polygon([to_px(p) for p in ring], fill=fill, outline=fill, width=2)


def partition_wards(
    vectors: MapVectors,
    *,
    px_per_pt: float = 1.0,
    margin_pt: float = 6.0,
) -> tuple[Any, tuple[float, float], float]:
    """Return ``(labels, (x0, y0), px_per_pt)``: an int16 raster, ward number per pixel (0 = outside
    DSCC). Pixel (r, c) is page point ``(x0 + c/px_per_pt, y0 + r/px_per_pt)``."""
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra

    xs = [p[0] for ring in vectors.zone_rings.values() for p in ring]
    ys = [p[1] for ring in vectors.zone_rings.values() for p in ring]
    x0, y0 = min(xs) - margin_pt, min(ys) - margin_pt
    width = int((max(xs) + margin_pt - x0) * px_per_pt) + 1
    height = int((max(ys) + margin_pt - y0) * px_per_pt) + 1

    def to_px(pt: tuple[float, float]) -> tuple[float, float]:
        return ((pt[0] - x0) * px_per_pt, (pt[1] - y0) * px_per_pt)

    inside_im = Image.new("L", (width, height), 0)
    barrier_im = Image.new("L", (width, height), 0)
    d_in, d_bar = ImageDraw.Draw(inside_im), ImageDraw.Draw(barrier_im)
    for ring in vectors.zone_rings.values():
        _raster_polygon(d_in, ring, to_px, 1)
        d_bar.line([to_px(p) for p in ring], fill=1, width=3)
    for line in vectors.ward_lines:
        d_bar.line([to_px(p) for p in line], fill=1, width=3)
    inside = np.array(inside_im) > 0
    barrier = np.array(barrier_im) > 0

    index = -np.ones((height, width), np.int64)
    n = int(inside.sum())
    index[inside] = np.arange(n)
    step_cost = np.where(barrier, BARRIER_COST, 1.0)
    rows: list[Any] = []
    cols: list[Any] = []
    weights: list[Any] = []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        r, c = np.nonzero(inside[: height - dy, max(0, -dx) : width - max(0, dx)])
        c = c + max(0, -dx)
        r2, c2 = r + dy, c + dx
        ok = inside[r2, c2]
        a, b = index[r[ok], c[ok]], index[r2[ok], c2[ok]]
        length = math.hypot(dy, dx)
        rows += [a, b]
        cols += [b, a]
        weights += [length * step_cost[r2[ok], c2[ok]], length * step_cost[r[ok], c[ok]]]
    graph = coo_matrix(
        (np.concatenate(weights), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)
    ).tocsr()

    sources: dict[int, int] = {}
    for number, pt in vectors.ward_markers.items():
        px_x, px_y = to_px(pt)
        node = int(index[round(px_y), round(px_x)])
        if node < 0:
            raise ValueError(f"ward {number}: number marker lies outside the DSCC outline")
        sources[node] = number
    if len(sources) != len(vectors.ward_markers):
        raise ValueError("two ward markers fall on the same pixel")
    _, _, origin = dijkstra(
        graph, directed=True, indices=list(sources), min_only=True, return_predecessors=True
    )
    number_at = np.zeros(n, np.int16)
    for node, number in sources.items():
        number_at[node] = number
    labels = np.zeros((height, width), np.int16)
    labels[inside] = np.where(origin >= 0, number_at[np.clip(origin, 0, n - 1)], 0)
    return labels, (x0, y0), px_per_pt


# ----------------------------------------------------------------------------- vectorise


def _row_runs(mask: Any) -> list[tuple[int, int, int]]:
    import numpy as np

    runs: list[tuple[int, int, int]] = []
    padded = np.pad(mask.astype(np.int8), ((0, 0), (1, 1)))
    diff = np.diff(padded, axis=1)
    for r in range(mask.shape[0]):
        starts = np.nonzero(diff[r] == 1)[0]
        ends = np.nonzero(diff[r] == -1)[0]
        runs.extend((r, int(s), int(e)) for s, e in zip(starts, ends, strict=True))
    return runs


def ward_polygons_lonlat(
    labels: Any,
    origin: tuple[float, float],
    px_per_pt: float,
    georef: GeoRef,
    *,
    simplify_pt: float = SIMPLIFY_PT,
) -> dict[int, Any]:
    """Vectorise each ward raster to a GEOS MultiPolygon in lon/lat (SRID 4326)."""
    import numpy as np
    from django.contrib.gis.geos import MultiPolygon, Polygon

    x0, y0 = origin
    out: dict[int, Any] = {}
    for number in sorted(int(v) for v in np.unique(labels) if v):
        mask = labels == number
        # merge identical runs on consecutive rows into taller boxes (fewer pieces to union)
        runs = _row_runs(mask)
        merged: dict[tuple[int, int], list[int]] = {}
        boxes = []
        for r, s, e in runs:
            key = (s, e)
            if key in merged and merged[key][1] == r:
                merged[key][1] = r + 1
            else:
                if key in merged:
                    boxes.append((s, merged[key][0], e, merged[key][1]))
                merged[key] = [r, r + 1]
        boxes += [(s, r0, e, r1) for (s, e), (r0, r1) in merged.items()]
        polys = [Polygon.from_bbox((s, r0, e, r1)) for s, r0, e, r1 in boxes]
        union: Any = MultiPolygon(*polys).unary_union
        parts: list[Any] = list(union) if union.geom_type == "MultiPolygon" else [union]
        parts = [p for p in parts if p.area >= MIN_PART_PX]
        geom: Any = MultiPolygon(*parts).simplify(simplify_pt * px_per_pt, preserve_topology=True)
        pieces = []
        for poly in geom if geom.geom_type == "MultiPolygon" else [geom]:
            rings = []
            for ring in poly:
                arr = np.array(ring.coords)
                lon, lat = georef.to_lonlat(x0 + arr[:, 0] / px_per_pt, y0 + arr[:, 1] / px_per_pt)
                rings.append(
                    [
                        (round(float(a), 6), round(float(b), 6))
                        for a, b in zip(lon, lat, strict=True)
                    ]
                )
            pieces.append(Polygon(*rings, srid=4326))
        out[number] = MultiPolygon(*pieces, srid=4326)
    return out


def trace_pdf(pdf_path: Path) -> tuple[dict[int, Any], GeoRef, MapVectors]:
    """Whole pipeline: PDF → ``({ward number: MultiPolygon in lon/lat}, georef, vectors)``."""
    vectors = read_map(pdf_path)
    georef = fit_georef(vectors.ticks)
    if georef.rms_m >= MAX_RMS_M:
        raise ValueError(f"georeferencing RMS {georef.rms_m:.1f} m is not below {MAX_RMS_M:.0f} m")
    labels, origin, scale = partition_wards(vectors)
    return ward_polygons_lonlat(labels, origin, scale, georef), georef, vectors
