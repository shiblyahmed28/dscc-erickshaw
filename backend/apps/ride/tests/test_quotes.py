"""The app's quotes and the homepage's fare box."""

from datetime import timedelta
from decimal import Decimal

import pytest
import time_machine
from django.utils import timezone
from rest_framework.test import APIClient

from apps.ride.models import Place, Quote
from apps.ride.throttles import PublicFareThrottle

from .conftest import ACCOUNT, GULISTAN, SADARGHAT, UTTARA, point

pytestmark = pytest.mark.django_db
QUOTES = "/api/v1/ride/quotes/"
FARE = "/api/v1/public/ride/fare/"
BOX = "/api/v1/public/ride/places/"
NOON = "2026-12-26T12:00:00+06:00"


def ends(a=SADARGHAT, b=GULISTAN, **kw):
    return {
        "pickup": {"lat": a[1], "lng": a[0]},
        "drop": {"lat": b[1], "lng": b[0]},
        **kw,
    }


def code(response):
    return response.json()["code"]


@pytest.fixture
def ready(ride_on, area, make_tariff):
    return make_tariff(zone_multiplier={"Z1": "1.20"})


@time_machine.travel(NOON, tick=False)
def test_a_quote_keeps_what_it_came_from(app, area, ride_on, make_tariff):
    tariff = make_tariff(zone_multiplier={"Z1": "1.20"})
    made = app.post(QUOTES, ends(party_size=2), format="json")
    assert made.status_code == 201, made.json()
    quote = Quote.objects.get()
    assert (quote.tariff, str(quote.created_for)) == (tariff, ACCOUNT)
    assert quote.pickup_zone is not None and quote.pickup_zone.code == "Z1"
    assert quote.breakdown["zone_multiplier"] == "1.20"
    assert quote.expires_at == timezone.now() + timedelta(seconds=300)
    # 2002 m x 1.3 = 2603 m: (30 + 1.603 x 12.50) x 1.2 = 60.05, up to 65
    assert quote.approximate is True
    assert quote.fare == Decimal("65.00")
    assert made.json()["fare"] == "65.00"
    assert made.json()["tariff_version"] == tariff.version_no


def test_a_later_tariff_does_not_change_a_quote(app, ready, make_tariff):
    first = app.post(QUOTES, ends(), format="json").json()
    make_tariff(base_fare=Decimal("90"), effective_from=timezone.now())
    second = app.post(QUOTES, ends(), format="json").json()
    assert Decimal(second["fare"]) > Decimal(first["fare"])
    assert Quote.objects.get(pk=first["id"]).tariff == ready


def test_a_quote_runs_out(app, ready):
    app.post(QUOTES, ends(), format="json")
    quote = Quote.objects.get()
    assert quote.is_valid
    with time_machine.travel(quote.expires_at, tick=False):
        assert not quote.is_valid


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (SADARGHAT, SADARGHAT, "RIDE_SAME_PLACE"),
        (SADARGHAT, (90.4130, 23.7085), "RIDE_TOO_NEAR"),  # about 50 m
        (UTTARA, GULISTAN, "RIDE_PICKUP_OUTSIDE"),
        (SADARGHAT, UTTARA, "RIDE_DROP_OUTSIDE"),
        ((90.361, 23.681), (90.479, 23.779), "RIDE_TOO_FAR"),  # 16 km straight, 21 by road
    ],
)
def test_the_refusals(app, ready, setting, a, b, expected):
    setting("RIDE_MAX_KM", 20)
    refused = app.post(QUOTES, ends(a, b), format="json")
    assert (refused.status_code, code(refused)) == (422, expected)
    assert Quote.objects.count() == 0


def test_the_limits_come_from_the_settings(app, ready, setting):
    setting("RIDE_MAX_KM", 1)
    assert code(app.post(QUOTES, ends(), format="json")) == "RIDE_TOO_FAR"
    setting("RIDE_MAX_KM", 25)
    setting("RIDE_MIN_M", 5000)
    assert code(app.post(QUOTES, ends(), format="json")) == "RIDE_TOO_NEAR"
    setting("RIDE_MAX_PARTY", 2)
    assert code(app.post(QUOTES, ends(party_size=3), format="json")) == "RIDE_PARTY_TOO_BIG"


def test_the_open_areas_are_a_setting(app, ready, area, setting):
    setting("RIDE_SERVICE_AREAS", ["OTHER"])
    assert code(app.post(QUOTES, ends(), format="json")) == "RIDE_PICKUP_OUTSIDE"
    setting("RIDE_SERVICE_AREAS", ["DSCC"])
    assert app.post(QUOTES, ends(), format="json").status_code == 201
    area.is_active = False
    area.save()
    assert code(app.post(QUOTES, ends(), format="json")) == "RIDE_PICKUP_OUTSIDE"


@time_machine.travel(NOON, tick=False)
def test_a_booking_is_priced_at_its_own_time(app, area, ride_on, make_tariff):
    now = timezone.now()
    make_tariff()
    coming = make_tariff(effective_from=now + timedelta(days=1), per_km=Decimal("20"))
    when = now + timedelta(days=1, hours=11)  # 23:00: night, and the coming tariff
    made = app.post(QUOTES, ends(prebook=True, pickup_at=when.isoformat()), format="json").json()
    assert made["tariff_version"] == coming.version_no
    assert made["breakdown"]["night"] is True
    assert made["breakdown"]["prebook_fee"] == "10.00"


