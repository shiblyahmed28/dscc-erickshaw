"""Extract place labels from the DSCC zone-map PDF for the areas draft (R1.2, R-D6).

The map's text is stored char by char, often as text on a path and **in reverse stream order**
(``d a o R`` for "Road"). A label is therefore a run of consecutive characters that stay close
together; the run is reversed when the characters move against the text direction. Runs are merged
into multi-line labels, obvious non-areas (roads, rivers, wards, legend, graticule…) are dropped,
and each label gets a confidence. Nothing here writes to the database: the result goes to a draft
Excel that a person corrects before importing (never imported automatically).

PyMuPDF is a dev-only dependency (imported lazily).
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LEGEND_X = 2100  # the legend, title block and ward list sit right of / below the map
MAX_GAP_EM = 2.6  # characters further apart than this many font sizes start a new run
LINE_GAP_EM = 1.7  # stacked lines closer than this (in font sizes) belong to one label
LABEL_COLOURS_SKIP = {0xFFFFFF}  # white = ward numbers and legend text on dark fills

# Words that make a label a road, water body, administrative or other non-area label.
_NON_AREA = re.compile(
    r"""\b(
        road|rd|lane|ln|sarani|sharani|avenue|ave|street|st|path|highway|hwy|flyover|bridge|
        circular|link|bypass|expressway|crossing|chowrasta|tunnel|
        river|canal|khal|lake|jheel|pond|
        upazila|district|dncc|ward|zone|city\s+corporation|dscc|
        station|substation|plant|
        n|s|e|w|north|south|east|west|scale|legend|meters|boundary|prepared|survey
    )\b""",
    re.I | re.X,
)
_JUNK = re.compile(r"^[\W\d_]*$|°|^[A-Za-z]$|^\d+[/.\-]\w*$")


@dataclass(frozen=True)
class Char:
    c: str
    x: float
    y: float
    size: float
    colour: int
    dx: float  # text direction of the char's line
    dy: float


@dataclass
class Label:
    text: str
    x: float
    y: float
    size: float
    angle: float
    parts: int = 1
    reasons: list[str] = field(default_factory=list)


def _chars(page: Any) -> list[list[Char]]:
    """Characters per text block, in stream order."""
    blocks: list[list[Char]] = []
    for block in page.get_text("rawdict")["blocks"]:
        run: list[Char] = []
        for line in block.get("lines", []):
            dx, dy = line["dir"]
            for span in line["spans"]:
                for ch in span["chars"]:
                    ox, oy = ch["origin"]
                    run.append(Char(ch["c"], ox, oy, span["size"], span["color"], dx, dy))
        if run:
            blocks.append(run)
    return blocks


def runs(chars: Sequence[Char]) -> list[list[Char]]:
    """Split stream-ordered characters where the next one is far from the previous."""
    out: list[list[Char]] = []
    cur: list[Char] = []
    for ch in chars:
        if cur:
            prev = cur[-1]
            gap = math.hypot(ch.x - prev.x, ch.y - prev.y)
            if gap > MAX_GAP_EM * max(ch.size, prev.size) or abs(ch.size - prev.size) > 0.6:
                out.append(cur)
                cur = []
        cur.append(ch)
    if cur:
        out.append(cur)
    return out


def run_text(run: Sequence[Char]) -> tuple[str, float]:
    """The run's text in reading order, and its angle in degrees."""
    ex = sum(c.dx for c in run) / len(run)
    ey = sum(c.dy for c in run) / len(run)
    norm = math.hypot(ex, ey) or 1.0
    ex, ey = ex / norm, ey / norm
    travel = (run[-1].x - run[0].x) * ex + (run[-1].y - run[0].y) * ey
    ordered = list(run)
    if len(run) > 1 and travel < 0:  # stored back to front
        ordered.reverse()
    text = "".join(c.c for c in ordered)
    return re.sub(r"\s+", " ", text).strip(), math.degrees(math.atan2(ey, ex))


def _merge_stacked(labels: list[Label]) -> list[Label]:
    labels = sorted(labels, key=lambda lb: (round(lb.size), lb.x, lb.y))
    merged: list[Label] = []
    used = [False] * len(labels)
    for i, a in enumerate(labels):
        if used[i]:
            continue
        used[i] = True
        group = [a]
        grew = True
        while grew:
            grew = False
            for j, b in enumerate(labels):
                if used[j] or abs(b.size - a.size) > 0.6 or abs(b.angle - a.angle) > 8:
                    continue
                last = group[-1]
                if (
                    abs(b.x - last.x) <= 0.5 * a.size * 4
                    and 0 < b.y - last.y <= LINE_GAP_EM * a.size
                    and abs(b.angle) < 8
                ):
                    group.append(b)
                    used[j] = True
                    grew = True
        text = " ".join(g.text for g in sorted(group, key=lambda g: g.y))
        merged.append(
            Label(
                text,
                sum(g.x for g in group) / len(group),
                sum(g.y for g in group) / len(group),
                a.size,
                a.angle,
                len(group),
            )
        )
    return merged


