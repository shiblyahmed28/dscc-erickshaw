"""R1.1: georeferencing and ward tracing (synthetic inputs; the real PDF run is documented in
docs/geo/README.md and its result is checked in test_dscc_geography)."""

import io
import json
import math

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.geo import tracing
from apps.geo.tracing import GeoRef, MapVectors, Tick

np = pytest.importorskip("numpy")  # dev-only dependency (requirements/dev.txt)
pytest.importorskip("scipy")


def make_ticks(ref: GeoRef) -> list[Tick]:
    """Ticks a perfect map would have: where meridians/parallels meet the frame."""
    ticks: list[Tick] = []
    for lon in (90.36, 90.40, 90.44):
        for lat in (23.64, 23.80):
            e, n = tracing.utm46_forward(lon, lat)
            ticks.append(Tick(*_page(ref, e, n), lon=lon))
    for lat in (23.66, 23.72, 23.78):
        e, n = tracing.utm46_forward(90.34, lat)
        ticks.append(Tick(*_page(ref, e, n), lat=lat))
    return ticks


def _page(ref: GeoRef, e: float, n: float) -> tuple[float, float]:
    """Inverse of GeoRef.to_utm for a similarity transform."""
    c, s = math.cos(ref.rotation), math.sin(ref.rotation)
    a, b = (e - ref.east) / ref.scale, (n - ref.north) / ref.scale
    return (c * a + s * b, s * a - c * b)


TRUE = GeoRef(scale=8.19, rotation=0.0006, east=229200.0, north=2632900.0)


def test_utm46_round_trip_and_known_point():
    e, n = tracing.utm46_forward(90.4, 23.7)
    lon, lat = tracing.utm46_inverse(e, n)
    assert float(lon) == pytest.approx(90.4, abs=1e-9) and float(lat) == pytest.approx(
        23.7, abs=1e-9
    )


def test_utm46_agrees_with_gdal_within_a_centimetre():
    gdal_pt: Point = Point(90.4, 23.7, srid=4326).transform(32646, clone=True)  # type: ignore[assignment]
    e, n = tracing.utm46_forward(90.4, 23.7)
    assert float(e) == pytest.approx(gdal_pt.x, abs=0.01)
    assert float(n) == pytest.approx(gdal_pt.y, abs=0.01)


def test_parse_dms():
    assert tracing.parse_dms("90°22'0\"E") == pytest.approx(90 + 22 / 60)
    assert tracing.parse_dms("23°46'0\"N") == pytest.approx(23 + 46 / 60)
    assert tracing.parse_dms("Ward No. 7") is None


def test_the_fit_recovers_a_known_transform_and_reports_the_rms():
    ref = tracing.fit_georef(make_ticks(TRUE))
    assert ref.scale == pytest.approx(TRUE.scale, rel=1e-6)
    assert ref.east == pytest.approx(TRUE.east, abs=0.05) and ref.north == pytest.approx(
        TRUE.north, abs=0.05
    )
    assert ref.rms_m < 0.05 and ref.max_m < 0.05 and len(ref.residuals_m) == 9


def test_noisy_ticks_raise_the_rms_but_stay_below_the_limit():
    rng = np.random.default_rng(1)
    ticks = [
        Tick(t.x + float(rng.normal(0, 1.0)), t.y + float(rng.normal(0, 1.0)), t.lon, t.lat)
        for t in make_ticks(TRUE)
    ]
    ref = tracing.fit_georef(ticks)
    assert 1.0 < ref.rms_m < tracing.MAX_RMS_M  # ~1 pt = ~8 m noise


def test_too_few_or_one_sided_ticks_are_refused():
    with pytest.raises(ValueError):
        tracing.fit_georef(make_ticks(TRUE)[:3])
    with pytest.raises(ValueError):
        tracing.fit_georef([t for t in make_ticks(TRUE) if t.lon is not None])


def square(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]


