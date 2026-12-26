"""RD1.3: the trips over HTTP and over the web socket, the push, and who sees what."""

import asyncio
import json
from datetime import timedelta
from typing import Any

import pytest
from asgiref.sync import sync_to_async
from asgiref.testing import ApplicationCommunicator
from django.contrib.auth import get_user_model
from django.db import connections
from django.utils import timezone
from rest_framework.test import APIClient

from apps.ride import consumers, dispatch, live, onboarding, push, tokens, trips
from apps.ride.account_models import RideDevice
from apps.ride.trip_models import Trip, TripOffer
from config.asgi_rt import application

from .conftest import SADARGHAT
from .trip_helpers import ask, beside, make_quote, make_ride_driver, make_rider, place

API = "/api/v1/ride"


@pytest.fixture(autouse=True)
def _world(db, ride_on, area, setting, monkeypatch):
    setting("RIDE_BLOCK_IF_FITNESS_EXPIRED", False)
    monkeypatch.setattr(dispatch, "next_round", lambda *a, **k: None)
    yield
    for key in live.client().scan_iter(match=live._k("*")):
        live.client().delete(key)


@pytest.fixture
def clerk():
    return get_user_model().objects.create_user("clerk@dscc.local", "pw-12345-test")


@pytest.fixture
def tariff(make_tariff):
    return make_tariff(per_wait_min="2.00", free_wait_min=5, cancel_fee_after_arrival="20.00")


def token_of(account):
    device = RideDevice.objects.create(
        account=account, device_id=f"dev-{account.pk}", platform="ANDROID"
    )
    return tokens.open_session(device).access_token


def phone(account):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token_of(account)}")
    return client


# ------------------------------------------------------------------ over HTTP
def test_a_whole_trip_over_http(tariff, clerk, zone):
    rider, driver = make_rider(), make_ride_driver(clerk, zone)
    r, d = phone(rider), phone(driver.account)
    lng, lat = SADARGHAT
    here = {"lat": lat, "lng": lng, "accuracy": 8}
    assert d.post(f"{API}/driver/location/", here).json()["problem"] == "RIDE_OFFLINE"
    status = d.get(f"{API}/driver/status/").json()
    car = status["vehicles"][0]["vehicle_id"]
    assert d.post(f"{API}/driver/online/", {"vehicle_id": car}).status_code == 204
    assert d.post(f"{API}/driver/location/", here).json() == {"online": True, "problem": ""}
    made = r.post(
        f"{API}/trips/", {"quote_id": make_quote(rider, tariff).pk, "pickup_label": "Ghat"}
    )
    assert made.status_code == 201
    trip = made.json()
    assert (trip["state"], trip["pin"], trip["driver"]) == ("SEARCHING", "", None)
    dispatch.round_of(trip["id"])
    offer = d.get(f"{API}/driver/offers/").json()[0]
    assert offer["seconds_left"] >= 18 and offer["fare"] == "55.00"
    assert rider.mobile not in json.dumps(offer) and rider.name not in json.dumps(offer)
    taken = d.post(f"{API}/driver/offers/{offer['id']}/accept/").json()
    assert (taken["state"], taken["rider"]["mobile"]) == ("ARRIVING", rider.mobile)
    assert "pin" not in taken
    seen = r.get(f"{API}/now/").json()["trip"]
    assert seen["driver"]["mobile"] == driver.account.mobile
    assert seen["driver"]["registration_no"] and seen["driver_at"]["eta_s"] == 0
    at = f"{API}/driver/trips/{trip['id']}"
    assert d.post(f"{at}/arrived/").json()["state"] == "ARRIVED"
    wrong = "0000" if seen["pin"] != "0000" else "1111"
    assert d.post(f"{at}/start/", {"pin": wrong}).json()["code"] == "RIDE_PIN_WRONG"
    assert Trip.objects.get(pk=trip["id"]).pin_tries == 1  # counted although refused
    assert d.post(f"{at}/start/", {"pin": seen["pin"]}).json()["state"] == "ON_TRIP"
    assert d.post(f"{API}/driver/offline/").json()["code"] == "RIDE_TRIP_OPEN"
    assert d.post(f"{at}/end/").json()["fare_final"] == "55.00"
    assert d.post(f"{at}/collected/").json()["state"] == "COMPLETED"
    for client, path in ((r, f"{API}/trips/"), (d, f"{API}/driver/trips/")):
        text = json.dumps(client.get(path).json())  # afterwards the numbers are gone on both sides
        assert trip["id"] in text
        assert rider.mobile not in text and driver.account.mobile not in text
    assert r.get(f"{API}/now/").json()["trip"] is None


