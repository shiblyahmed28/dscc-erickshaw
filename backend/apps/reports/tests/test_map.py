# ruff: noqa: F811, RUF001
"""P5.3 backend: bbox/zoom on the layer endpoints, heat cells, scan points, plate lookup, garage
vehicles, the zone label point."""

import json
from datetime import timedelta

import pytest
from django.contrib.gis.geos import GEOSGeometry, MultiPolygon, Polygon
from django.utils import timezone

from apps.fleet.models import VehicleGarage, open_period
from apps.fleet.tests.factories import make_garage, make_ward
from apps.geo import mapquery
from apps.ops import services as scans
from apps.ops.tests.conftest import IN_OTHER_ZONE, IN_ZONE
from apps.reports import filters, selectors
from apps.reports.tests.conftest import _seeds, fleet  # noqa: F401
from apps.reports.tests.test_reports import admin, api  # noqa: F401
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/reports/map/"


def bbox(*c):
    return ",".join(str(x) for x in c)


# ------------------------------------------------------------------ bbox, zoom, simplification


def test_bbox_limits_a_layer_to_what_the_map_shows(fleet, admin):
    both = api(admin).get("/api/v1/geo/op-zones/geojson/").json()
    assert {f["properties"]["code"] for f in both["features"]} >= {fleet.a.code, fleet.b.code}
    only_a = (
        api(admin)
        .get("/api/v1/geo/op-zones/geojson/", {"bbox": bbox(90.401, 23.701, 90.405, 23.705)})
        .json()
    )
    assert [f["properties"]["code"] for f in only_a["features"]] == [fleet.a.code]
    far = api(admin).get("/api/v1/geo/op-zones/geojson/", {"bbox": bbox(10, 10, 11, 11)}).json()
    assert far["features"] == []
    assert api(admin).get("/api/v1/geo/op-zones/geojson/", {"bbox": "1,2,3"}).status_code == 400
    assert api(admin).get("/api/v1/geo/op-zones/geojson/", {"bbox": "5,5,1,1"}).status_code == 400


def test_zoom_simplifies_geometries_and_keeps_them_valid(fleet, admin):
    import math

    ring = [
        (
            90.40 + 0.01 * (0.5 + 0.5 * math.cos(t / 100 * 2 * math.pi)) + (0.00001 * (t % 3)),
            23.70 + 0.01 * (0.5 + 0.5 * math.sin(t / 100 * 2 * math.pi)),
        )
        for t in range(100)
    ]
    ring.append(ring[0])
    fleet.a.boundary = MultiPolygon(Polygon(ring, srid=4326), srid=4326)
    fleet.a.save()
    full = api(admin).get("/api/v1/geo/op-zones/geojson/").json()
    coarse = api(admin).get("/api/v1/geo/op-zones/geojson/", {"zoom": 8}).json()
    fine = api(admin).get("/api/v1/geo/op-zones/geojson/", {"zoom": 17}).json()

    def points(collection):
        feature = next(f for f in collection["features"] if f["properties"]["code"] == fleet.a.code)
        return sum(len(r) for poly in feature["geometry"]["coordinates"] for r in poly), feature

    assert points(coarse)[0] < points(full)[0]
    assert points(fine)[0] == points(full)[0]  # close up nothing is simplified
    assert GEOSGeometry(json.dumps(points(coarse)[1]["geometry"])).valid
    assert api(admin).get("/api/v1/geo/op-zones/geojson/", {"zoom": 99}).status_code == 400


def test_the_zoom_cache_is_keyed_by_scope_and_zoom(fleet, admin, person):
    assert mapquery.tolerance_for_zoom(8) > mapquery.tolerance_for_zoom(14) > 0
    assert mapquery.tolerance_for_zoom(16) == 0
    first = api(admin).get("/api/v1/geo/op-zones/geojson/", {"zoom": 10}).json()
    again = api(admin).get("/api/v1/geo/op-zones/geojson/", {"zoom": 10}).json()
    assert first == again
    scoped = api(person("officer")).get("/api/v1/geo/op-zones/geojson/", {"zoom": 10}).json()
    assert [f["properties"]["code"] for f in scoped["features"]] == [fleet.a.code]  # own zone only
    assert len(first["features"]) > len(scoped["features"])  # not served from the admin's entry