def test_partition_splits_a_zone_at_a_ward_line_and_closes_a_gap():
    ring = square(0, 0, 100, 60)
    # ward line from the top almost to the bottom: a 6-point gap at the bottom must be bridged
    vectors = MapVectors(
        ticks=[],
        ward_lines=[[(50, 0), (50, 54)]],
        zone_rings={"PURPLE": ring, "BLUE": square(200, 0, 210, 10)},
        ward_markers={1: (20.0, 30.0), 2: (80.0, 30.0), 3: (205.0, 5.0)},
    )
    labels, (x0, y0), scale = tracing.partition_wards(vectors, margin_pt=2)
    px = lambda x, y: labels[int((y - y0) * scale), int((x - x0) * scale)]  # noqa: E731
    assert (px(10, 10), px(90, 10), px(205, 5)) == (1, 2, 3)
    assert px(30, 58) == 1 and px(70, 58) == 2  # through the gap the split continues at the middle
    assert px(150, 30) == 0  # outside every zone
    left = float((labels == 1).sum())
    right = float((labels == 2).sum())
    assert left == pytest.approx(right, rel=0.1)


def test_a_marker_outside_the_outline_is_an_error():
    vectors = MapVectors([], [], {"PURPLE": square(0, 0, 50, 50)}, {1: (500.0, 500.0)})
    with pytest.raises((ValueError, IndexError)):
        tracing.partition_wards(vectors)


def test_polygons_are_valid_and_in_lonlat():
    ring = square(0, 0, 100, 60)
    vectors = MapVectors(
        [], [[(50, 0), (50, 60)]], {"PURPLE": ring}, {1: (20.0, 30.0), 2: (80.0, 30.0)}
    )
    labels, origin, scale = tracing.partition_wards(vectors, margin_pt=2)
    e, n = tracing.utm46_forward(90.4, 23.7)
    ref = GeoRef(scale=8.19, rotation=0.0, east=float(e), north=float(n))
    polys = tracing.ward_polygons_lonlat(labels, origin, scale, ref)
    assert sorted(polys) == [1, 2]
    for geom in polys.values():
        assert geom.valid and geom.srid == 4326
        x0, y0, x1, y1 = geom.extent
        assert 90.39 < x0 < x1 < 90.42 and 23.69 < y0 < y1 < 23.72
    # each half is 50 pt x 60 pt (about 410 m x 490 m): ~0.2 km²
    metres = polys[1].transform(32646, clone=True)
    assert metres.area == pytest.approx(50 * 60 * 8.19**2, rel=0.12)


def test_trace_command_reports_and_refuses_a_bad_pdf(tmp_path):
    with pytest.raises(CommandError, match="Tracing failed"):
        call_command("trace_wards_from_pdf", pdf=tmp_path / "missing.pdf", out=tmp_path / "o.json")
    assert not (tmp_path / "o.json").exists()


def test_trace_command_writes_a_feature_collection(tmp_path, monkeypatch):
    from django.contrib.gis.geos import MultiPolygon, Polygon

    def fake_trace(_path):
        sq = MultiPolygon(
            Polygon(((90.4, 23.7), (90.41, 23.7), (90.41, 23.71), (90.4, 23.7)), srid=4326),
            srid=4326,
        )
        ref = GeoRef(8.19, 0.0, 0.0, 0.0, rms_m=0.5, max_m=0.9)
        return {n: sq for n in range(1, 76)}, ref, MapVectors([], [], {}, {})

    monkeypatch.setattr(tracing, "trace_pdf", fake_trace)
    out = io.StringIO()
    call_command(
        "trace_wards_from_pdf", pdf=tmp_path / "x.pdf", out=tmp_path / "o.json", stdout=out
    )
    doc = json.loads((tmp_path / "o.json").read_text())
    assert len(doc["features"]) == 75 and doc["properties"]["georef_rms_m"] == 0.5
    assert doc["features"][0]["properties"] == {"ward_no": 1, "boundary_source": "DSCC_MAP_TRACED"}
    assert "RMS 0.50 m" in out.getvalue()

    monkeypatch.setattr(
        tracing, "trace_pdf", lambda _p: ({1: object()}, ref_dummy(), MapVectors([], [], {}, {}))
    )
    with pytest.raises(CommandError, match="No polygon for wards"):
        call_command("trace_wards_from_pdf", pdf=tmp_path / "x.pdf", out=tmp_path / "p.json")


def ref_dummy():
    return GeoRef(8.19, 0.0, 0.0, 0.0)