def test_the_riders_number_can_be_kept_back(tariff, clerk, zone, setting):
    setting("RIDE_SHOW_RIDER_PHONE", "never")
    driver = make_ride_driver(clerk, zone)
    place(driver, *beside(20))
    trip = ask(tariff)
    dispatch.round_of(trip.pk)
    dispatch.accept(driver=driver, offer_id=trip.offers.get().pk)
    d = phone(driver.account)
    assert d.get(f"{API}/now/").json()["driving"]["rider"] == {"name": "Rider", "mobile": ""}


def test_nobody_reads_the_trips_of_others(tariff, clerk, zone):
    trip = ask(tariff)
    stranger, driver = phone(make_rider()), phone(make_ride_driver(clerk, zone).account)
    assert stranger.get(f"{API}/trips/{trip.pk}/").status_code == 404
    assert stranger.post(f"{API}/trips/{trip.pk}/cancel/").status_code == 404
    assert driver.get(f"{API}/driver/trips/{trip.pk}/").status_code == 404
    assert driver.post(f"{API}/driver/trips/{trip.pk}/end/").status_code == 404
    assert stranger.get(f"{API}/driver/offers/").json()["code"] == "RIDE_LICENCE_FIRST"
    assert APIClient().get(f"{API}/now/").status_code == 401
    last = trip.events.latest("id").pk
    assert stranger.get(f"{API}/now/?after={last - 1}").json()["events"] == []


def test_bookings_for_drivers(tariff, clerk, zone):
    driver, small = make_ride_driver(clerk, zone), make_ride_driver(clerk, zone, seats=2)
    rider = make_rider()
    when = timezone.now() + timedelta(hours=3)
    quote = make_quote(rider, tariff, when=when, prebook=True, party=3)
    quote.pickup_zone = zone
    quote.save()
    trip = trips.request_trip(account=rider, quote_id=quote.pk, pickup_label="Ghat")
    d, other = phone(driver.account), phone(small.account)
    assert other.get(f"{API}/driver/prebookings/").json()["results"] == []
    row = d.get(f"{API}/driver/prebookings/").json()["results"][0]
    assert (row["id"], row["mine"], row["zone_en"]) == (str(trip.pk), False, "Zone 1")
    mine = d.post(f"{API}/driver/prebookings/{trip.pk}/claim/").json()
    assert mine["rider"] == {"name": "", "mobile": ""}  # until it begins
    assert d.get(f"{API}/driver/prebookings/").json()["results"][0]["mine"] is True
    gone = d.post(f"{API}/driver/prebookings/{trip.pk}/release/", {"reason": "ill"})
    assert gone.status_code == 204


def test_a_trip_given_back_tells_the_driver_nothing_more(tariff, clerk, zone):
    driver = make_ride_driver(clerk, zone)
    place(driver, *beside(20))
    trip = ask(tariff)
    dispatch.round_of(trip.pk)
    dispatch.accept(driver=driver, offer_id=trip.offers.get().pk)
    d = phone(driver.account)
    answer = d.post(f"{API}/driver/trips/{trip.pk}/cancel/", {"reason": "flat tyre"})
    assert answer.status_code == 204
    assert d.get(f"{API}/driver/trips/{trip.pk}/").status_code == 404


def test_the_office_cancels_only_in_its_zones(tariff, staff, zone):
    trip = ask(tariff)
    Trip.objects.filter(pk=trip.pk).update(pickup_zone=zone)
    url = f"{API}/admin/trips/{trip.pk}/cancel/"
    assert staff("ride.view").post(url, {"reason": "x"}).status_code == 403
    office = staff("ride.monitor")
    assert office.post(url, {}).status_code == 422
    assert office.post(url, {"reason": "flood"}).status_code == 204
    assert office.post(url, {"reason": "flood"}).status_code == 409


def test_a_suspended_driver_or_an_ended_consent_goes_offline_at_once(
    clerk, zone, django_capture_on_commit_callbacks
):
    a, b = make_ride_driver(clerk, zone), make_ride_driver(clerk, zone)
    for driver in (a, b):
        place(driver, *beside(20))
    with django_capture_on_commit_callbacks(execute=True):
        onboarding.officer_decides(
            actor=clerk, driver_id=a.pk, action="suspend", reason="complaint"
        )
        onboarding.revoke_link(link=b.links.get(), actor=clerk, reason="owner asked")
    for driver in (a, b):
        assert live.duty(driver.pk) is None and live.spot(driver.pk) is None