# ------------------------------------------------------------------ heat and scan points


def record(fleet, reg, point, **kw):
    return scans.record_scan(actor=fleet.actor, registration=reg, lon=point[0], lat=point[1], **kw)


def test_heat_aggregates_scans_into_cells_scaled_to_the_densest(fleet, admin):
    near_a, also_near_a, in_b = (90.4021, 23.7021), (90.4024, 23.7024), (90.4121, 23.7021)
    for _ in range(3):
        record(fleet, fleet.r1, near_a)
    record(fleet, fleet.r2, also_near_a)  # a few tens of metres away: the same cell
    record(fleet, fleet.r6, in_b)
    cells = api(admin).get(R + "heat/", {"window": "observed", "zoom": "12"}).json()["cells"]
    assert len(cells) == 2 and sorted(c[2] for c in cells) == [0.25, 1.0]
    assert all(len(c) == 3 and 23 < c[0] < 24 and 90 < c[1] < 91 for c in cells)
    fine = api(admin).get(R + "heat/", {"zoom": "18"}).json()["cells"]
    assert len(fine) >= 3  # zoomed in, the nearby scan gets its own cell
    inside = (
        api(admin).get(R + "heat/", {"bbox": bbox(90.40, 23.70, 90.4099, 23.71)}).json()["cells"]
    )
    assert len(inside) == 1  # only zone A's cell


def test_heat_windows_and_validation(fleet, admin):
    old = timezone.now() - timedelta(hours=5)
    record(fleet, fleet.r1, IN_ZONE, scanned_at=old)
    assert api(admin).get(R + "heat/", {"window": "observed"}).json()["cells"] == []
    assert len(api(admin).get(R + "heat/", {"window": "24h"}).json()["cells"]) == 1
    assert len(api(admin).get(R + "heat/", {"window": "active"}).json()["cells"]) == 1
    assert api(admin).get(R + "heat/", {"window": "year"}).status_code == 400
    assert api(admin).get(R + "heat/", {"zoom": "x"}).status_code == 400


def test_scan_points_carry_no_person_data_and_flag_out_of_zone(fleet, admin):
    record(fleet, fleet.r1, IN_ZONE)
    record(fleet, fleet.r6, IN_ZONE)  # a zone B vehicle in zone A
    rows = api(admin).get(R + "scans/", {"window": "24h"}).json()["results"]
    assert len(rows) == 2
    assert set(rows[0]) == {
        "lat",
        "lon",
        "result",
        "out_of_zone",
        "age_minutes",
        "plate_no_bn",
        "plate_no_en",
    }
    assert sorted(r["out_of_zone"] for r in rows) == [False, True]
    assert all(r["age_minutes"] >= 0 and r["plate_no_en"] for r in rows)
    text = json.dumps(rows)
    for forbidden in ("owner", "nid", "mobile", "person"):
        assert forbidden not in text.lower()


def test_heat_and_scans_follow_the_users_scope(fleet, admin, person):
    record(fleet, fleet.r1, IN_ZONE)  # zone A vehicle
    record(fleet, fleet.r6, IN_OTHER_ZONE)  # zone B vehicle
    mine = api(person("officer")).get(R + "scans/", {"window": "24h"}).json()["results"]
    assert len(mine) == 1 and mine[0]["plate_no_en"] == fleet.r1.plate_no_en
    assert len(api(person("officer")).get(R + "heat/", {"window": "24h"}).json()["cells"]) == 1
    assert len(api(admin).get(R + "scans/", {"window": "24h"}).json()["results"]) == 2


