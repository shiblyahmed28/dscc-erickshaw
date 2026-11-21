import datetime
import json

import pytest

from apps.core import colour
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.geo import geometry, selectors, services
from apps.geo.enums import BoundarySource
from apps.geo.models import OpZone, RestrictedRoad, Route, SlowArea, Ward

pytestmark = pytest.mark.django_db


def zone(code="Z9", **kw):
    return OpZone.objects.create(
        code=code,
        area_code_bn=kw.pop("bn", "ক"),
        area_code_en=kw.pop("en", "KA"),
        name_bn="অঞ্চল",
        name_en="Zone",
        colour_name_bn="নীল",
        colour_name_en="Blue",
        colour_hex=kw.pop("colour_hex", "#1F6FD1"),
        **kw,
    )


def square(x, y, size=0.01):
    return {
        "type": "Polygon",
        "coordinates": [[[x, y], [x + size, y], [x + size, y + size], [x, y + size], [x, y]]],
    }


def ward(number, z, x, y):
    w = Ward(number=number, name_bn=f"ওয়ার্ড {number}", name_en=f"Ward {number}", op_zone=z)
    w.boundary = geometry.to_multi(square(x, y), geometry.POLYGONS)
    w.save()
    return w


# ---------------------------------------------------------------- colour


def test_contrast_ratio_matches_wcag_examples():
    assert colour.contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert colour.contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0)
    assert colour.contrast_ratio("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


@pytest.mark.parametrize("value", ["#FFFF00", "#E09A00", "#0F9A9A"])
def test_light_colours_are_refused_with_the_ratio(actor, value):
    z = zone()
    with pytest.raises(BusinessRuleError) as e:
        services.update_op_zone(actor=actor, zone=z, changes={"colour_hex": value})
    assert e.value.code == "COLOUR_LOW_CONTRAST"
    assert str(round(colour.contrast_ratio(value, "#FFFFFF"), 2)) in e.value.message_en
    assert e.value.data["minimum"] == 4.5


def test_status_colours_and_bad_hex_are_refused(actor):
    z = zone()
    for value, code in (
        ("#D62839", "COLOUR_STATUS_CLASH"),
        ("#1a8f5a", "COLOUR_STATUS_CLASH"),
        ("blue", "COLOUR_INVALID"),
    ):
        with pytest.raises(BusinessRuleError) as e:
            services.update_op_zone(actor=actor, zone=z, changes={"colour_hex": value})
        assert e.value.code == code


def test_a_dark_colour_is_saved_normalised_and_audited(actor):
    z = zone(is_sample=True)
    services.update_op_zone(actor=actor, zone=z, changes={"colour_hex": "#7b4bc4"})
    z.refresh_from_db()
    assert z.colour_hex == "#7B4BC4" and z.is_sample is False
    row = AuditLog.objects.get(entity="geo.op_zone", entity_id=str(z.pk))
    assert row.action == "CONFIG_CHANGE" and row.before["colour_hex"] == "#1F6FD1"
    assert row.after["colour_hex"] == "#7B4BC4"


# ---------------------------------------------------------------- quota and area codes


def test_quota_change_needs_the_approval_reference(actor):
    z = zone()
    with pytest.raises(BusinessRuleError) as e:
        services.update_op_zone(actor=actor, zone=z, changes={"quota": 500})
    assert e.value.code == "QUOTA_NEEDS_APPROVAL"
    services.update_op_zone(
        actor=actor, zone=z, changes={"quota": 500, "quota_approval_ref": "Govt letter 12/2026"}
    )
    z.refresh_from_db()
    assert z.quota == 500 and z.quota_approval_ref == "Govt letter 12/2026"
    services.update_op_zone(
        actor=actor, zone=z, changes={"quota": None, "quota_approval_ref": "lifted 15/2026"}
    )
    z.refresh_from_db()
    assert z.quota is None


@pytest.mark.parametrize("bad", [-1, "10", True, 1.5])
def test_invalid_quota_values(actor, bad):
    with pytest.raises(BusinessRuleError) as e:
        services.update_op_zone(
            actor=actor, zone=zone(), changes={"quota": bad, "quota_approval_ref": "x"}
        )
    assert e.value.code == "QUOTA_INVALID"


def test_area_code_is_one_bangla_letter_and_immutable_once_used(actor):
    z = zone()
    with pytest.raises(BusinessRuleError) as e:
        services.update_op_zone(actor=actor, zone=z, changes={"area_code_bn": "AB"})
    assert e.value.code == "AREA_CODE_INVALID"
    services.update_op_zone(
        actor=actor, zone=z, changes={"area_code_bn": "খ", "area_code_en": "KHA"}
    )
    saved = list(services._area_code_checks)  # the fleet app registers its own check at start-up
    services._area_code_checks.append(lambda zn: True)  # registrations use it (P3.4 hook)
    try:
        with pytest.raises(ConflictError) as e:
            services.update_op_zone(
                actor=actor, zone=z, changes={"area_code_bn": "গ", "area_code_en": "GA"}
            )
        assert e.value.code == "AREA_CODE_IN_USE"
        services.update_op_zone(
            actor=actor, zone=z, changes={"name_en": "Renamed"}
        )  # other fields stay editable
    finally:
        services._area_code_checks[:] = saved


def test_duplicate_area_codes_conflict(actor):
    zone("Z8", bn="খ", en="KHA")
    z = zone("Z9")
    with pytest.raises(ConflictError) as e:
        services.update_op_zone(
            actor=actor, zone=z, changes={"area_code_bn": "খ", "area_code_en": "KHA"}
        )
    assert e.value.code == "CODE_EXISTS"


def test_unknown_fields_and_bad_periods_are_refused(actor):
    z = zone()
    with pytest.raises(BusinessRuleError):
        services.update_op_zone(actor=actor, zone=z, changes={"code": "Z1"})
    with pytest.raises(BusinessRuleError) as e:
        services.update_op_zone(
            actor=actor,
            zone=z,
            changes={
                "effective_from": datetime.date(2026, 5, 1),
                "effective_to": datetime.date(2026, 1, 1),
            },
        )
    assert e.value.code == "VALIDITY_INVALID"


# ---------------------------------------------------------------- wards and derived boundaries


def test_zone_boundary_is_the_union_of_its_wards(actor):
    z1, z2 = zone("Z1"), zone("Z2", bn="খ", en="KHA")
    ward(1, z1, 90.40, 23.70)
    ward(2, z1, 90.41, 23.70)
    ward(3, z2, 90.42, 23.70)
    for z in (z1, z2):
        services.recompute_zone_boundary(z)
    z1.refresh_from_db()
    assert z1.boundary.geom_type == "MultiPolygon" and z1.boundary.valid
    assert z1.boundary.area == pytest.approx(0.01 * 0.02)  # two adjacent squares
    assert len(z1.boundary) == 1  # merged into one polygon


def test_a_zone_without_wards_has_no_boundary():
    z = zone()
    services.recompute_zone_boundary(z)
    assert z.boundary is None


def test_assign_wards_moves_them_recomputes_both_zones_and_audits(actor):
    z1, z2 = zone("Z1"), zone("Z2", bn="খ", en="KHA")
    ws = [ward(n, z1, 90.40 + 0.01 * i, 23.70) for i, n in enumerate((1, 2, 3))]
    services.recompute_zone_boundary(z1)
    moved = services.assign_wards(
        actor=actor, zone_id=z2.pk, ward_ids=[ws[1].pk, ws[2].pk, ws[2].pk]
    )
    assert [w.number for w in moved] == [2, 3]
    z1.refresh_from_db()
    z2.refresh_from_db()
    assert z1.boundary.area == pytest.approx(0.0001) and z2.boundary.area == pytest.approx(0.0002)
    assert z1.boundary.area + z2.boundary.area == pytest.approx(
        sum(w.boundary.area for w in Ward.objects.all())
    )
    rows = AuditLog.objects.filter(entity="geo.ward")
    assert rows.count() == 2
    assert {(r.before["op_zone"], r.after["op_zone"]) for r in rows} == {("Z1", "Z2")}


def test_assigning_to_the_current_zone_changes_nothing(actor):
    z1 = zone("Z1")
    w = ward(1, z1, 90.40, 23.70)
    assert services.assign_wards(actor=actor, zone_id=z1.pk, ward_ids=[w.pk]) == []
    assert AuditLog.objects.count() == 0


def test_assign_wards_rejects_unknown_ids_and_zones_atomically(actor):
    import uuid

    z1, z2 = zone("Z1"), zone("Z2", bn="খ", en="KHA")
    w = ward(1, z1, 90.40, 23.70)
    with pytest.raises(BusinessRuleError) as e:
        services.assign_wards(actor=actor, zone_id=z2.pk, ward_ids=[w.pk, uuid.uuid4()])
    assert e.value.code == "WARD_UNKNOWN"
    with pytest.raises(BusinessRuleError) as e:
        services.assign_wards(actor=actor, zone_id=uuid.uuid4(), ward_ids=[w.pk])
    assert e.value.code == "ZONE_NOT_FOUND"
    w.refresh_from_db()
    assert w.op_zone_id == z1.pk


def test_updating_a_ward_boundary_or_active_flag_recomputes_its_zone(actor):
    z1 = zone("Z1")
    w1, w2 = ward(1, z1, 90.40, 23.70), ward(2, z1, 90.41, 23.70)
    services.recompute_zone_boundary(z1)
    services.update_ward(actor=actor, ward=w2, changes={"is_active": False})
    z1.refresh_from_db()
    assert z1.boundary.area == pytest.approx(0.0001)
    services.update_ward(actor=actor, ward=w1, changes={"boundary": square(90.40, 23.70, 0.02)})
    z1.refresh_from_db()
    w1.refresh_from_db()
    assert z1.boundary.area == pytest.approx(0.0004)
    assert w1.boundary_source == BoundarySource.OFFICIAL
    row = AuditLog.objects.filter(entity="geo.ward", entity_id=str(w1.pk)).latest("at")
    assert row.after["boundary_changed"] is True and "boundary" not in row.after


def test_ward_update_refuses_zone_moves_and_unknown_admin_zone(actor):
    import uuid

    z1 = zone("Z1")
    w = ward(1, z1, 90.40, 23.70)
    with pytest.raises(BusinessRuleError):
        services.update_ward(actor=actor, ward=w, changes={"op_zone_id": z1.pk})
    with pytest.raises(BusinessRuleError) as e:
        services.update_ward(actor=actor, ward=w, changes={"admin_zone_id": uuid.uuid4()})
    assert e.value.code == "ADMIN_ZONE_NOT_FOUND"


def test_import_wards_replaces_boundaries_by_number_and_keeps_ids(actor):
    z1 = zone("Z1")
    w = ward(7, z1, 90.40, 23.70)
    feats = [
        {
            "type": "Feature",
            "properties": {"NO": "7", "BN": "সাত"},
            "geometry": square(90.41, 23.71, 0.02),
        },
        {"type": "Feature", "properties": {"NO": 99}, "geometry": square(90.41, 23.71)},
        {"type": "Feature", "properties": {}, "geometry": square(90.41, 23.71)},
    ]
    result = services.import_ward_features(
        actor=actor, features=feats, number_field="NO", source="OFFICIAL", name_bn_field="BN"
    )
    assert result == {"updated": [7], "skipped": [99, -1]}
    same = Ward.objects.get(number=7)
    assert same.pk == w.pk and same.boundary_source == "OFFICIAL" and same.name_bn == "সাত"
    assert same.boundary.area == pytest.approx(0.0004)
    z1.refresh_from_db()
    assert z1.boundary.area == pytest.approx(0.0004)


# ---------------------------------------------------------------- geometry validation


def test_geometry_accepts_feature_geometry_and_json_text_and_wraps_to_multi():
    line = {"type": "LineString", "coordinates": [[90.40, 23.70], [90.41, 23.71]]}
    for data in (
        line,
        {"type": "Feature", "geometry": line, "properties": {}},
        json.dumps(line),
        {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": line}]},
    ):
        g = geometry.to_multi(data, geometry.LINES)
        assert g.geom_type == "MultiLineString" and g.srid == 4326


@pytest.mark.parametrize(
    "data",
    [
        {"type": "Point", "coordinates": [90.4, 23.7]},
        {
            "type": "Polygon",
            "coordinates": [[[90.4, 23.7], [90.41, 23.7], [90.41, 23.71], [90.4, 23.7]]],
        },
        "not json",
        None,
        {"type": "FeatureCollection", "features": []},
        {"type": "LineString", "coordinates": []},
    ],
)
def test_wrong_types_and_unreadable_input_are_refused(data):
    with pytest.raises(BusinessRuleError) as e:
        geometry.to_multi(data, geometry.LINES)
    assert e.value.code == "GEOMETRY_TYPE"


def test_geometry_outside_the_dscc_bbox_is_refused():
    far = {"type": "LineString", "coordinates": [[91.0, 23.7], [91.1, 23.71]]}
    with pytest.raises(BusinessRuleError) as e:
        geometry.to_multi(far, geometry.LINES)
    assert e.value.code == "GEOMETRY_OUTSIDE_BBOX" and e.value.data["bbox"] == [
        90.33,
        23.66,
        90.5,
        23.78,
    ]
    partly = {"type": "LineString", "coordinates": [[90.40, 23.70], [90.60, 23.70]]}
    with pytest.raises(BusinessRuleError):
        geometry.to_multi(partly, geometry.LINES)


BOWTIE = {
    "type": "Polygon",
    "coordinates": [
        [[90.40, 23.70], [90.42, 23.72], [90.42, 23.70], [90.40, 23.72], [90.40, 23.70]]
    ],
}


def test_invalid_geometry_is_refused_unless_the_admin_chooses_to_repair_it():
    with pytest.raises(BusinessRuleError) as e:
        geometry.to_multi(BOWTIE, geometry.POLYGONS)
    assert e.value.code == "GEOMETRY_INVALID"
    fixed = geometry.to_multi(BOWTIE, geometry.POLYGONS, make_valid=True)
    assert fixed.valid and fixed.geom_type == "MultiPolygon"


# ---------------------------------------------------------------- routes, roads, slow areas


def test_save_route_creates_updates_and_audits_without_geometry(actor):
    z = zone()
    line = {"type": "LineString", "coordinates": [[90.40, 23.70], [90.41, 23.71]]}
    route = services.save_route(
        actor=actor,
        instance=None,
        data={
            "op_zone_id": z.pk,
            "code": "R1",
            "name_bn": "রুট",
            "name_en": "Route",
            "geometry": line,
        },
    )
    assert route.boundary_source == "OFFICIAL" and route.geom.geom_type == "MultiLineString"
    services.save_route(
        actor=actor, instance=route, data={"status": "APPROVED", "approval_ref": "A-1"}
    )
    route.refresh_from_db()
    assert route.status == "APPROVED"
    rows = AuditLog.objects.filter(entity="geo.route").order_by("id")
    assert rows[0].before is None and rows[1].before["status"] == "DRAFT"
    assert rows[1].after["geometry_changed"] is False and "geom" not in rows[0].after


def test_save_route_validates_zone_period_code_and_geometry(actor):
    import uuid

    z = zone()
    line = {"type": "LineString", "coordinates": [[90.40, 23.70], [90.41, 23.71]]}
    base = {"op_zone_id": z.pk, "code": "R1", "name_bn": "রুট", "name_en": "Route", "geometry": line}
    with pytest.raises(BusinessRuleError) as e:
        services.save_route(actor=actor, instance=None, data={**base, "op_zone_id": uuid.uuid4()})
    assert e.value.code == "ZONE_NOT_FOUND"
    with pytest.raises(BusinessRuleError) as e:
        services.save_route(
            actor=actor,
            instance=None,
            data={
                **base,
                "valid_from": datetime.date(2026, 5, 1),
                "valid_to": datetime.date(2026, 1, 1),
            },
        )
    assert e.value.code == "VALIDITY_INVALID"
    with pytest.raises(BusinessRuleError) as e:
        services.save_route(
            actor=actor, instance=None, data={k: v for k, v in base.items() if k != "geometry"}
        )
    assert e.value.code == "GEOMETRY_TYPE"
    services.save_route(actor=actor, instance=None, data=base)
    with pytest.raises(ConflictError) as e:
        services.save_route(actor=actor, instance=None, data=base)
    assert e.value.code == "CODE_EXISTS"
    assert Route.objects.count() == 1


def test_restricted_road_upload_is_refused_outside_the_bbox_and_saved_inside(actor):
    inside = {"type": "LineString", "coordinates": [[90.40, 23.70], [90.41, 23.71]]}
    road = services.save_restricted_road(
        actor=actor,
        instance=None,
        data={"name_bn": "সড়ক", "name_en": "Road", "reason": "EXPRESSWAY", "geometry": inside},
    )
    assert RestrictedRoad.objects.get(pk=road.pk).geom.geom_type == "MultiLineString"
    with pytest.raises(BusinessRuleError):
        services.save_restricted_road(
            actor=actor,
            instance=None,
            data={
                "name_bn": "ক",
                "name_en": "x",
                "reason": "DECLARED",
                "geometry": {"type": "LineString", "coordinates": [[10, 10], [11, 11]]},
            },
        )


def test_slow_area_speed_comes_from_the_rule_not_from_code(actor, seeded):
    from apps.core.models import RegulatoryRule

    area = services.save_slow_area(
        actor=actor,
        instance=None,
        data={
            "name_bn": "ক",
            "name_en": "School",
            "kind": "SCHOOL",
            "geometry": square(90.40, 23.70),
        },
    )
    assert area.speed_limit_kmh == 15
    RegulatoryRule.objects.filter(code="SLOW_AREA_SPEED_KMH").update(value=10)
    from apps.core import rules

    rules.bump_version()
    other = services.save_slow_area(
        actor=actor,
        instance=None,
        data={
            "name_bn": "ক",
            "name_en": "Hospital",
            "kind": "HOSPITAL",
            "geometry": square(90.42, 23.70),
        },
    )
    assert other.speed_limit_kmh == 10
    explicit = services.save_slow_area(
        actor=actor,
        instance=None,
        data={
            "name_bn": "ক",
            "name_en": "Mosque",
            "kind": "WORSHIP",
            "speed_limit_kmh": 12,
            "geometry": square(90.44, 23.70),
        },
    )
    assert explicit.speed_limit_kmh == 12 and SlowArea.objects.count() >= 3


# ---------------------------------------------------------------- selectors


def test_point_lookups_inside_outside_and_on_a_shared_edge(actor):
    z1, z2 = zone("Z1"), zone("Z2", bn="খ", en="KHA")
    w1, w2 = ward(1, z1, 90.40, 23.70), ward(2, z2, 90.41, 23.70)
    for z in (z1, z2):
        services.recompute_zone_boundary(z)
    assert selectors.zone_for_point(90.405, 23.705) == z1
    assert selectors.ward_for_point(90.415, 23.705) == w2
    assert (
        selectors.zone_for_point(90.41, 23.705) == z1
    )  # shared edge: first by code, deterministic
    assert selectors.ward_for_point(90.41, 23.705) == w1
    assert selectors.zone_for_point(90.45, 23.75) is None and selectors.ward_for_point(0, 0) is None


def test_geojson_collections_have_the_documented_properties(actor, seeded):
    zones = selectors.zones_geojson()
    assert zones["type"] == "FeatureCollection" and len(zones["features"]) == 4
    props = zones["features"][0]["properties"]
    assert {"code", "name_bn", "name_en", "colour_hex", "area_code_bn", "area_code_en"} <= set(
        props
    )
    assert zones["features"][0]["geometry"]["type"] == "MultiPolygon"
    wards = selectors.wards_geojson(zone=OpZone.objects.get(code="Z3"))
    assert len(wards["features"]) == 13
    assert {"code", "name_bn", "name_en", "colour_hex", "number", "boundary_source"} <= set(
        wards["features"][0]["properties"]
    )
    assert {f["properties"]["colour_hex"] for f in wards["features"]} == {"#7B4BC4"}
    for kind, n in (("routes", 2), ("restricted-roads", 2), ("slow-areas", 2)):
        layer = selectors.layers_geojson(kind)
        assert len(layer["features"]) == n and all(
            f["properties"]["boundary_source"] == "SAMPLE" for f in layer["features"]
        )
    with pytest.raises(ValueError):
        selectors.layers_geojson("nope")
