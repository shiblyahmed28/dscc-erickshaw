import pytest
from rest_framework.test import APIClient

from apps.core.models import AuditLog
from apps.geo.models import OpZone, Route, Ward
from apps.iam.enums import ScopeType
from apps.iam.models import Office

pytestmark = pytest.mark.django_db
G = "/api/v1/geo/"
LINE = {"type": "LineString", "coordinates": [[90.40, 23.70], [90.41, 23.71]]}


def api(user=None) -> APIClient:
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


@pytest.fixture
def reader(actor, grant, seeded):
    grant(actor, "page.map")
    return actor


@pytest.fixture
def manager(django_user_model, grant, seeded):
    user = django_user_model.objects.create_user(
        "mgr@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "page.settings", "settings.geo_manage")
    return user


# ---------------------------------------------------------------- permissions


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "op-zones/"),
        ("get", "op-zones/geojson/"),
        ("get", "admin-zones/"),
        ("get", "wards/"),
        ("get", "wards/geojson/"),
        ("get", "routes/"),
        ("get", "restricted-roads/geojson/"),
        ("get", "slow-areas/"),
    ],
)
def test_reads_need_page_map_or_page_settings(actor, grant, seeded, method, path):
    assert getattr(api(actor), method)(G + path).status_code == 403
    grant(actor, "page.settings")
    assert getattr(api(actor), method)(G + path).status_code == 200


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("patch", "op-zones/{zone}/"),
        ("patch", "wards/{ward}/"),
        ("post", "wards/assign/"),
        ("post", "routes/"),
        ("post", "restricted-roads/"),
        ("post", "slow-areas/"),
    ],
)
def test_writes_need_geo_manage(reader, seeded, method, path):
    path = path.format(zone=OpZone.objects.first().pk, ward=Ward.objects.first().pk)
    assert getattr(api(reader), method)(G + path, {}, format="json").status_code == 403


def test_anonymous_and_citizens_cannot_read_geography(api_client, django_user_model, grant, seeded):
    assert api_client.get(G + "op-zones/").status_code == 401
    citizen = django_user_model.objects.create_user("c@example.com")
    grant(citizen, "page.map")
    citizen.user_type = (
        "CITIZEN"  # W1.1: citizens cannot hold roles: turn a staff user into one in memory
    )
    assert api(citizen).get(G + "op-zones/").status_code == 403


# ---------------------------------------------------------------- reads and GeoJSON


def test_zone_list_has_colours_and_ward_counts(reader):
    rows = api(reader).get(G + "op-zones/").json()
    assert [r["code"] for r in rows] == ["Z1", "Z2", "Z3", "Z4"]
    assert {r["code"]: r["ward_count"] for r in rows} == {"Z1": 19, "Z2": 18, "Z3": 26, "Z4": 12}
    assert (
        rows[0]["colour_hex"] == "#8E3C97"
        and rows[0]["zone_number"] == 1
        and rows[0]["is_sample"] is False
        and "boundary" not in rows[0]
    )


def test_geojson_endpoints_return_feature_collections(reader):
    zones = api(reader).get(G + "op-zones/geojson/").json()
    assert zones["type"] == "FeatureCollection" and len(zones["features"]) == 4
    assert {"code", "name_bn", "name_en", "colour_hex"} <= set(zones["features"][0]["properties"])
    wards = api(reader).get(G + "wards/geojson/?zone=Z3").json()
    assert (
        len(wards["features"]) == 26 and wards["features"][0]["geometry"]["type"] == "MultiPolygon"
    )
    for path, n in (("routes", 2), ("restricted-roads", 2), ("slow-areas", 2)):
        layer = api(reader).get(f"{G}{path}/geojson/").json()
        assert len(layer["features"]) == n


def test_ward_list_filters_and_search_by_zone(reader):
    rows = api(reader).get(G + "wards/?zone=Z4").json()
    assert len(rows) == 12 and {r["op_zone_code"] for r in rows} == {"Z4"}
    assert len(api(reader).get(G + "wards/").json()) == 75


