from datetime import date

import pytest

from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.fleet.tests.factories import make_person, make_ward, make_zone
from apps.geo import place_services as ps
from apps.geo import selectors
from apps.geo.enums import GarageStatus
from apps.geo.models import ChargingPoint, Garage, ParkingArea

pytestmark = pytest.mark.django_db
IN_W1 = (90.405, 23.705)  # inside make_ward(.., x=90.40, y=23.70)


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user("g@dscc.local", "pw-12345-test", user_type="STAFF")


@pytest.fixture
def wards():
    z = make_zone()
    return make_ward(1, z, 90.40, 23.70), make_ward(2, z, 90.42, 23.70)


def garage(actor, **kw):
    kw.setdefault("lon", IN_W1[0])
    kw.setdefault("lat", IN_W1[1])
    kw.setdefault("name_bn", "গ্যারেজ")
    kw.setdefault("name_en", "Garage")
    # a garage comes only from a licence (ADR-X59 point 1); these tests are about the place
    # service's own rules, so the garage stands in for a licensed one
    kw.setdefault("by_licence", True)
    return ps.create_place(actor=actor, kind="garage", **kw)


def test_the_ward_is_detected_from_the_map_click_and_the_number_is_assigned(actor, wards):
    g = garage(actor)
    assert (
        g.ward == wards[0] and g.garage_no.startswith("GAR-") and g.status == GarageStatus.PENDING
    )
    assert (round(g.location.x, 3), round(g.location.y, 3)) == IN_W1
    row = AuditLog.objects.get(entity="geo.garage", action=AuditAction.CREATE)
    assert row.after["ward_id"] == str(wards[0].pk) and row.after["location"] == [90.405, 23.705]
    assert garage(actor).garage_no != g.garage_no


def test_overriding_the_detected_ward_needs_a_reason(actor, wards):
    with pytest.raises(BusinessRuleError) as e:
        garage(actor, ward_id=wards[1].pk)
    assert e.value.code == "WARD_OVERRIDE_REASON_REQUIRED"
    g = garage(actor, ward_id=wards[1].pk, ward_override_reason="Gate is on the other road")
    assert g.ward == wards[1]
    row = AuditLog.objects.get(entity="geo.garage", entity_id=str(g.pk))
    assert row.after["ward_override_reason"] == "Gate is on the other road"
    assert row.after["detected_ward_id"] == str(wards[0].pk)
    assert garage(actor, ward_id=wards[0].pk).ward == wards[0]  # the detected ward needs no reason


def test_a_point_outside_every_ward_needs_a_chosen_ward(actor, wards):
    outside = {"lon": 90.49, "lat": 23.77}
    with pytest.raises(BusinessRuleError) as e:
        garage(actor, **outside)
    assert e.value.code == "WARD_NOT_FOUND"
    assert garage(actor, ward_id=wards[1].pk, **outside).ward == wards[1]
    with pytest.raises(BusinessRuleError) as e:
        garage(actor, ward_id="00000000-0000-0000-0000-000000000000")
    assert e.value.code == "WARD_NOT_FOUND"


@pytest.mark.parametrize(
    "lon,lat", [("x", 1), (None, 23.7), (200, 23.7), (90.4, 95), (float("nan"), 23.7)]
)
def test_bad_locations_are_refused(actor, wards, lon, lat):
    with pytest.raises(BusinessRuleError) as e:
        garage(actor, lon=lon, lat=lat)
    assert e.value.code == "LOCATION_INVALID"


def test_a_location_outside_the_dscc_box_is_refused(actor, wards):
    with pytest.raises(BusinessRuleError) as e:
        garage(actor, lon=91.5, lat=23.7)
    assert e.value.code == "GEOMETRY_OUTSIDE_BBOX"


def test_garage_owner_must_exist_and_can_be_cleared(actor, wards):
    owner = make_person(actor)
    g = garage(actor, owner_person_id=owner.pk)
    assert g.owner_person_id == owner.pk
    with pytest.raises(BusinessRuleError) as e:
        garage(actor, owner_person_id="00000000-0000-0000-0000-000000000000")
    assert e.value.code == "PERSON_NOT_FOUND"
    assert (
        ps.update_place(actor=actor, obj=g, kind="garage", owner_person_id=None).owner_person_id
        is None
    )