@pytest.mark.parametrize("ahead", [None, timedelta(minutes=29), timedelta(days=3, minutes=1)])
def test_a_booking_names_a_time_in_the_window(app, ready, ahead):
    when = None if ahead is None else (timezone.now() + ahead).isoformat()
    refused = app.post(QUOTES, ends(prebook=True, pickup_at=when), format="json")
    assert code(refused) == "RIDE_PREBOOK_TIME"


def test_no_fare_while_the_module_is_off_or_has_no_tariff(app, area, setting):
    assert code(app.post(QUOTES, ends(), format="json")) == "RIDE_OFF"
    setting("RIDE_ENABLED", True)
    assert code(app.post(QUOTES, ends(), format="json")) == "RIDE_NO_TARIFF"


@pytest.mark.parametrize("path", ["quotes/", "places/", "reverse/"])
def test_the_app_needs_a_ride_account(staff, ready, path):
    """Nobody is signed in without the ride token; a portal's session does not count."""
    url = f"/api/v1/ride/{path}"
    for client in (APIClient(), staff("ride.view")):
        call = client.post if path == "quotes/" else client.get
        assert call(url, ends(), format="json").status_code in (401, 403)


# ------------------------------------------------------------------ landmarks in the app
@pytest.fixture
def landmarks(zone):
    return [
        Place.objects.create(
            name_bn="সদরঘাট", name_en="Sadarghat", location=point(SADARGHAT), zone=zone, sort=1
        ),
        Place.objects.create(
            name_bn="গুলিস্তান", name_en="Gulistan", location=point(GULISTAN), zone=zone, sort=2
        ),
        Place.objects.create(
            name_bn="পুরোনো", name_en="Old", location=point(GULISTAN), is_active=False
        ),
    ]


def test_landmarks_by_either_name(app, landmarks):
    url = "/api/v1/ride/places/"
    assert [p["name_en"] for p in app.get(url).json()] == ["Sadarghat", "Gulistan"]
    assert [p["name_en"] for p in app.get(url, {"q": "গুলি"}).json()] == ["Gulistan"]
    assert [p["name_en"] for p in app.get(url, {"q": "sadar"}).json()] == ["Sadarghat"]


def test_what_to_call_a_point(app, landmarks, monkeypatch):
    url = "/api/v1/ride/reverse/"
    near = app.get(url, {"lat": 23.7090, "lng": 90.4127}).json()
    assert near == {"kind": "PLACE", "name_bn": "সদরঘাট", "name_en": "Sadarghat"}
    far = {"lat": 23.7160, "lng": 90.4100}
    assert app.get(url, far).json()["kind"] == "WARD"
    monkeypatch.setattr("apps.ride.routing.street", lambda p: "Johnson Road")
    assert app.get(url, far).json()["name_en"] == "Johnson Road"
    assert app.get(url, {"lat": 99, "lng": 90}).status_code == 400


# ------------------------------------------------------------------ the homepage
def test_the_fare_box_needs_no_account_and_keeps_nothing(ready, landmarks):
    client = APIClient()
    box = client.get(BOX).json()
    assert box["enabled"] is True
    assert set(box["places"][0]) == {"id", "name_bn", "name_en"}
    a, b = landmarks[:2]
    fare = client.get(FARE, {"from_place": a.pk, "to_place": b.pk})
    assert fare.status_code == 200
    assert set(fare.json()) == {"fare", "distance_m", "duration_s", "approximate", "night"}
    by_point = client.get(
        FARE,
        {
            "from_lat": SADARGHAT[1],
            "from_lng": SADARGHAT[0],
            "to_lat": GULISTAN[1],
            "to_lng": GULISTAN[0],
        },
    )
    assert by_point.json() == fare.json()
    assert Quote.objects.count() == 0


def test_the_fare_box_refuses_plainly(ready, landmarks):
    client = APIClient()
    a, _, old = landmarks
    assert client.get(FARE, {"from_place": a.pk}).status_code == 400
    assert code(client.get(FARE, {"from_place": a.pk, "to_place": a.pk})) == "RIDE_SAME_PLACE"
    assert code(client.get(FARE, {"from_place": a.pk, "to_place": old.pk})) == "PLACE_NOT_FOUND"


@pytest.mark.parametrize("switch", ["RIDE_ENABLED", "RIDE_HOMEPAGE_FARE_BOX"])
def test_the_fare_box_goes_with_its_switches(ready, landmarks, setting, switch):
    setting(switch, False)
    client = APIClient()
    assert client.get(BOX).json() == {"enabled": False, "places": []}
    a, b = landmarks[:2]
    assert code(client.get(FARE, {"from_place": a.pk, "to_place": b.pk})) == "RIDE_OFF"


def test_no_tariff_no_fare_box(ride_on, landmarks):
    assert APIClient().get(BOX).json()["enabled"] is False


def test_the_fare_box_is_throttled_by_address(ready, landmarks, monkeypatch):
    monkeypatch.setattr(PublicFareThrottle, "rate", "2/min", raising=False)
    client = APIClient()
    a, b = landmarks[:2]
    query = {"from_place": a.pk, "to_place": b.pk}
    answers = [client.get(FARE, query).status_code for _ in range(3)]
    assert answers == [200, 200, 429]
    assert client.get(FARE, query, REMOTE_ADDR="10.9.8.7").status_code == 200