# ------------------------------------------------------------------ the push
def test_a_push_only_wakes_an_app_without_a_socket(
    settings, tmp_path, tariff, monkeypatch, django_capture_on_commit_callbacks
):
    asked = []

    class Answer:
        status_code, ok = 200, True

        def raise_for_status(self):
            return None

        def json(self):
            return {"access_token": "t"}

    def post(url, **kw):
        asked.append((url, kw))
        return Answer()

    monkeypatch.setattr(push.requests, "post", post)
    monkeypatch.setattr(push.jwt, "encode", lambda *a, **k: "signed")
    rider = make_rider()
    RideDevice.objects.create(
        account=rider, device_id="d-1-aaaaa", platform="ANDROID", push_token="phone-token"
    )
    with django_capture_on_commit_callbacks(execute=True):
        ask(tariff, rider=rider)
    assert asked == []  # switched off
    file = tmp_path / "fcm.json"
    file.write_text(json.dumps({"client_email": "a@b.c", "private_key": "k", "project_id": "p"}))
    settings.FCM_ENABLED, settings.FCM_CREDENTIALS_FILE = True, str(file)
    push._account.cache_clear()
    with django_capture_on_commit_callbacks(execute=True):
        trips.rider_cancels(account=rider, trip_id=Trip.objects.get(rider=rider).pk)
    message = asked[-1][1]["json"]["message"]
    assert message["token"] == "phone-token" and message["data"]["kind"] == "trip.update"
    assert set(message["data"]) == {"kind", "trip_id", "state", "event_id"}  # nothing personal
    asked.clear()
    live.socket_seen(rider.pk)
    with django_capture_on_commit_callbacks(execute=True):
        ask(tariff, rider=rider)
    assert asked == []
    Answer.status_code, Answer.ok = 404, False
    push.deliver(str(rider.pk), "offer", {})
    assert not RideDevice.objects.get(account=rider).push_token  # the app was removed


# ------------------------------------------------------------------ the web socket
def test_a_quiet_socket_outlives_the_wait_for_a_message():
    """Found by ``make ride-load``: the client's read limit equalled the wait, and lines broke."""
    from channels_redis.core import RedisChannelLayer

    from config.settings import base

    config: Any = base.CHANNEL_LAYERS["default"]["CONFIG"]
    layer = RedisChannelLayer(**config)
    assert all(host["socket_timeout"] >= 2 * layer.brpop_timeout for host in layer.hosts)


def in_thread(do, *args, **kw):
    """Another connection than the socket's, as the API's own process would be."""

    def run():
        try:
            return do(*args, **kw)
        finally:
            connections.close_all()

    return sync_to_async(run, thread_sensitive=False)()


class Line(ApplicationCommunicator):
    """A telephone's side of the socket. (The one of Channels needs a second web server.)"""

    async def connect(self):
        await self.send_input({"type": "websocket.connect"})
        answer = await self.receive_output(timeout=5)
        return answer["type"] == "websocket.accept", answer.get("code")

    async def send_to(self, text_data):
        await self.send_input({"type": "websocket.receive", "text": text_data})

    async def send_json_to(self, data):
        await self.send_to(json.dumps(data))

    async def receive_json_from(self, timeout):
        message = await self.receive_output(timeout=timeout)
        assert message["type"] == "websocket.send", message
        return json.loads(message["text"])

    async def disconnect(self):
        await self.send_input({"type": "websocket.disconnect", "code": 1000})
        await self.wait(timeout=5)


def line(token=None, path="/ride/ws/"):
    headers = [(b"authorization", f"Bearer {token}".encode())] if token else []
    scope = {"type": "websocket", "path": path, "headers": headers, "query_string": b""}
    return Line(application, scope)


async def heard(socket, kind):
    """The next message of this kind."""
    for _ in range(10):
        message = await socket.receive_json_from(timeout=5)
        if message["type"] == kind:
            return message
    raise AssertionError(kind)


async def closed(socket):
    while True:
        message = await socket.receive_output(timeout=5)
        if message["type"] == "websocket.close":
            return message["code"]


@pytest.fixture
def _threads():
    yield
    # the consumer's threads keep a connection each; the test database is emptied after this
    pool = consumers._pool
    done = [pool.submit(connections.close_all) for _ in range(64)]
    for job in done:
        job.result()


socket_test = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.usefixtures("_threads"),
]