def test_update_moves_the_pin_and_redetects_the_ward(actor, wards):
    g = garage(actor)
    moved = ps.update_place(
        actor=actor,
        obj=g,
        kind="garage",
        lon=90.425,
        lat=23.705,
        capacity=12,
        has_charging=True,
        uses_solar=True,
    )
    assert (
        moved.ward == wards[1] and moved.capacity == 12 and moved.has_charging and moved.uses_solar
    )
    row = AuditLog.objects.filter(entity="geo.garage", action=AuditAction.UPDATE).latest("at")
    assert row.before["ward_id"] == str(wards[0].pk) and row.after["ward_id"] == str(wards[1].pk)
    same = ps.update_place(actor=actor, obj=moved, kind="garage", name_en="Renamed")
    assert same.ward == wards[1] and same.location.x == moved.location.x
    with pytest.raises(TypeError):
        ps.update_place(actor=actor, obj=g, kind="garage", garage_no="X")
    with pytest.raises(TypeError):
        ps.create_place(
            actor=actor, kind="garage", lon=90.405, lat=23.705, nonsense=1, by_licence=True
        )


def test_status_changes_need_a_reason_when_closing_and_nothing_is_deleted(actor, wards):
    g = garage(actor)
    assert (
        ps.set_place_status(actor=actor, obj=g, kind="garage", status="APPROVED").status
        == "APPROVED"
    )
    with pytest.raises(BusinessRuleError) as e:
        ps.set_place_status(actor=actor, obj=g, kind="garage", status="SUSPENDED")
    assert e.value.code == "REASON_REQUIRED"
    assert (
        ps.set_place_status(
            actor=actor, obj=g, kind="garage", status="CLOSED", reason="Closed down"
        ).status
        == "CLOSED"
    )
    with pytest.raises(ValueError):
        ps.set_place_status(actor=actor, obj=g, kind="garage", status="NOPE")
    assert Garage.objects.count() == 1


def test_charging_points_and_parking_areas_share_the_pattern(actor, wards):
    c = ps.create_place(
        actor=actor,
        kind="charging_point",
        lon=IN_W1[0],
        lat=IN_W1[1],
        name_bn="চার্জিং",
        name_en="Charging 1",
        capacity=6,
        licence_no="L-1",
        licence_valid_to=date(2027, 1, 1),
        operator_name="Sample Op",
    )
    p = ps.create_place(
        actor=actor,
        kind="parking_area",
        lon=90.425,
        lat=23.705,
        name_bn="পার্কিং",
        name_en="Parking 1",
        capacity=30,
    )
    assert (
        isinstance(c, ChargingPoint)
        and c.ward == wards[0]
        and isinstance(p, ParkingArea)
        and p.ward == wards[1]
    )
    assert {r.entity for r in AuditLog.objects.filter(action=AuditAction.CREATE)} == {
        "geo.charging_point",
        "geo.parking_area",
    }
    assert (
        ps.set_place_status(actor=actor, obj=c, kind="charging_point", status="APPROVED").status
        == "APPROVED"
    )
    assert ps.licence_valid(date(2027, 1, 1), date(2026, 12, 31)) and not ps.licence_valid(
        date(2026, 1, 1), date(2026, 12, 31)
    )
    assert ps.licence_valid(None, date(2026, 12, 31))


def test_geojson_builders(actor, wards):
    g = garage(actor, name_en="Garage A", has_charging=True)
    c = ps.create_place(
        actor=actor,
        kind="charging_point",
        lon=IN_W1[0],
        lat=IN_W1[1],
        name_bn="চ",
        name_en="Charge",
    )
    a = selectors.garages_geojson(Garage.objects.all())
    assert a["type"] == "FeatureCollection" and len(a["features"]) == 1
    f = a["features"][0]
    assert f["id"] == str(g.pk) and f["geometry"]["type"] == "Point"
    assert f["properties"]["kind"] == "GARAGE" and f["properties"]["garage_no"] == g.garage_no
    assert (
        f["properties"]["op_zone"] == "Z9"
        and f["properties"]["colour_hex"] == "#1F6FD1"
        and f["properties"]["has_charging"]
    )
    b = selectors.places_geojson(ChargingPoint.objects.all(), "CHARGING_POINT")
    assert (
        b["features"][0]["id"] == str(c.pk)
        and b["features"][0]["properties"]["kind"] == "CHARGING_POINT"
    )
    assert (
        selectors.get_garage(g.pk) == g
        and selectors.get_garage("00000000-0000-0000-0000-000000000000") is None
    )