def test_detail_includes_geometry_for_layers_only(reader):
    route = Route.objects.first()
    detail = api(reader).get(f"{G}routes/{route.pk}/").json()
    assert detail["geometry"]["type"] == "MultiLineString"
    assert "geometry" not in api(reader).get(G + "routes/").json()[0]


# ---------------------------------------------------------------- scoping


def test_a_zone_scoped_officer_sees_only_that_zone_and_its_wards(actor, grant, seeded):
    z3 = OpZone.objects.get(code="Z3")
    grant(actor, "page.map", scope_type=ScopeType.OP_ZONE, scope_ids=[z3.pk])
    assert [z["code"] for z in api(actor).get(G + "op-zones/").json()] == ["Z3"]
    wards = api(actor).get(G + "wards/").json()
    assert len(wards) == 26 and {w["op_zone_code"] for w in wards} == {"Z3"}
    assert len(api(actor).get(G + "wards/geojson/").json()["features"]) == 26
    other = Ward.objects.filter(op_zone__code="Z1").first()
    assert api(actor).get(f"{G}wards/{other.pk}/").status_code == 404
    assert [r["code"] for r in api(actor).get(G + "routes/").json()] == ["R-SAMPLE-2"]


def test_a_ward_scope_limits_wards_to_the_listed_ones(actor, grant, seeded):
    ids = list(Ward.objects.filter(number__in=[1, 2]).values_list("pk", flat=True))
    grant(actor, "page.map", scope_type=ScopeType.WARD, scope_ids=ids)
    assert sorted(w["number"] for w in api(actor).get(G + "wards/").json()) == [1, 2]
    assert api(actor).get(G + "op-zones/").json() == []  # a ward scope says nothing about zones


def test_codes_held_with_different_scopes_are_united(actor, grant, seeded):
    z1, z3 = OpZone.objects.get(code="Z1"), OpZone.objects.get(code="Z3")
    grant(actor, "page.map", scope_type=ScopeType.OP_ZONE, scope_ids=[z1.pk])
    grant(actor, "page.settings", scope_type=ScopeType.OP_ZONE, scope_ids=[z3.pk])
    assert sorted(z["code"] for z in api(actor).get(G + "op-zones/").json()) == ["Z1", "Z3"]


