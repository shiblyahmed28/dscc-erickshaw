"""R1.3: structured addresses: resolve_address, the garage address and the map endpoints."""

import pytest
from django.contrib.gis.geos import Point
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.geo import address as geo_address
from apps.geo import area_services as svc
from apps.geo import place_services
from apps.geo.enums import UnlistedStatus
from apps.geo.models import SRID, AdminZone, Area, OpZone, UnlistedArea, Ward

pytestmark = pytest.mark.django_db


@pytest.fixture
def two_wards(seeded):
    ward = Ward.objects.order_by("number").first()
    other = Ward.objects.exclude(pk=ward.pk).exclude(op_zone=ward.op_zone).first()
    return ward, other


@pytest.fixture
def area(actor, two_wards):
    ward, _ = two_wards
    return svc.save_area(
        actor=actor,
        instance=None,
        data={"ward_id": ward.pk, "name_en": "Test Para", "name_bn": "টেস্ট পাড়া"},
    )


def test_area_fills_ward_and_zone(area, two_wards):
    ward, _ = two_wards
    r = geo_address.resolve_address(area_id=area.pk, address_line="House 4")
    assert r.ward == ward and r.op_zone == ward.op_zone and not r.ward_overridden
    assert "টেস্ট পাড়া" in r.text and "House 4" in r.text


def test_changed_ward_is_flagged_and_keeps_the_areas_zone(area, two_wards):
    ward, other = two_wards
    r = geo_address.resolve_address(area_id=area.pk, ward_id=other.pk)
    assert r.ward == other and r.ward_overridden
    assert r.op_zone == ward.op_zone  # decision R-D3: the area's zone, not the new ward's


def test_area_zone_override_wins_over_ward_default(actor, area, two_wards):
    _ward, other = two_wards
    svc.save_area(actor=actor, instance=area, data={"op_zone_override_id": other.op_zone_id})
    assert geo_address.resolve_address(area_id=area.pk).op_zone == other.op_zone


def test_other_area_needs_a_ward(two_wards):
    ward, _ = two_wards
    with pytest.raises(BusinessRuleError) as e:
        geo_address.resolve_address(area_other_text="New Basti")
    assert e.value.code == "ADDRESS_WARD_REQUIRED"
    r = geo_address.resolve_address(area_other_text="New Basti", ward_id=ward.pk)
    assert r.area is None and r.ward == ward and r.op_zone == ward.op_zone


def test_unknown_or_inactive_area_is_refused(actor, area):
    svc.save_area(actor=actor, instance=area, data={"is_active": False})
    with pytest.raises(BusinessRuleError) as e:
        geo_address.resolve_address(area_id=area.pk)
    assert e.value.code == "ADDRESS_AREA_UNKNOWN"


def test_outside_dscc_only_for_the_permanent_address(two_wards):
    r = geo_address.resolve_address(
        is_outside_dscc=True, outside_text="Cumilla", allow_outside=True
    )
    assert r.is_outside_dscc and r.area is None and r.ward is None and r.op_zone is None
    with pytest.raises(BusinessRuleError) as e:
        geo_address.resolve_address(is_outside_dscc=True, outside_text="Cumilla")
    assert e.value.code == "ADDRESS_OUTSIDE_NOT_ALLOWED"
    with pytest.raises(BusinessRuleError) as e:
        geo_address.resolve_address(
            is_outside_dscc=True, outside_text="x", allow_outside=True, require_inside=True
        )
    assert e.value.code == "ADDRESS_MUST_BE_INSIDE"
    with pytest.raises(BusinessRuleError) as e:
        geo_address.resolve_address(is_outside_dscc=True, allow_outside=True)
    assert e.value.code == "ADDRESS_OUTSIDE_TEXT_REQUIRED"


def test_inside_required_without_area_is_refused(two_wards):
    with pytest.raises(BusinessRuleError) as e:
        geo_address.resolve_address(require_inside=True)
    assert e.value.code == "ADDRESS_AREA_REQUIRED"


def test_other_text_reaches_the_unlisted_queue(actor, two_wards):
    ward, _ = two_wards
    r = geo_address.resolve_address(area_other_text="Brand New Basti", ward_id=ward.pk)
    geo_address.report_if_unlisted(actor=actor, address=r, source_ref="person:1")
    row = UnlistedArea.objects.get(ward=ward)
    assert row.status == UnlistedStatus.PENDING and row.text == "Brand New Basti"


# ---------------------------------------------------------------- garage


def test_garage_stores_the_area_and_the_display_address(actor, area, two_wards):
    ward, _ = two_wards
    centre = ward.boundary.point_on_surface
    g = place_services.create_place(
        actor=actor,
        kind="garage",
        lon=centre.x,
        lat=centre.y,
        name_bn="গ",
        name_en="G",
        area=area.pk,
        address_line="Road 2",
        # the garage comes from a licence (ADR-X59 point 1)
        by_licence=True,
    )
    assert g.area_id == area.pk and g.ward == ward
    assert "Road 2" in g.address_en and "Test Para" in g.address_en


# ---------------------------------------------------------------- map endpoints


@pytest.fixture
def mapper(django_user_model, grant, seeded):
    user = django_user_model.objects.create_user(
        "map@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "page.map")
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_admin_zone_geojson_has_outline_and_label(mapper):
    az = AdminZone.objects.exclude(boundary=None).first()
    if az is None:
        pytest.skip("no admin-zone boundary in the seed")
    data = mapper.get("/api/v1/geo/admin-zones/geojson/").json()
    first = data["features"][0]["properties"]
    assert first["code"] and "lat" in first and "lon" in first


def test_ward_geojson_has_label_points(mapper):
    data = mapper.get("/api/v1/geo/wards/geojson/").json()
    assert data["features"] and "lat" in data["features"][0]["properties"]


def test_area_points_and_search_carry_a_position(mapper, actor, two_wards):
    ward, _ = two_wards
    a = svc.save_area(actor=actor, instance=None, data={"ward_id": ward.pk, "name_en": "Pin Para"})
    a.location = Point(
        ward.boundary.point_on_surface.x, ward.boundary.point_on_surface.y, srid=SRID
    )
    a.save()
    found = mapper.get("/api/v1/geo/areas/", {"q": "Pin Para"}).json()
    assert found[0]["lat"] is not None and found[0]["lon"] is not None
    points = mapper.get("/api/v1/geo/areas/geojson/").json()
    assert any(f["properties"]["name_en"] == "Pin Para" for f in points["features"])


def test_zone_of_an_area_uses_the_wards_zone_by_default(area, two_wards):
    ward, _ = two_wards
    assert Area.objects.get(pk=area.pk).ward.op_zone == ward.op_zone
    assert OpZone.objects.filter(pk=ward.op_zone_id).exists()


def test_lookup_is_open_to_any_signed_in_user(django_user_model, seeded, area):
    citizen = django_user_model.objects.create_user(
        "c@x.local", "pw-12345-test", user_type="CITIZEN"
    )
    client = APIClient()
    assert client.get("/api/v1/geo/lookup/areas/").status_code in (401, 403)
    client.force_authenticate(citizen)
    rows = client.get("/api/v1/geo/lookup/areas/", {"q": "Test Para"}).json()
    assert rows[0]["name_en"] == "Test Para" and rows[0]["op_zone_code"]
    assert len(client.get("/api/v1/geo/lookup/wards/").json()) == 75
