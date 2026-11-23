"""R1.1: DSCC's real geography (4 colour zones, 10 administrative zones, 75 wards)."""

import io
import json

import pytest
from django.contrib.gis.geos import GEOSGeometry
from django.contrib.gis.geos import Polygon as Polygon_
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core import colour
from apps.geo import geography, sample
from apps.geo.enums import BoundarySource, WardAssignmentSource
from apps.geo.models import AdminZone, OpZone, Ward
from apps.iam.enums import ScopeType

pytestmark = pytest.mark.django_db

# 'DSCC Zone Wise Ward List' printed on the map (Urban Planning Dept, Nov 2026)
LEGEND = {
    1: [15, 16, 17, 18, 19, 20, 21],
    2: [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13],
    3: [14, 22, 23, 24, 25, 26, 27, 28, 29, 55, 56, 57],
    4: [30, 31, 32, 33, 34, 35, 36, 37, 38, 42, 43],
    5: [7, 39, 40, 41, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54],
    6: [70, 74, 75],
    7: [71, 72, 73],
    8: [66, 67, 68, 69],
    9: [62, 63, 64, 65],
    10: [58, 59, 60, 61],
}
COLOUR_OF_ADMIN = {  # R-D2
    **dict.fromkeys((1, 3), "Purple"),
    **dict.fromkeys((2, 6, 7), "Green"),
    **dict.fromkeys((4, 5), "Blue"),
    **dict.fromkeys((8, 9, 10), "Orange"),
}


def run(*args, **kw) -> str:
    out = io.StringIO()
    call_command(*args, stdout=out, **kw)
    return out.getvalue()


def test_legend_table_is_what_the_fixture_says():
    assert geography.admin_zone_wards() == LEGEND
    assert sum(len(v) for v in LEGEND.values()) == 75
    assert sorted(w for v in LEGEND.values() for w in v) == list(range(1, 76))


def test_parse_ward_list():
    assert geography.parse_ward_list("1-3,7,9-10") == [1, 2, 3, 7, 9, 10]


def test_a_ward_listed_twice_or_missing_is_rejected(monkeypatch):
    bad = {
        "colour_zones": [],
        "admin_zones": [{"number": 1, "wards": "1-40"}, {"number": 2, "wards": "40-75"}],
    }
    monkeypatch.setattr(geography, "load", lambda: bad)
    with pytest.raises(ValueError, match="two administrative zones"):
        geography.ward_admin_zone()
    bad["admin_zones"][1]["wards"] = "42-75"
    with pytest.raises(ValueError, match="exactly once"):
        geography.ward_admin_zone()


def test_seed_builds_4_colour_zones_10_admin_zones_75_wards(seeded):
    assert (OpZone.objects.count(), AdminZone.objects.count(), Ward.objects.count()) == (4, 10, 75)
    assert not Ward.objects.filter(admin_zone__isnull=True).exists()
    assert not Ward.objects.filter(boundary__isnull=True).exists()
    assert set(Ward.objects.values_list("boundary_source", flat=True)) == {"DSCC_MAP_TRACED"}
    assert set(Ward.objects.values_list("assignment_source", flat=True)) == {"MAP_JUDGEMENT"}
    for admin in AdminZone.objects.all():
        assert sorted(admin.wards.values_list("number", flat=True)) == LEGEND[admin.number]


def test_colour_zones_match_the_map_legend(seeded):
    zones = {z.colour_name_en: z for z in OpZone.objects.all()}
    assert {n: (z.zone_number, z.area_code_bn, z.area_code_en) for n, z in zones.items()} == {
        "Purple": (1, "ক", "KA"),
        "Green": (2, "খ", "KHA"),
        "Blue": (3, "গ", "GA"),
        "Orange": (4, "ঘ", "GHA"),
    }
    assert not any(z.is_sample for z in zones.values())
    for z in zones.values():  # white text stays legible (P1.3 check) and is no status colour
        assert colour.contrast_ratio(z.colour_hex, "#FFFFFF") >= colour.MIN_TEXT_CONTRAST
        assert z.colour_hex not in colour.STATUS_COLOURS
    assert len({z.colour_hex for z in zones.values()}) == 4


def test_ward_default_colour_zone_follows_the_admin_zone(seeded):
    for ward in Ward.objects.select_related("admin_zone", "op_zone"):
        assert ward.op_zone.colour_name_en == COLOUR_OF_ADMIN[ward.admin_zone.number]
    assert Ward.objects.get(number=7).op_zone.colour_name_en == "Blue"  # to confirm: R-D2
    assert Ward.objects.get(number=63).op_zone.colour_name_en == "Orange"
    assert Ward.objects.get(number=73).op_zone.colour_name_en == "Green"