def test_assigning_wards_needs_the_permission_for_all_of_dscc(actor, grant, seeded):
    z1 = OpZone.objects.get(code="Z1")
    grant(actor, "settings.geo_manage", scope_type=ScopeType.OP_ZONE, scope_ids=[z1.pk])
    ward = Ward.objects.filter(op_zone__code="Z1").first()
    resp = api(actor).post(
        G + "wards/assign/", {"zone": str(z1.pk), "wards": [str(ward.pk)]}, format="json"
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------- writes


def test_zone_colour_update_is_refused_when_light_and_saved_when_dark(manager):
    zone = OpZone.objects.get(code="Z3")
    c = api(manager)
    light = c.patch(f"{G}op-zones/{zone.pk}/", {"colour_hex": "#FFF3A0"}, format="json")
    assert light.status_code == 422 and light.json()["code"] == "COLOUR_LOW_CONTRAST"
    assert "contrast" in light.json()["message_en"] and light.json()["message_bn"]
    ok = c.patch(
        f"{G}op-zones/{zone.pk}/",
        {"colour_hex": "#4B2A8C", "quota": 100, "quota_approval_ref": "Letter 5"},
        format="json",
    )
    assert (
        ok.status_code == 200 and ok.json()["colour_hex"] == "#4B2A8C" and ok.json()["quota"] == 100
    )
    assert (
        c.get(G + "wards/geojson/?zone=Z3").json()["features"][0]["properties"]["colour_hex"]
        == "#4B2A8C"
    )


def test_moving_wards_updates_both_zone_boundaries_and_the_audit_log(manager):
    z3, z4 = OpZone.objects.get(code="Z3"), OpZone.objects.get(code="Z4")
    before = (z3.boundary.area, z4.boundary.area)
    audited = AuditLog.objects.filter(entity="geo.ward", action="CONFIG_CHANGE").count()  # the seed
    ids = [str(w.pk) for w in Ward.objects.filter(op_zone=z4).order_by("number")[:3]]
    resp = api(manager).post(G + "wards/assign/", {"zone": str(z3.pk), "wards": ids}, format="json")
    assert resp.status_code == 200 and len(resp.json()["moved"]) == 3
    z3.refresh_from_db()
    z4.refresh_from_db()
    assert z3.boundary.area > before[0] and z4.boundary.area < before[1]
    # the traced wards overlap by thin slivers (simplification), so area is conserved to 0.1 %
    assert z3.boundary.area + z4.boundary.area == pytest.approx(sum(before), rel=1e-3)
    assert AuditLog.objects.filter(entity="geo.ward", action="CONFIG_CHANGE").count() == audited + 3
    bad = api(manager).post(G + "wards/assign/", {"zone": str(z3.pk), "wards": []}, format="json")
    assert bad.status_code == 400


def test_a_restricted_road_upload_is_saved_and_a_far_one_refused(manager):
    body = {"name_bn": "সড়ক", "name_en": "Test road", "reason": "EXPRESSWAY", "geometry": LINE}
    made = api(manager).post(G + "restricted-roads/", body, format="json")
    assert made.status_code == 201 and made.json()["geometry"]["type"] == "MultiLineString"
    far = api(manager).post(
        G + "restricted-roads/",
        {
            **body,
            "name_en": "Far",
            "geometry": {"type": "LineString", "coordinates": [[10, 10], [11, 11]]},
        },
        format="json",
    )
    assert far.status_code == 422 and far.json()["code"] == "GEOMETRY_OUTSIDE_BBOX"
    wrong = api(manager).post(
        G + "restricted-roads/",
        {**body, "name_en": "Pt", "geometry": {"type": "Point", "coordinates": [90.4, 23.7]}},
        format="json",
    )
    assert wrong.status_code == 422 and wrong.json()["code"] == "GEOMETRY_TYPE"
    patched = api(manager).patch(
        f"{G}restricted-roads/{made.json()['id']}/", {"reason": "BRT_CORRIDOR"}, format="json"
    )
    assert patched.status_code == 200 and patched.json()["reason"] == "BRT_CORRIDOR"


def test_route_and_slow_area_writes(manager):
    zone = OpZone.objects.get(code="Z1")
    route = api(manager).post(
        G + "routes/",
        {
            "op_zone_id": str(zone.pk),
            "code": "R-NEW",
            "name_bn": "রুট",
            "name_en": "New",
            "geometry": LINE,
        },
        format="json",
    )
    assert route.status_code == 201 and route.json()["boundary_source"] == "OFFICIAL"
    dup = api(manager).post(
        G + "routes/",
        {
            "op_zone_id": str(zone.pk),
            "code": "R-NEW",
            "name_bn": "রুট",
            "name_en": "New",
            "geometry": LINE,
        },
        format="json",
    )
    assert dup.status_code == 409
    square = {
        "type": "Polygon",
        "coordinates": [
            [[90.40, 23.70], [90.41, 23.70], [90.41, 23.71], [90.40, 23.71], [90.40, 23.70]]
        ],
    }
    area = api(manager).post(
        G + "slow-areas/",
        {"name_bn": "ক", "name_en": "New school", "kind": "SCHOOL", "geometry": square},
        format="json",
    )
    assert area.status_code == 201 and area.json()["speed_limit_kmh"] == 15
    assert (
        api(manager)
        .post(
            G + "slow-areas/",
            {"name_bn": "ক", "name_en": "x", "kind": "NOPE", "geometry": square},
            format="json",
        )
        .status_code
        == 400
    )


def test_a_ward_boundary_can_be_replaced_and_its_zone_follows(manager):
    ward = Ward.objects.get(number=1)
    zone = ward.op_zone
    area_before = zone.boundary.area
    x0, y0, x1, y1 = ward.boundary.extent
    smaller = {
        "type": "Polygon",
        "coordinates": [[[x0, y0], [(x0 + x1) / 2, y0], [(x0 + x1) / 2, (y0 + y1) / 2], [x0, y0]]],
    }
    resp = api(manager).patch(
        f"{G}wards/{ward.pk}/", {"boundary": smaller, "name_en": "Ward One"}, format="json"
    )
    assert resp.status_code == 200 and resp.json()["boundary_source"] == "OFFICIAL"
    zone.refresh_from_db()
    assert zone.boundary.area < area_before


# ---------------------------------------------------------------- public zones


def test_public_zones_are_anonymous_cached_and_have_no_geometry(api_client, seeded):
    resp = api_client.get("/api/v1/public/zones/")
    assert resp.status_code == 200 and "max-age=300" in resp["Cache-Control"]
    body = resp.json()
    assert [z["code"] for z in body] == ["Z1", "Z2", "Z3", "Z4"]
    assert set(body[0]) == {
        "code",
        "area_code_bn",
        "area_code_en",
        "name_bn",
        "name_en",
        "colour_name_bn",
        "colour_name_en",
        "colour_hex",
    }
    assert body[2]["area_code_bn"] == "গ" and body[2]["colour_hex"] == "#4B4FB8"


def test_inactive_zones_are_not_public(api_client, seeded):
    OpZone.objects.filter(code="Z4").update(is_active=False)
    assert [z["code"] for z in api_client.get("/api/v1/public/zones/").json()] == ["Z1", "Z2", "Z3"]


# ---------------------------------------------------------------- office zone links


def test_offices_carry_zone_links(manager, django_user_model):
    from django.core.management import call_command

    call_command("seed_offices", verbosity=0)
    zonal = Office.objects.get(code="ZONAL-3")
    assert zonal.op_zone.code == "Z3"
    c = api(manager)
    rows = {o["code"]: o for o in c.get("/api/v1/iam/offices/").json()}
    assert rows["ZONAL-3"]["op_zone"] == str(zonal.op_zone_id) and rows["HQ"]["op_zone"] is None
    z1 = OpZone.objects.get(code="Z1")
    patched = c.patch(
        f"/api/v1/iam/offices/{rows['HQ']['id']}/", {"op_zone_id": str(z1.pk)}, format="json"
    )
    assert patched.status_code == 200 and patched.json()["op_zone"] == str(z1.pk)
    import uuid

    ghost = c.patch(
        f"/api/v1/iam/offices/{rows['HQ']['id']}/", {"op_zone_id": str(uuid.uuid4())}, format="json"
    )
    assert ghost.status_code == 422 and ghost.json()["code"] == "ZONE_NOT_FOUND"


def test_admin_zones_can_be_created_renamed_and_switched_off(manager):
    c = api(manager)
    made = c.post(
        G + "admin-zones/",
        {"number": 11, "name_bn": "একাদশ অঞ্চল", "name_en": "Eleventh zone"},
        format="json",
    )
    assert (
        made.status_code == 201
        and made.json()["boundary_source"] == "OFFICIAL"
        and made.json()["is_active"] is True
    )
    pk = made.json()["id"]
    renamed = c.patch(f"{G}admin-zones/{pk}/", {"name_en": "Eleventh"}, format="json")
    assert renamed.status_code == 200 and renamed.json()["name_en"] == "Eleventh"
    off = c.patch(f"{G}admin-zones/{pk}/", {"is_active": False}, format="json")
    assert off.json()["is_active"] is False
    dup = c.post(G + "admin-zones/", {"number": 11, "name_bn": "ক", "name_en": "x"}, format="json")
    assert dup.status_code == 409 and dup.json()["code"] == "CODE_EXISTS"
    assert (
        c.post(
            G + "admin-zones/", {"number": 0, "name_bn": "ক", "name_en": "x"}, format="json"
        ).status_code
        == 400
    )
    rows = AuditLog.objects.filter(entity="geo.admin_zone", entity_id=pk).order_by("id")
    assert [r.action for r in rows] == ["CONFIG_CHANGE"] * 3 and rows[0].before is None
    assert rows[2].before["is_active"] is True and rows[2].after["is_active"] is False


def test_admin_zone_writes_need_geo_manage(reader):
    resp = api(reader).post(
        G + "admin-zones/", {"number": 11, "name_bn": "ক", "name_en": "x"}, format="json"
    )
    assert resp.status_code == 403
