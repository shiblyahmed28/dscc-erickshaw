"""R1.2: extracting place labels from the zone-map PDF into a draft Excel (synthetic inputs)."""

import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from openpyxl import load_workbook

from apps.geo import map_labels as ml
from apps.geo import tracing
from apps.geo.models import Ward

pymupdf = pytest.importorskip("pymupdf")  # dev-only dependency (requirements/dev.txt)


def chars(text, *, x0=100.0, y0=100.0, step=4.0, size=6.0, dx=1.0, dy=0.0, colour=0x231F20):
    """Characters laid out along a direction, one per ``step`` points."""
    return [
        ml.Char(c, x0 + i * step * dx, y0 + i * step * dy, size, colour, dx, dy)
        for i, c in enumerate(text)
    ]


def test_forward_text_keeps_its_order():
    text, angle = ml.run_text(chars("Azimpur"))
    assert text == "Azimpur" and angle == pytest.approx(0)


def test_text_stored_back_to_front_is_reversed_into_reading_order():
    stored = chars("Azimpur")[::-1]  # stream order is the reverse of reading order
    text, _ = ml.run_text(stored)
    assert text == "Azimpur"
    slanted = chars("Hazaribag", dx=0.94, dy=-0.34)[::-1]
    text, angle = ml.run_text(slanted)
    assert text == "Hazaribag" and angle == pytest.approx(-19.9, abs=0.2)


def test_runs_split_where_characters_jump_apart_or_change_size():
    a = chars("Azimpur")
    b = chars("Lalbagh", x0=400.0)
    c = chars("Big", x0=140.0, size=12.0)
    assert [len(r) for r in ml.runs(a + b)] == [7, 7]
    assert [len(r) for r in ml.runs(a + c)] == [7, 3]


def test_stacked_lines_merge_into_one_label_but_far_ones_do_not():
    one = ml.Label("Pagla Sewage", 1357, 1444, 7, 0)
    two = ml.Label("Treatment Plant", 1358, 1453, 7, 0)
    far = ml.Label("Shyampur", 1119, 1390, 7, 0)
    merged = ml._merge_stacked([one, two, far])
    assert sorted(m.text for m in merged) == ["Pagla Sewage Treatment Plant", "Shyampur"]
    assert next(m for m in merged if m.parts == 2).text.startswith("Pagla")


@pytest.mark.parametrize(
    "text",
    ["Motijheel", "Dakkhin Moushundi", "Azimpur Colony", "Green Model Town", "Shyampur"],
)
def test_real_place_names_are_kept(text):
    assert ml.is_area_label(text)


@pytest.mark.parametrize(
    "text",
    [
        "Minto Road", "Dhaka-Chattogram Hwy", "Buriganga River", "Narayanganj Upazila",
        "DNCC Ward No. 26", "Zone 01", "90°30'0\"E", "12", "A", "R.F. 1:23,500", "Dolai Khal",
        "Kalabagan Lane", "Shahid Syed Nazrul Islam Sharani", "Gulistan Flyover",
    ],
)  # fmt: skip
def test_roads_rivers_wards_numbers_and_graticule_are_dropped(text):
    assert not ml.is_area_label(text)


def test_confidence_prefers_short_clear_names_and_penalises_landmarks_and_fragments():
    plain = ml.confidence(ml.Label("Dhanmondi", 0, 0, 7, 0))
    landmark = ml.confidence(ml.Label("Dhaka Medical College Hospital", 0, 0, 6, 0))
    fragment = ml.confidence(ml.Label("Azi", 0, 0, 6, 0))
    slanted = ml.confidence(ml.Label("Dhanmondi", 0, 0, 7, 40))
    assert plain > slanted > landmark and plain > fragment
    assert all(0 < v < 1 for v in (plain, landmark, fragment, slanted))


class Flat:
    """A georeference stand-in: page (x, y) → lon = 90 + x/1000, lat = 23 + y/1000."""

    def to_lonlat(self, x, y):
        return 90 + x / 1000, 23 + y / 1000