class TestSocket:
    pytestmark = socket_test

    def test_who_may_come_in(self, settings):
        import jwt

        rider = make_rider()
        good = token_of(rider)
        claims = jwt.decode(good, options={"verify_signature": False})
        other = jwt.encode(
            {**claims, "aud": "portal"}, settings.RIDE_JWT_SIGNING_KEY, algorithm="HS256"
        )

        async def play():
            for bad in (other, "nonsense"):
                socket = line(bad)
                await socket.connect()
                assert await closed(socket) == consumers.SIGN_IN
            socket = line()  # says something before saying who it is
            await socket.connect()
            await socket.send_json_to({"type": "resume", "after": 0})
            assert await closed(socket) == consumers.SIGN_IN
            socket = line()
            await socket.connect()
            await socket.send_json_to({"type": "auth", "token": good})
            state = await heard(socket, "state")
            assert (state["trip"], state["driving"], state["offer"]) == (None, None, None)
            await in_thread(tokens.revoke_account, rider)  # signed out everywhere, or blocked
            assert await closed(socket) == consumers.SIGN_IN
            socket = line(good, path="/other/")
            connected, code = await socket.connect()
            assert not connected and code == 4404

        asyncio.run(play())

    def test_an_offer_from_end_to_end(self, tariff, clerk, zone):
        rider, driver = make_rider(), make_ride_driver(clerk, zone)
        place(driver, *beside(20))
        ours, theirs = token_of(rider), token_of(driver.account)

        async def play():
            r, d = line(ours), line(theirs)
            for socket in (r, d):
                await socket.connect()
                await heard(socket, "state")
            trip = await in_thread(ask, tariff, rider=rider)
            assert (await heard(r, "trip.update"))["trip"]["state"] == "SEARCHING"
            await in_thread(dispatch.round_of, trip.pk)
            offer = (await heard(d, "offer"))["offer"]
            await d.send_json_to({"type": "offer.accept", "offer_id": offer["id"]})
            assert (await heard(d, "trip.update"))["role"] == "DRIVER"
            seen = await heard(r, "trip.update")
            assert (seen["role"], seen["trip"]["state"]) == ("RIDER", "ARRIVING")
            lng, lat = beside(60)
            await d.send_json_to({"type": "location", "lat": lat, "lng": lng, "accuracy": 5})
            moved = await heard(r, "driver.location")
            assert moved["trip_id"] == str(trip.pk) and moved["eta_s"] > 0
            await d.send_json_to({"type": "location", "lat": lat, "lng": lng, "accuracy": 500})
            assert (await heard(d, "error"))["code"] == "RIDE_LOCATION_ROUGH"
            await d.send_json_to({"type": "offer.accept", "offer_id": "x"})
            assert (await heard(d, "error"))["code"] == "BAD_MESSAGE"
            await d.send_to(text_data="[1]")
            assert (await heard(d, "error"))["code"] == "BAD_MESSAGE"
            # the rider's line breaks, the driver arrives, the rider comes back
            await r.disconnect()
            await d.send_json_to({"type": "location", "lat": lat, "lng": lng, "accuracy": 5})
            await in_thread(trips.arrived, driver=driver, trip_id=trip.pk)
            r = line(ours)
            await r.connect()
            assert (await heard(r, "state"))["trip"]["state"] == "ARRIVED"
            await r.send_json_to({"type": "resume", "after": seen["trip"]["event_id"]})
            missed = (await heard(r, "state"))["events"]
            assert [e["to_state"] for e in missed] == ["ARRIVED"]
            await r.disconnect()
            await d.disconnect()

        asyncio.run(play())
        assert TripOffer.objects.get().answer == "ACCEPTED"
        assert not live.connected(rider.pk)

    def test_the_other_drivers_hear_that_it_is_taken(self, tariff, clerk, zone):
        a, b = make_ride_driver(clerk, zone), make_ride_driver(clerk, zone)
        for n, driver in enumerate((a, b)):
            place(driver, *beside(20 + n))
        theirs = token_of(b.account)

        async def play():
            socket = line(theirs)
            await socket.connect()
            trip = await in_thread(ask, tariff)
            await in_thread(dispatch.round_of, trip.pk)
            offer = (await heard(socket, "offer"))["offer"]
            await in_thread(
                lambda: dispatch.accept(driver=a, offer_id=trip.offers.get(driver=a).pk)
            )
            assert (await heard(socket, "offer.taken"))["offer_id"] == offer["id"]
            await socket.send_json_to({"type": "offer.accept", "offer_id": offer["id"]})
            assert (await heard(socket, "error"))["code"] == "RIDE_OFFER_TAKEN"
            await socket.disconnect()

        asyncio.run(play())

    def test_a_line_that_talks_too_much_or_says_nothing_is_closed(self, monkeypatch):
        monkeypatch.setattr(consumers, "AUTH_S", 0.5)
        mine = token_of(make_rider())

        async def play():
            silent = line()
            await silent.connect()
            assert await closed(silent) == consumers.SIGN_IN
            loud = line(mine)
            await loud.connect()
            await heard(loud, "state")
            for _ in range(consumers.BURST + 5):
                await loud.send_json_to({"type": "pong"})
            assert await closed(loud) == consumers.TOO_MUCH

        asyncio.run(play())
