import io
import itertools
import json

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core import colour
from apps.geo import sample
from apps.geo.models import WARD_COUNT, AdminZone, OpZone, Route, Ward

pytestmark = pytest.mark.django_db


def run(*args, **kw) -> str:
    out = io.StringIO()
    call_command(*args, stdout=out, **kw)
    return out.getvalue()


def test_the_outline_splits_into_75_non_overlapping_polygons_inside_it():
    outline = sample.load_outline()
    pieces = sample.split_outline(outline)
    assert len(pieces) == WARD_COUNT == 75
    assert all(p.geom_type == "Polygon" and p.valid for p in pieces)
    assert sum(p.area for p in pieces) == pytest.approx(outline.area, rel=1e-9)  # full coverage
    for a, b in itertools.combinations(pieces, 2):
        assert a.intersection(b).area < 1e-12  # touching edges only
    assert all(outline.buffer(1e-9).contains(p) for p in pieces)


def test_the_split_is_deterministic():
    first = [p.wkt for p in sample.split_outline(sample.load_outline())]
    second = [p.wkt for p in sample.split_outline(sample.load_outline())]
    assert first == second


def test_zone_groups_cover_every_ward_and_all_four_zones():
    pieces = sample.split_outline(sample.load_outline())
    codes = sample.zone_codes(pieces)
    assert sorted(set(codes)) == ["Z1", "Z2", "Z3", "Z4"] and "" not in codes
    assert {c: codes.count(c) for c in set(codes)} == {"Z1": 25, "Z2": 25, "Z3": 13, "Z4": 12}


def test_ward_names_use_bangla_digits_for_bn():
    assert sample.ward_names(75) == ("ওয়ার্ড ৭৫", "Ward 75")


def test_sample_colours_keep_white_text_legible():
    from apps.geo.management.commands.seed_geo import ZONES

    for spec in ZONES:
        assert colour.contrast_ratio(spec["colour_hex"], "#FFFFFF") >= 4.5
        assert spec["colour_hex"] not in colour.STATUS_COLOURS


def test_seed_geo_builds_the_whole_sample_geography(seeded):
    assert (
        OpZone.objects.count() == 4
        and Ward.objects.count() == 75
        and AdminZone.objects.count() == 5
    )
    assert Ward.objects.filter(boundary_source="SAMPLE").count() == 75
    assert not Ward.objects.filter(admin_zone__isnull=True).exists()
    assert all(z.is_sample and z.quota is None for z in OpZone.objects.all())
    # every ward is in exactly one zone and each zone boundary equals the union of its wards
    total = 0.0
    for z in OpZone.objects.all():
        wards_area = sum(w.boundary.area for w in z.wards.all())
        assert z.boundary.area == pytest.approx(wards_area, rel=1e-9)
        total += z.boundary.area
    assert total == pytest.approx(sum(w.boundary.area for w in Ward.objects.all()), rel=1e-9)


def test_seed_geo_is_idempotent_and_keeps_edits(seeded):
    zone = OpZone.objects.get(code="Z1")
    zone.name_en = "Edited in the UI"
    zone.save()
    assert run("seed_geo").strip().splitlines()[-1] == (
        "seed_geo: 0 zones created, 0 sample layer rows created"
    )
    assert OpZone.objects.get(code="Z1").name_en == "Edited in the UI"
    assert Ward.objects.count() == 75


def test_dry_run_writes_nothing():
    assert "would create 75 SAMPLE wards" in run("generate_sample_wards", dry_run=True)
    assert Ward.objects.count() == 0


def test_generate_needs_the_zones_and_does_not_overwrite_existing_wards(seeded):
    assert "already exist" in run("generate_sample_wards")
    Ward.objects.all().delete()
    Route.objects.all().delete()
    OpZone.objects.all().delete()
    with pytest.raises(CommandError):
        call_command("generate_sample_wards", verbosity=0)


def test_import_wards_command_replaces_a_shape_and_keeps_the_id(seeded, tmp_path):
    ward = Ward.objects.get(number=5)
    x0, y0, x1, y1 = ward.boundary.extent
    shrunk = {
        "type": "Polygon",
        "coordinates": [
            [
                [x0, y0],
                [x0 + (x1 - x0) / 2, y0],
                [x0 + (x1 - x0) / 2, y0 + (y1 - y0) / 2],
                [x0, y0 + (y1 - y0) / 2],
                [x0, y0],
            ]
        ],
    }
    path = tmp_path / "wards.geojson"
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"WARD_NO": 5, "NAME": "Official five"},
                        "geometry": shrunk,
                    }
                ],
            }
        )
    )
    out = run(
        "import_wards", file=path, number_field="WARD_NO", name_en_field="NAME", source="OFFICIAL"
    )
    assert "1 updated" in out
    after = Ward.objects.get(number=5)
    assert (
        after.pk == ward.pk
        and after.boundary_source == "OFFICIAL"
        and after.name_en == "Official five"
    )
    assert after.boundary.area < ward.boundary.area
    zone = after.op_zone
    zone.refresh_from_db()
    assert zone.boundary.area == pytest.approx(
        sum(w.boundary.area for w in zone.wards.all()), rel=1e-9
    )


def test_import_wards_rejects_a_file_without_features(tmp_path):
    path = tmp_path / "bad.geojson"
    path.write_text("{}")
    with pytest.raises(CommandError):
        call_command("import_wards", file=path, number_field="N", source="OSM")
    with pytest.raises(CommandError):
        call_command(
            "import_wards", file=tmp_path / "missing.geojson", number_field="N", source="OSM"
        )


def test_import_admin_zones_from_a_file_updates_names(seeded, tmp_path):
    path = tmp_path / "az.json"
    path.write_text(
        json.dumps(
            {
                "zones": [
                    {"number": 1, "name_bn": "প্রথম", "name_en": "First"},
                    {"number": 9, "name_bn": "নবম", "name_en": "Ninth"},
                ]
            }
        )
    )
    assert "1 created, 1 updated" in run("import_admin_zones", file=path, source="OFFICIAL")
    assert AdminZone.objects.get(number=1).name_en == "First"
    assert AdminZone.objects.get(number=1).boundary_source == "OFFICIAL"


def test_ward_number_constraint():
    from django.db import IntegrityError, transaction

    zone = OpZone.objects.create(
        code="Z1",
        area_code_bn="ক",
        area_code_en="KA",
        name_bn="ক",
        name_en="x",
        colour_name_bn="ক",
        colour_name_en="x",
        colour_hex="#1F6FD1",
    )
    for number in (0, 76):
        with pytest.raises(IntegrityError), transaction.atomic():
            Ward.objects.create(number=number, name_bn="ক", name_en="x", op_zone=zone)
    with pytest.raises(IntegrityError), transaction.atomic():  # an operating zone is mandatory
        Ward.objects.create(number=1, name_bn="ক", name_en="x", op_zone=None)