def is_area_label(text: str) -> bool:
    t = text.strip()
    if len(t) < 3 or _JUNK.search(t) or not re.search(r"[A-Za-z]{3}", t):
        return False
    return not _NON_AREA.search(t)


def extract_labels(pdf_path: Path) -> list[Label]:
    """All candidate area labels on the map (left of the legend), merged and filtered."""
    import pymupdf

    if not pdf_path.is_file():
        raise ValueError(f"no such file: {pdf_path}")
    page = pymupdf.open(str(pdf_path))[0]
    found: list[Label] = []
    for block in _chars(page):
        for run in runs(block):
            if run[0].colour in LABEL_COLOURS_SKIP or run[0].x > LEGEND_X:
                continue
            text, angle = run_text(run)
            if not text:
                continue
            x = sum(c.x for c in run) / len(run)
            y = sum(c.y for c in run) / len(run)
            found.append(Label(text, x, y, run[0].size, angle))
    return [lb for lb in _merge_stacked(found) if is_area_label(lb.text)]


# ---------------------------------------------------------------- confidence and ward assignment

_LANDMARK = re.compile(
    r"\b(hospital|college|school|university|hall|graveyard|cemetery|mosque|masjid|mandir|park|"
    r"stadium|market|colony|block|sector|mills?|office|bank|club|institute|centre|center|"
    r"substation|garden|ground|court|bhaban|bhaban)\b",
    re.I,
)


def confidence(label: Label) -> float:
    """0-1 guess that the label is a mahalla/area name (the human corrects the draft)."""
    text = label.text
    score = 0.6
    words = text.split()
    if len(words) > 3:
        score -= 0.2
    if _LANDMARK.search(text):
        score -= 0.25  # a landmark inside an area, not an area
    if text[:1].islower():
        score -= 0.3  # starts mid-word: the rest of the label was cut off
    if len(text) < 5:
        score -= 0.25  # probably a truncated fragment
    if label.parts > 1:
        score -= 0.05
    if abs(label.angle) > 15:
        score -= 0.1  # slanted labels are mostly road or river names
    if re.search(r"[(),&]", text):
        score -= 0.1
    if label.size >= 7:
        score += 0.15  # bigger type is used for named localities
    return round(max(0.05, min(0.95, score)), 2)


@dataclass
class DraftRow:
    ward_no: int | None
    name_en: str
    confidence: float
    lat: float
    lon: float


def draft_rows(
    labels: Sequence[Label],
    georef: Any,
    ward_of: Any,
) -> list[DraftRow]:
    """Place every label on the ground (``georef.to_lonlat``), find its ward with
    ``ward_of(lon, lat) -> int | None`` and drop repeated names inside one ward (best kept)."""
    best: dict[tuple[int | None, str], DraftRow] = {}
    for lb in labels:
        lon, lat = georef.to_lonlat(lb.x, lb.y)
        lon, lat = float(lon), float(lat)
        ward = ward_of(lon, lat)
        row = DraftRow(ward, lb.text, confidence(lb), round(lat, 6), round(lon, 6))
        key = (ward, lb.text.lower())
        if key not in best or best[key].confidence < row.confidence:
            best[key] = row
    return sorted(best.values(), key=lambda r: (r.ward_no is None, r.ward_no or 0, r.name_en))


def write_draft_xlsx(rows: Sequence[DraftRow], out: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    if ws is None:
        raise RuntimeError("no active sheet")
    ws.title = "areas_draft"
    ws.append(["ward_no", "name_en", "confidence", "lat", "lon"])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for r in rows:
        ws.append([r.ward_no, r.name_en, r.confidence, r.lat, r.lon])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for col, width in zip("ABCDE", (9, 40, 12, 11, 11), strict=True):
        ws.column_dimensions[col].width = width
    note = wb.create_sheet("README")
    note.append(["DRAFT extracted from the DSCC zone map. Correct it, then import it as areas."])
    note.append(["ward_no empty = the label lies outside every ward. confidence is a 0-1 guess."])
    note.append(
        ["Delete rows that are not areas (landmarks, roads). Add name_bn where you know it."]
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