def test_draft_rows_place_labels_find_the_ward_and_keep_the_best_duplicate():
    labels = [
        ml.Label("Azimpur", 100, 200, 7, 0),
        ml.Label("AZIMPUR", 100, 210, 6, 0),  # same ward, same name: best one kept
        ml.Label("Lalbagh", 900, 900, 7, 0),  # outside every ward
        ml.Label("Hazaribag", 150, 220, 7, 0),
    ]
    rows = ml.draft_rows(labels, Flat(), lambda lon, lat: 15 if lon < 90.5 else None)
    assert [(r.ward_no, r.name_en) for r in rows] == [
        (15, "Azimpur"),
        (15, "Hazaribag"),
        (None, "Lalbagh"),
    ]
    assert rows[0].lon == pytest.approx(90.1) and rows[0].lat == pytest.approx(23.2)
    assert rows[0].confidence >= 0.5


def test_the_draft_excel_has_the_columns_a_readme_and_is_sorted_by_ward(tmp_path):
    rows = [
        ml.DraftRow(None, "Outside", 0.4, 23.7, 90.4),
        ml.DraftRow(16, "Kalabagan", 0.8, 23.71, 90.38),
        ml.DraftRow(15, "Azimpur", 0.7, 23.72, 90.39),
    ]
    out = tmp_path / "sub" / "draft.xlsx"
    ml.write_draft_xlsx(sorted(rows, key=lambda r: (r.ward_no is None, r.ward_no or 0)), out)
    wb = load_workbook(out)
    ws = wb["areas_draft"]
    assert [c.value for c in ws[1]] == ["ward_no", "name_en", "confidence", "lat", "lon"]
    assert [r[1].value for r in ws.iter_rows(min_row=2)] == ["Azimpur", "Kalabagan", "Outside"]
    assert ws.freeze_panes == "A2" and "README" in wb.sheetnames


def make_pdf(path, words):
    doc = pymupdf.open()
    page = doc.new_page(width=800, height=600)
    for text, x, y, size in words:
        page.insert_text((x, y), text, fontsize=size)
    doc.save(str(path))


def test_labels_are_read_from_a_real_pdf_and_filtered(tmp_path):
    pdf = tmp_path / "m.pdf"
    make_pdf(
        pdf,
        [
            ("Motijheel", 100, 100, 8),
            ("Minto Road", 100, 200, 8),
            ("Zone 05", 100, 300, 8),
            ("Legend text", 700, 400, 8),
            ("Gulistan", 300, 500, 8),
        ],
    )
    found = {lb.text for lb in ml.extract_labels(pdf)}
    assert {"Motijheel", "Gulistan"} <= found
    assert "Minto Road" not in found and "Zone 05" not in found
    with pytest.raises(ValueError, match="no such file"):
        ml.extract_labels(tmp_path / "missing.pdf")


@pytest.mark.django_db
def test_the_command_writes_the_draft_and_never_imports(seeded, tmp_path, monkeypatch):
    pdf = tmp_path / "m.pdf"
    make_pdf(pdf, [("Motijheel", 100, 100, 8), ("Gulistan", 300, 300, 8)])
    ward = Ward.objects.get(number=7)
    cx, cy = ward.boundary.point_on_surface.coords

    class Ref:
        rms_m = 0.5

        def to_lonlat(self, x, y):  # everything lands in the middle of ward 7
            return cx, cy

    monkeypatch.setattr(tracing, "read_map", lambda _p: tracing.MapVectors([], [], {}, {}))
    monkeypatch.setattr(tracing, "fit_georef", lambda _t: Ref())
    out = io.StringIO()
    xlsx = tmp_path / "draft.xlsx"
    call_command("extract_areas_from_map", pdf=pdf, out=xlsx, stdout=out)
    ws = load_workbook(xlsx)["areas_draft"]
    assert {(r[0].value, r[1].value) for r in ws.iter_rows(min_row=2)} == {
        (ward.number, "Motijheel"),
        (ward.number, "Gulistan"),
    }
    assert "extract_areas_from_map:" in out.getvalue()
    from apps.geo.models import Area

    assert Area.objects.count() == 0  # a person reviews the draft first


@pytest.mark.django_db
def test_the_command_needs_wards_and_a_readable_pdf(tmp_path):
    with pytest.raises(CommandError, match="seed_geo"):
        call_command("extract_areas_from_map", pdf=tmp_path / "x.pdf", out=tmp_path / "o.xlsx")