def test_every_ward_boundary_is_a_valid_polygon_with_a_sensible_area(seeded):
    from django.contrib.gis.db.models.functions import Area, IsValid, Transform

    rows = Ward.objects.annotate(valid=IsValid("boundary"), sq=Area(Transform("boundary", 32646)))
    assert all(w.valid for w in rows)
    total_km2 = sum(w.sq.sq_km for w in rows)
    assert 90 < total_km2 < 110  # DSCC is ~100 km² on the map
    assert not Ward.objects.filter(boundary__isempty=True).exists()


def test_no_ward_is_isolated_from_its_neighbours(seeded):
    """Neighbouring wards touch or are separated by less than ~10 m (simplification slivers)."""
    tol = 0.0001  # degrees, about 11 m
    for ward in Ward.objects.all():
        near = Ward.objects.exclude(pk=ward.pk).filter(boundary__dwithin=(ward.boundary, tol))
        assert near.exists(), f"ward {ward.number} has no neighbour within {tol} degrees"


def test_the_union_of_all_wards_has_no_gaps_beyond_the_map_s_own_holes(seeded):
    """Neighbouring wards leave no gaps: the holes in the union (rivers, the grey area the map
    leaves out) stay small against the ~98 km² of wards."""
    from django.contrib.gis.db.models import Union
    from django.contrib.gis.db.models.functions import Transform

    union = Ward.objects.aggregate(u=Union(Transform("boundary", 32646)))["u"]
    polys = list(union) if union.geom_type == "MultiPolygon" else [union]
    holes = sum(Polygon_(ring).area for p in polys for ring in list(p)[1:])
    assert holes < 0.003 * union.area  # under 0.3 % (measured: ~0.1 %)


def test_zone_geometry_is_the_union_of_its_wards_and_valid(seeded):
    from django.contrib.gis.db.models.functions import IsValid

    for model in (OpZone, AdminZone):
        for zone in model.objects.annotate(valid=IsValid("boundary")):
            assert zone.boundary is not None and zone.valid
            wards_area = sum(w.boundary.area for w in zone.wards.all())
            assert zone.boundary.area == pytest.approx(wards_area, rel=0.02)  # overlaps are slivers


def test_a_blue_zone_officer_sees_only_blue_wards(actor, grant, seeded):
    from rest_framework.test import APIClient

    blue = OpZone.objects.get(colour_name_en="Blue")
    grant(actor, "page.map", scope_type=ScopeType.OP_ZONE, scope_ids=[blue.pk])
    client = APIClient()
    client.force_authenticate(actor)
    body = client.get("/api/v1/geo/wards/?page_size=100").json()
    rows = body["results"] if isinstance(body, dict) else body
    expected = set(Ward.objects.filter(op_zone=blue).values_list("number", flat=True))
    assert {r["number"] for r in rows} == expected
    assert expected == set(LEGEND[4]) | set(LEGEND[5])


def test_seed_is_idempotent_and_keeps_edits(seeded):
    zone = OpZone.objects.get(code="Z1")
    zone.name_en = "Edited in the UI"
    zone.save()
    ward = Ward.objects.get(number=5)
    ward.boundary_source = BoundarySource.OFFICIAL
    ward.name_en = "Official five"
    boundary = ward.boundary
    ward.save()
    out = run("seed_geo").strip().splitlines()[-1]
    assert "0 zones created, 0 wards created or reset" in out
    assert OpZone.objects.get(code="Z1").name_en == "Edited in the UI"
    again = Ward.objects.get(number=5)
    assert again.name_en == "Official five" and again.boundary.equals(boundary)
    assert Ward.objects.count() == 75


def test_seed_replaces_old_sample_geography_in_place(seeded):
    """Dev databases built before R1.1 hold SAMPLE wards: they are reset, ids are kept."""
    ward = Ward.objects.get(number=12)
    pk = ward.pk
    Ward.objects.filter(pk=pk).update(
        boundary_source=BoundarySource.SAMPLE,
        assignment_source=WardAssignmentSource.MANUAL,
        name_en="Sample twelve",
    )
    OpZone.objects.filter(code="Z2").update(is_sample=True, name_en="Central zone (sample)")
    run("seed_geo")
    ward = Ward.objects.get(number=12)
    assert ward.pk == pk and ward.boundary_source == "DSCC_MAP_TRACED" and ward.name_en == "Ward 12"
    assert OpZone.objects.get(code="Z2").name_en == "Green zone"