def test_map_reads_need_the_map_permission(fleet, django_user_model):
    nobody = django_user_model.objects.create_user(
        "m@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    for path in ("heat/", "scans/", "locate/?plate=GA-0001"):
        assert api(nobody).get(R + path).status_code == 403
        assert api().get(R + path).status_code in (401, 403)


# ------------------------------------------------------------------ locate and garage vehicles


def with_garage(fleet, reg):
    ward = make_ward(72, fleet.a)
    garage = make_garage(ward, status="APPROVED")
    VehicleGarage.objects.create(
        vehicle=reg.vehicle, garage=garage, period=open_period(), is_primary=True
    )
    return garage


def test_locate_finds_a_plate_in_bangla_or_english(fleet, admin):
    from apps.reports.tests.conftest import make_registration

    reg = make_registration(
        fleet.o1,
        fleet.a,
        area_code_bn="গ",
        area_code_en="GA",
        plate_serial=7,
        plate_no_en="Dhaka South-GA-07-00007",
        plate_no_bn="ঢাকা দক্ষিণ-গ-০৭-০০০০৭",
    )
    garage = with_garage(fleet, reg)
    for text in (
        "GA-07-00007",
        "ga 07 00007",
        "গ-০৭-০০০০৭",
        "07-00007",  # a part of the number
        reg.registration_no,
        f"  {reg.registration_no.lower()}  ",
    ):
        found = api(admin).get(R + "locate/", {"plate": text}).json()
        assert found["registration_no"] == reg.registration_no, text
        assert found["zone"]["code"] == fleet.a.code and found["garage"]["id"] == str(garage.pk)
        assert found["garage"]["lat"] == pytest.approx(garage.location.y)
    assert api(admin).get(R + "locate/", {"plate": "DSCC-ER-NOPE"}).status_code == 404
    assert api(admin).get(R + "locate/", {"plate": "x"}).status_code == 400
    nogarage = api(admin).get(R + "locate/", {"plate": fleet.r2.registration_no}).json()
    assert nogarage["garage"] is None and nogarage["zone"]["code"] == fleet.a.code


def test_locate_is_scoped(fleet, admin, person):
    with_garage(fleet, fleet.r1)
    other = person("officer", zone=fleet.b)
    assert api(other).get(R + "locate/", {"plate": fleet.r1.registration_no}).status_code == 404
    assert (
        api(person("officer")).get(R + "locate/", {"plate": fleet.r1.registration_no}).status_code
        == 200
    )


def test_garage_vehicles_are_listed_within_scope(fleet, admin, person):
    garage = with_garage(fleet, fleet.r1)
    VehicleGarage.objects.create(
        vehicle=fleet.r4.vehicle, garage=garage, period=open_period(), is_primary=True
    )  # a zone B vehicle
    url = f"/api/v1/geo/garages/{garage.pk}/vehicles/"
    everyone = api(admin).get(url).json()
    assert everyone["garage"]["garage_no"] == garage.garage_no
    assert [v["registration_no"] for v in everyone["vehicles"]] == sorted(
        [fleet.r1.registration_no, fleet.r4.registration_no]
    )
    row = next(v for v in everyone["vehicles"] if v["registration_no"] == fleet.r1.registration_no)
    assert (
        row["registration_status"] == "ACTIVE"
        and row["owner_name_en"] == "OWNER"
        and row["capacity"] == 4
    )
    mine = api(person("officer")).get(url).json()["vehicles"]
    assert [v["registration_no"] for v in mine] == [fleet.r1.registration_no]  # zone B's is hidden
    assert api(admin).get("/api/v1/geo/garages/not-a-uuid/vehicles/").status_code == 404
    assert (
        api(admin)
        .get("/api/v1/geo/garages/00000000-0000-0000-0000-000000000000/vehicles/")
        .status_code
        == 404
    )


def test_the_map_summary_has_a_label_point_inside_each_zone(fleet, admin):
    out = selectors.map_summary(admin, filters.parse({"period": "today"}))
    by = {z["code"]: z for z in out["zones"]}
    p = by[fleet.a.code]["label_point"]
    assert 90.40 <= p["lon"] <= 90.41 and 23.70 <= p["lat"] <= 23.71
    assert by[fleet.a.code]["registered"] == 3
