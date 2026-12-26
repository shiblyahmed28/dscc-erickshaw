"""Landmarks and service areas on the officer pages, and the demonstration data."""

import json

import pytest
from django.contrib.gis.geos import MultiPolygon
from django.core.management import CommandError, call_command

from apps.core.models import AuditLog
from apps.geo.models import OpZone, Ward
from apps.ride import selectors
from apps.ride.models import Place, ServiceArea, Tariff

from .conftest import GULISTAN, SADARGHAT, box, point

pytestmark = pytest.mark.django_db
PLACES = "/api/v1/ride/admin/places/"
AREAS = "/api/v1/ride/admin/areas/"
SETTINGS = "settings.dscc.ride"


def place(**kw):
    values = {"name_bn": "সদরঘাট", "name_en": "Sadarghat", "lat": 23.7085, "lng": 90.4125}
    return {**values, **kw}


def shape(*corners):
    return json.loads(box(*corners).geojson)


def code(response):
    return response.json()["code"]


def test_a_landmark_gets_the_zone_of_its_point(staff, zone):
    client = staff(SETTINGS)
    made = client.post(PLACES, place(), format="json")
    assert made.status_code == 201
    assert made.json()["zone_code"] == "Z1"
    moved = client.patch(f"{PLACES}{made.json()['id']}/", {"lat": 23.75, "lng": 90.45}, "json")
    assert moved.json()["zone_code"] == ""
    assert AuditLog.objects.filter(entity="ride.place").count() == 2


def test_landmark_checks(staff, zone):
    client = staff(SETTINGS)
    pk = client.post(PLACES, place(), format="json").json()["id"]
    assert code(client.post(PLACES, place(), format="json")) == "RIDE_PLACE_NAME_TAKEN"
    assert code(client.patch(f"{PLACES}{pk}/", {"lat": 23.7}, "json")) == "LOCATION_INVALID"
    far = place(name_bn="ক", name_en="A", lat=10, lng=10)
    assert client.post(PLACES, far, format="json").status_code == 422
    off = client.patch(f"{PLACES}{pk}/", {"is_active": False}, "json")
    assert off.json()["is_active"] is False
    assert list(selectors.places()) == []


def test_a_zone_officer_works_on_the_landmarks_of_the_zone(staff, zone):
    other = OpZone.objects.create(
        code="Z2", area_code_bn="খ", area_code_en="KHA", name_bn="২", name_en="2",
        colour_name_bn="স", colour_name_en="g", colour_hex="#15803d",
    )  # fmt: skip
    Ward.objects.create(
        number=2, name_bn="২", name_en="2", op_zone=other, boundary=box(90.43, 23.70, 90.45, 23.74)
    )
    Place.objects.create(name_bn="ক", name_en="Mine", location=point(SADARGHAT), zone=zone)
    away = Place.objects.create(name_bn="খ", name_en="Other", location=point(GULISTAN), zone=other)
    client = staff(SETTINGS, scope_type="OP_ZONE", scope_ids=[str(zone.pk)])
    assert [p["name_en"] for p in client.get(PLACES).json()] == ["Mine"]
    assert client.patch(f"{PLACES}{away.pk}/", {"sort": 1}, "json").status_code == 404
    refused = client.post(PLACES, place(name_bn="গ", name_en="C", lng=90.44), format="json")
    assert (refused.status_code, code(refused)) == (403, "OUTSIDE_YOUR_AREA")
    assert not Place.objects.filter(name_en="C").exists()
    # the areas are the city's: read, not changed
    body = {
        "code": "NEW",
        "name_bn": "ক",
        "name_en": "A",
        "boundary": shape(90.4, 23.7, 90.5, 23.8),
    }
    assert client.get(AREAS).status_code == 200
    assert client.post(AREAS, body, format="json").status_code == 403


def test_a_service_area(staff, zone):
    client = staff(SETTINGS)
    body = {"code": "OLD", "name_bn": "পুরান ঢাকা", "name_en": "Old Dhaka",
            "boundary": shape(90.40, 23.70, 90.42, 23.72)}  # fmt: skip
    made = client.post(AREAS, body, format="json")
    assert made.status_code == 201
    assert made.json()["boundary"]["type"] == "MultiPolygon"
    assert selectors.in_service(point(SADARGHAT)) and not selectors.in_service(point(GULISTAN))
    assert code(client.post(AREAS, body, format="json")) == "RIDE_AREA_CODE_TAKEN"
    url = f"{AREAS}{made.json()['id']}/"
    client.patch(url, {"boundary": shape(90.40, 23.70, 90.42, 23.74)}, "json")
    assert selectors.in_service(point(GULISTAN))
    wrong = client.patch(url, {"boundary": {"type": "Point", "coordinates": [90.4, 23.7]}}, "json")
    assert (wrong.status_code, code(wrong)) == (422, "GEOMETRY_TYPE")


@pytest.mark.parametrize("url", [PLACES, AREAS])
def test_who_may_change_the_map(staff, area, url):
    assert staff().get(url).status_code == 403
    reader = staff("ride.view")
    assert reader.get(url).status_code == 200
    assert reader.post(url, {}, format="json").status_code == 403
    assert reader.patch(f"{url}{area.pk}/", {}, "json").status_code == 403


def test_a_road_between_two_wards_belongs_to_the_nearest(zone):
    assert selectors.zone_of(point((90.4203, 23.72))) == zone  # about 30 m beyond the outline
    assert selectors.zone_of(point((90.4230, 23.72))) is None


# ------------------------------------------------------------------ demonstration data
def test_the_demo_area_has_no_gap_along_the_roads(zone, settings):
    settings.DEBUG = True
    east = OpZone.objects.create(
        code="Z2", area_code_bn="খ", area_code_en="KHA", name_bn="জোন ২", name_en="Zone 2",
        colour_name_bn="লাল", colour_name_en="Red", colour_hex="#b91c1c",
        boundary=box(90.4203, 23.70, 90.44, 23.74),
    )  # fmt: skip
    zone.boundary = box(90.40, 23.70, 90.42, 23.74)
    zone.save()
    call_command("seed_ride_demo")
    assert east.boundary is not None
    assert selectors.in_service(point((90.42015, 23.72)))
    assert not selectors.in_service(point((90.4420, 23.72)))


def test_the_demo_data_is_made_once(zone, settings, capsys):
    zone.boundary = MultiPolygon(*box(90.40, 23.70, 90.42, 23.74), srid=4326)
    zone.save()
    settings.DEBUG = True
    for _ in range(2):
        call_command("seed_ride_demo")
    assert Tariff.objects.count() == ServiceArea.objects.count() == 1
    assert Place.objects.filter(is_active=True).count() >= 30
    assert selectors.ride_enabled() is False  # switching it on is an administrator's decision


def test_the_demo_data_is_refused_in_production(zone, settings):
    settings.DEBUG = False
    settings.ALLOW_DEMO_SEED = False
    with pytest.raises(CommandError):
        call_command("seed_ride_demo")
    assert not Place.objects.exists()