def test_importer_is_idempotent(seeded):
    before = {w.number: w.boundary.wkt for w in Ward.objects.all()}
    out = run("import_ward_boundaries", source=sample.WARDS_TRACED)
    assert "75 updated, skipped: none" in out
    run("import_ward_boundaries", source=sample.WARDS_TRACED)
    assert {w.number: w.boundary.wkt for w in Ward.objects.all()} == before


def test_import_dry_run_writes_nothing(seeded):
    Ward.objects.filter(number=3).update(boundary=None)
    out = run("import_ward_boundaries", source=sample.WARDS_TRACED, dry_run=True)
    assert "would update 75 wards" in out
    assert Ward.objects.get(number=3).boundary is None


def test_import_rejects_unreadable_or_featureless_files(tmp_path):
    with pytest.raises(CommandError):
        call_command("import_ward_boundaries", source=tmp_path / "missing.geojson")
    bad = tmp_path / "bad.geojson"
    bad.write_text("{}")
    with pytest.raises(CommandError):
        call_command("import_ward_boundaries", source=bad)


def test_import_replaces_one_shape_and_the_zone_boundaries_follow(seeded, tmp_path):
    ward = Ward.objects.get(number=5)
    x0, y0, x1, y1 = ward.boundary.extent
    box = {
        "type": "Polygon",
        "coordinates": [[[x0, y0], [x0 + (x1 - x0) / 2, y0], [x0 + (x1 - x0) / 2, y1], [x0, y0]]],
    }
    path = tmp_path / "w.geojson"
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [{"type": "Feature", "properties": {"ward_no": 5}, "geometry": box}],
            }
        )
    )
    run("import_ward_boundaries", source=path, boundary_source="OFFICIAL")
    after = Ward.objects.get(number=5)
    assert after.pk == ward.pk and after.boundary_source == "OFFICIAL"
    assert after.boundary.area < ward.boundary.area
    zone = after.op_zone
    zone.refresh_from_db()
    assert zone.boundary.area == pytest.approx(
        sum(w.boundary.area for w in zone.wards.all()), rel=0.02
    )


def test_rebuild_zone_geometry_recomputes_from_the_wards(seeded):
    OpZone.objects.update(boundary=None)
    AdminZone.objects.update(boundary=None)
    assert "4 colour zones, 10 administrative zones" in run("rebuild_zone_geometry")
    assert not OpZone.objects.filter(boundary__isnull=True).exists()
    assert not AdminZone.objects.filter(boundary__isnull=True).exists()
    assert run("rebuild_zone_geometry") == run("rebuild_zone_geometry")  # idempotent


# ------------------------------------------------- the committed traced file


def test_the_traced_file_has_all_75_wards_and_a_good_georeference():
    doc = json.loads(sample.WARDS_TRACED.read_text(encoding="utf-8"))
    assert sorted(f["properties"]["ward_no"] for f in doc["features"]) == list(range(1, 76))
    assert doc["properties"]["georef_rms_m"] < 30  # R1.1 requirement
    for f in doc["features"]:
        geom = GEOSGeometry(json.dumps(f["geometry"]), srid=4326)
        assert geom.valid and not geom.empty
        assert f["properties"]["boundary_source"] == "DSCC_MAP_TRACED"
        x0, y0, x1, y1 = geom.extent
        assert x0 > 90.30 and x1 < 90.55 and y0 > 23.60 and y1 < 23.85  # inside Dhaka South


def test_admin_zone_import_default_names_and_sample_replacement(db):
    AdminZone.objects.create(number=1, name_bn="নমুনা", name_en="Administrative zone 1 (sample)")
    assert "10 created" not in run("import_admin_zones")  # one already existed
    first = AdminZone.objects.get(number=1)
    assert (first.name_en, first.name_bn) == ("Zone 01", "জোন ০১")
    assert AdminZone.objects.count() == 10


def test_preview_embeds_every_ward_and_all_zone_layers(seeded, tmp_path):
    out = tmp_path / "preview.html"
    assert "export_geo_preview" in run("export_geo_preview", out=out)
    html = out.read_text(encoding="utf-8")
    assert "leaflet" in html and "OpenStreetMap" in html
    doc = html.split("const WARDS = ")[1].split(";\n")[0]
    wards = json.loads(doc)["features"]
    assert sorted(f["properties"]["number"] for f in wards) == list(range(1, 76))
    assert {f["properties"]["zone"] for f in wards} == {"Purple", "Green", "Blue", "Orange"}
    assert len(json.loads(html.split("const ZONES = ")[1].split(";\n")[0])["features"]) == 4
    assert len(json.loads(html.split("const ADMIN = ")[1].split(";\n")[0])["features"]) == 10
