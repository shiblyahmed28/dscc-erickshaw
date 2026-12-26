"""RD1.3: the states, the search for a driver, bookings, pickup to payment, cancelling."""

import itertools
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
import time_machine
from django.contrib.auth import get_user_model
from django.db import connections, transaction
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.ride import accounts, dispatch, live, positions, tasks, trips
from apps.ride.enums import TripState
from apps.ride.models import Quote
from apps.ride.transitions import NEXT, allowed, move
from apps.ride.trip_models import BUSY, Trip, TripOffer, TripPoint

from .conftest import SADARGHAT, UTTARA
from .trip_helpers import ask, beside, make_quote, make_ride_driver, make_rider, place

pytestmark = pytest.mark.django_db
S = TripState


@pytest.fixture(autouse=True)
def _world(ride_on, area, setting, monkeypatch):
    setting("RIDE_BLOCK_IF_FITNESS_EXPIRED", False)
    # the tests turn the rounds themselves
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


@pytest.fixture
def new_driver(clerk, zone):
    def make(away=None, **kw):
        driver = make_ride_driver(clerk, zone, **kw)
        if away is not None:
            place(driver, *beside(away))
        return driver

    return make


def refused(code, do, *args, **kw):
    with pytest.raises(BusinessRuleError) as caught:
        do(*args, **kw)
    assert caught.value.code == code


def asked(trip):
    """The drivers with an open offer, nearest first."""
    return [o.driver_id for o in trip.offers.filter(answer="OPEN").order_by("away_m")]


def offer_to(trip, driver):
    return trip.offers.get(driver=driver)


def picked(trip, driver):
    """The trip after this driver took it."""
    dispatch.round_of(trip.pk)
    return dispatch.accept(driver=driver, offer_id=offer_to(trip, driver).pk)


def to_arrived(tariff, driver, **kw):
    trip = ask(tariff, **kw)
    picked(trip, driver)
    return trips.arrived(driver=driver, trip_id=trip.pk)


# ------------------------------------------------------------------ the states
FLOW = {
    S.SCHEDULED: {S.SEARCHING, S.ACCEPTED, S.NO_DRIVER, S.CANCELLED_RIDER, S.CANCELLED_DSCC},
    S.REQUESTED: {S.SEARCHING, S.CANCELLED_RIDER, S.CANCELLED_DSCC},
    S.SEARCHING: {S.ACCEPTED, S.NO_DRIVER, S.CANCELLED_RIDER, S.CANCELLED_DSCC},
    S.ACCEPTED: {S.ARRIVING, S.SEARCHING, S.CANCELLED_RIDER, S.CANCELLED_DRIVER, S.CANCELLED_DSCC},
    S.ARRIVING: {S.ARRIVED, S.SEARCHING, S.CANCELLED_RIDER, S.CANCELLED_DRIVER, S.CANCELLED_DSCC},
    S.ARRIVED: {S.ON_TRIP, S.CANCELLED_RIDER, S.CANCELLED_DRIVER, S.CANCELLED_DSCC},
    S.ON_TRIP: {S.COMPLETED, S.CANCELLED_DSCC},
}


@pytest.mark.parametrize(("before", "after"), itertools.product(S, S))
def test_every_pair_of_states(before, after):
    assert allowed(before, after) is (after in FLOW.get(before, set()))
    assert set(NEXT) == set(S)


def test_a_move_that_is_not_allowed_changes_nothing(tariff):
    trip = ask(tariff)
    with transaction.atomic():
        refused("RIDE_TRIP_STATE", move, trip, S.COMPLETED, by="SYSTEM")
    trip.refresh_from_db()
    assert trip.state == S.SEARCHING
    assert [e.to_state for e in trip.events.all()] == ["REQUESTED", "SEARCHING"]


# ------------------------------------------------------------------ asking
def test_one_trip_at_a_time_and_only_from_an_own_valid_quote(tariff):
    rider = make_rider()
    quote = make_quote(rider, tariff)
    refused("RIDE_QUOTE_UNKNOWN", trips.request_trip, account=make_rider(), quote_id=quote.pk)
    trip = trips.request_trip(account=rider, quote_id=quote.pk)
    assert trips.request_trip(account=rider, quote_id=quote.pk) == trip  # the same tap twice
    refused("RIDE_RIDER_BUSY", ask, tariff, rider=rider)
    old = make_quote(make_rider(), tariff)
    Quote.objects.filter(pk=old.pk).update(expires_at=timezone.now())
    from apps.ride.models import RideAccount

    owner = RideAccount.objects.get(pk=old.created_for)
    refused("RIDE_QUOTE_OVER", trips.request_trip, account=owner, quote_id=old.pk)


# ------------------------------------------------------------------ the search
def test_the_nearest_are_asked_first_then_the_next_farther_out(tariff, new_driver, setting):
    setting("RIDE_OFFER_DRIVERS", 2)
    far, c, a, b = (new_driver(m) for m in (2500, 600, 100, 300))
    new_driver(3500)  # beyond the largest radius
    trip = ask(tariff)
    assert dispatch.round_of(trip.pk) == "offered"
    assert asked(trip) == [a.pk, b.pk]
    assert dispatch.round_of(trip.pk) == "waiting"  # a second round at once is harmless
    for driver in (a, b):
        dispatch.decline(driver=driver, offer_id=offer_to(trip, driver).pk)
    dispatch.round_of(trip.pk)
    assert asked(trip) == [c.pk, far.pk]  # wider, and nobody twice


def test_who_is_not_asked(tariff, new_driver, zone, clerk, monkeypatch):
    small = new_driver(50, seats=2)
    suspended = new_driver(60)
    type(suspended).objects.filter(pk=suspended.pk).update(status="SUSPENDED")
    busy = new_driver(70)
    picked(ask(tariff), busy)
    TripOffer.objects.filter(answer="OPEN").update(answer="DECLINED")
    old = new_driver()
    with time_machine.travel(timezone.now() - timedelta(seconds=40), tick=False):
        place(old, *beside(80))
    offline = new_driver(90)
    live.end_duty(offline.pk)
    myself = new_driver(95)
    ready = new_driver(500)
    trip = ask(tariff, party=3, rider=myself.account)
    dispatch.round_of(trip.pk)
    assert asked(trip) == [ready.pk], (small.pk, suspended.pk, busy.pk, old.pk)


def test_a_driver_is_asked_one_question_at_a_time(tariff, new_driver):
    driver = new_driver(100)
    first, second = ask(tariff), ask(tariff)
    dispatch.round_of(first.pk)
    assert dispatch.round_of(second.pk) == "nobody"
    dispatch.decline(driver=driver, offer_id=offer_to(first, driver).pk)
    assert dispatch.round_of(second.pk) == "offered"


def test_an_offer_and_a_search_end_with_their_time(tariff, new_driver):
    driver = new_driver(100)
    trip = ask(tariff)
    dispatch.round_of(trip.pk)
    offer = offer_to(trip, driver)
    with time_machine.travel(timezone.now() + timedelta(seconds=25)):
        refused("RIDE_OFFER_OVER", dispatch.accept, driver=driver, offer_id=offer.pk)
        assert dispatch.round_of(trip.pk) == "nobody"
    assert offer_to(trip, driver).answer == "EXPIRED"
    with time_machine.travel(timezone.now() + timedelta(seconds=125)):
        assert dispatch.round_of(trip.pk) == "no_driver"
    trip.refresh_from_db()
    assert trip.state == S.NO_DRIVER
    ask(tariff, rider=trip.rider)  # "try again"


def test_the_first_accept_wins_and_the_others_are_told(tariff, new_driver):
    a, b = new_driver(100), new_driver(200)
    trip = ask(tariff)
    dispatch.round_of(trip.pk)
    theirs = offer_to(trip, b).pk
    done = dispatch.accept(driver=a, offer_id=offer_to(trip, a).pk)
    assert (done.state, done.driver_id, done.vehicle_id) == (S.ARRIVING, a.pk, a.car.pk)
    refused("RIDE_OFFER_TAKEN", dispatch.accept, driver=b, offer_id=theirs)
    assert dispatch.accept(driver=a, offer_id=offer_to(trip, a).pk) == done  # a retry
    refused("RIDE_OFFER_GONE", dispatch.accept, driver=b, offer_id=offer_to(trip, a).pk)


@pytest.mark.django_db(transaction=True)
def test_two_drivers_accept_at_the_same_moment(tariff, new_driver, setting):
    setting("RIDE_OFFER_DRIVERS", 4)
    drivers = [new_driver(100 + 10 * n) for n in range(4)]
    trip = ask(tariff)
    dispatch.round_of(trip.pk)
    gate = threading.Barrier(4)

    def take(driver):
        try:
            offer = offer_to(trip, driver).pk
            gate.wait()
            dispatch.accept(driver=driver, offer_id=offer)
            return "OK"
        except BusinessRuleError as exc:
            return exc.code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = sorted(pool.map(take, drivers))
    assert results == ["OK"] + ["RIDE_OFFER_TAKEN"] * 3
    trip.refresh_from_db()
    assert trip.offers.get(answer="ACCEPTED").driver_id == trip.driver_id
    assert trip.events.filter(to_state="ACCEPTED").count() == 1


@pytest.mark.django_db(transaction=True)
def test_one_driver_cannot_take_two_trips_at_the_same_moment(tariff, new_driver):
    driver = new_driver(100)
    trips_ = [ask(tariff), ask(tariff)]
    now = timezone.now()
    offers = [
        TripOffer.objects.create(
            trip=t, driver=driver, vehicle=driver.car, away_m=1, answer="DECLINED",
            expires_at=now + timedelta(minutes=1),
        ).pk
        for t in trips_
    ]  # fmt: skip
    # both open cannot be stored; the second becomes open the moment before the taps
    TripOffer.objects.filter(pk=offers[0]).update(answer="OPEN")
    dispatch.accept(driver=driver, offer_id=offers[0])
    TripOffer.objects.filter(pk=offers[1]).update(answer="OPEN")
    refused("RIDE_DRIVER_NOT_READY", dispatch.accept, driver=driver, offer_id=offers[1])
    assert Trip.objects.filter(driver=driver, state__in=BUSY).count() == 1


def test_the_sweep_picks_up_a_lost_search_and_leaves_a_live_one(tariff, new_driver):
    driver = new_driver(100)
    trip = ask(tariff)
    assert tasks.sweep_searches() == 0  # its own task will come
    with time_machine.travel(timezone.now() + timedelta(seconds=15)):
        assert tasks.sweep_searches() == 1
        assert asked(trip) == [driver.pk]  # the lost round was made up for
        assert tasks.sweep_searches() == 0  # an open offer is being answered


# ------------------------------------------------------------------ positions
def test_going_online_checks_again_and_positions_are_believed_or_not(new_driver):
    driver = new_driver()
    car = driver.car.pk

    def at(lng, lat, accuracy=10):
        return positions.report(driver_id=driver.pk, lng=lng, lat=lat, accuracy=accuracy)

    assert at(*SADARGHAT).online is False
    positions.go_online(driver=driver, vehicle_id=car)
    assert at(*SADARGHAT) == positions.Answer(True)
    assert at(*SADARGHAT, accuracy=150).problem == "RIDE_LOCATION_ROUGH"
    assert at(*beside(900)).problem == "RIDE_LOCATION_JUMP"
    assert live.spot(driver.pk).lat == pytest.approx(SADARGHAT[1])  # not moved
    with time_machine.travel(timezone.now() + timedelta(seconds=61)):
        assert at(*beside(900)) == positions.Answer(True)  # 53 km/h
    positions.go_offline(driver=driver)
    assert live.spot(driver.pk) is None and at(*SADARGHAT).online is False
    positions.go_online(driver=driver, vehicle_id=car)
    assert at(*UTTARA).problem == "RIDE_LOCATION_OUTSIDE"
    type(driver).objects.filter(pk=driver.pk).update(status="SUSPENDED")
    refused("RIDE_DRIVER_SUSPENDED", positions.go_online, driver=driver, vehicle_id=car)


def test_the_route_is_kept_on_the_trip_only_and_goes_after_its_days(
    tariff, new_driver, setting, django_capture_on_commit_callbacks
):
    driver = new_driver(20)
    trip = ask(tariff)
    with django_capture_on_commit_callbacks(execute=True):
        picked(trip, driver)
    positions.report(driver_id=driver.pk, lng=SADARGHAT[0], lat=SADARGHAT[1], accuracy=5)
    assert not TripPoint.objects.exists()
    with django_capture_on_commit_callbacks(execute=True):
        trips.arrived(driver=driver, trip_id=trip.pk)
        trip.refresh_from_db()
        trips.start(driver=driver, trip_id=trip.pk, pin=trips.pin_of(trip))
    for _ in range(3):  # one crumb in ten seconds
        positions.report(driver_id=driver.pk, lng=SADARGHAT[0], lat=SADARGHAT[1], accuracy=5)
    assert TripPoint.objects.filter(trip=trip).count() == 1
    setting("RIDE_ROUTE_RETENTION_DAYS", 30)
    later = timezone.now() + timedelta(days=31)
    unused = make_quote(make_rider(), tariff)
    assert tasks.purge_routes(timezone.now() + timedelta(days=29))["points"] == 0
    assert not Quote.objects.filter(pk=unused.pk).exists()
    assert tasks.purge_routes(later) == {"points": 1, "quotes": 0}
    assert Trip.objects.filter(pk=trip.pk).exists()


# ------------------------------------------------------------------ pickup to payment
def test_a_whole_trip(tariff, new_driver):
    driver = new_driver(1000)
    trip = ask(tariff)
    picked(trip, driver)
    refused("RIDE_NOT_AT_PICKUP", trips.arrived, driver=driver, trip_id=trip.pk)
    place(driver, *beside(140))
    trips.arrived(driver=driver, trip_id=trip.pk)
    trip.refresh_from_db()
    pin = trips.pin_of(trip)
    assert len(pin) == 4 and pin not in (trip.pin_hash, trip.pin_sealed)
    with time_machine.travel(timezone.now() + timedelta(minutes=8, seconds=30)):
        trips.start(driver=driver, trip_id=trip.pk, pin=pin)
        refused("RIDE_TRIP_STATE", trips.collected, driver=driver, trip_id=trip.pk)
        ended = trips.end(driver=driver, trip_id=trip.pk)
        # 55 and three minutes beyond the five free ones at 2 taka: 61, rounded up to 65
        assert (ended.state, ended.fare_waiting, ended.fare_final) == (
            S.ON_TRIP,
            Decimal("6.00"),
            Decimal("65.00"),
        )
        done = trips.collected(driver=driver, trip_id=trip.pk)
        assert trips.collected(driver=driver, trip_id=trip.pk) == done
    assert done.state == S.COMPLETED and trips.pin_of(done) == ""
    assert [e.to_state for e in done.events.all()] == [
        "REQUESTED", "SEARCHING", "ACCEPTED", "ARRIVING", "ARRIVED", "ON_TRIP", "COMPLETED",
    ]  # fmt: skip
    picked(ask(tariff), driver)  # free for the next one


def test_the_pin(tariff, new_driver, setting):
    driver = new_driver(20)
    trip = to_arrived(tariff, driver)
    right = trips.pin_of(trip)
    wrong = "0000" if right != "0000" else "1111"
    for _ in range(trips.PIN_TRIES):
        refused("RIDE_PIN_WRONG", trips.start, driver=driver, trip_id=trip.pk, pin=wrong)
    refused("RIDE_PIN_LOCKED", trips.start, driver=driver, trip_id=trip.pk, pin=right)
    setting("RIDE_START_PIN", False)
    assert trips.start(driver=driver, trip_id=trip.pk).state == S.ON_TRIP


def test_nobody_touches_a_trip_of_others(tariff, new_driver):
    driver, other = new_driver(20), new_driver(3500)
    trip = to_arrived(tariff, driver)
    for do in (trips.arrived, trips.start, trips.end, trips.collected):
        refused("RIDE_TRIP_UNKNOWN", do, driver=other, trip_id=trip.pk)
    refused("RIDE_TRIP_UNKNOWN", trips.rider_cancels, account=make_rider(), trip_id=trip.pk)


# ------------------------------------------------------------------ cancelling
@pytest.mark.parametrize(
    ("minutes", "fee"), [(1, "0.00"), (4, "0.00"), (6, "20.00")], ids=["free", "waits", "late"]
)
def test_the_riders_cancellation_fee(tariff, new_driver, minutes, fee):
    trip = to_arrived(tariff, new_driver(20))
    with time_machine.travel(timezone.now() + timedelta(minutes=minutes)):
        gone = trips.rider_cancels(account=trip.rider, trip_id=trip.pk)
    assert (gone.state, gone.cancel_fee) == (S.CANCELLED_RIDER, Decimal(fee))
    assert trips.owed(trip.rider) == Decimal(fee)
    ask(tariff, rider=trip.rider)  # never in the way of the next hire


def test_a_driver_who_gives_up_at_once_sends_the_trip_back(tariff, new_driver):
    a, b = new_driver(20), new_driver(2000)
    trip = ask(tariff)
    picked(trip, a)
    refused("REASON_REQUIRED", trips.driver_cancels, driver=a, trip_id=trip.pk, reason="")
    back = trips.driver_cancels(driver=a, trip_id=trip.pk, reason="flat tyre")
    assert (back.state, back.driver_id, back.vehicle_id) == (S.SEARCHING, None, None)
    dispatch.round_of(trip.pk)
    assert asked(trip) == [b.pk]  # not the same driver again


def test_a_driver_who_gives_up_later_ends_the_trip(tariff, new_driver):
    driver = new_driver(20)
    trip = ask(tariff)
    picked(trip, driver)
    with time_machine.travel(timezone.now() + timedelta(seconds=61)):
        gone = trips.driver_cancels(driver=driver, trip_id=trip.pk, reason="flat tyre")
    assert (gone.state, gone.cancel_reason) == (S.CANCELLED_DRIVER, "flat tyre")


def test_the_office_cancels_with_a_reason_and_open_offers_close(tariff, new_driver, staff):
    from apps.core.models import AuditLog

    new_driver(20)
    trip = ask(tariff)
    dispatch.round_of(trip.pk)
    officer = staff("ride.monitor").user
    refused("REASON_REQUIRED", trips.office_cancels, actor=officer, trip_id=trip.pk, reason=" ")
    gone = trips.office_cancels(actor=officer, trip_id=trip.pk, reason="flood")
    assert gone.state == S.CANCELLED_DSCC and asked(trip) == []
    assert AuditLog.objects.get(entity="ride.trip").after["reason"] == "flood"


# ------------------------------------------------------------------ bookings
def book(tariff, minutes, **kw):
    when = timezone.now() + timedelta(minutes=minutes)
    return ask(tariff, when=when, prebook=True, **kw)


def test_a_booking_does_not_keep_the_rider_from_a_ride_now(tariff):
    rider = make_rider()
    book(tariff, 600, rider=rider)
    ask(tariff, rider=rider)


def test_drivers_take_bookings_an_hour_apart(tariff, new_driver, setting):
    driver, other = new_driver(), new_driver()
    first, near, later = book(tariff, 120), book(tariff, 170), book(tariff, 185)
    trips.claim(driver=driver, trip_id=first.pk)
    refused("RIDE_CLAIM_OVERLAP", trips.claim, driver=driver, trip_id=near.pk)
    trips.claim(driver=driver, trip_id=later.pk)
    refused("RIDE_OFFER_TAKEN", trips.claim, driver=other, trip_id=first.pk)
    refused("RIDE_DRIVER_NOT_READY", trips.claim, driver=other,
            trip_id=book(tariff, 400, party=6).pk)  # fmt: skip
    setting("RIDE_PREBOOK_DRIVER_CLAIM", False)
    refused("RIDE_CLAIM_OFF", trips.claim, driver=other, trip_id=near.pk)


def test_a_booking_goes_to_its_driver_or_to_a_search_at_its_time(tariff, new_driver):
    driver = new_driver()
    taken, free = book(tariff, 60), book(tariff, 61)
    trips.claim(driver=driver, trip_id=taken.pk)
    assert tasks.dispatch_bookings() == 0
    with time_machine.travel(timezone.now() + timedelta(minutes=46)):
        assert tasks.dispatch_bookings() == 2
    taken.refresh_from_db()
    free.refresh_from_db()
    assert (taken.state, taken.driver_id) == (S.ACCEPTED, driver.pk)
    assert free.state == S.SEARCHING
    assert trips.coming(driver=driver, trip_id=taken.pk).state == S.ARRIVING


def test_a_claim_of_a_driver_who_may_no_longer_drive_becomes_a_search(tariff, new_driver):
    driver = new_driver()
    trip = book(tariff, 60)
    trips.claim(driver=driver, trip_id=trip.pk)
    type(driver).objects.filter(pk=driver.pk).update(status="SUSPENDED")
    with time_machine.travel(timezone.now() + timedelta(minutes=46)):
        assert trips.dispatch_booking(trip.pk) == "searching"
    trip.refresh_from_db()
    assert (trip.state, trip.driver_id) == (S.SEARCHING, None)


def test_a_booking_waits_for_a_rider_who_is_still_on_a_trip(tariff):
    rider = make_rider()
    trip = book(tariff, 40, rider=rider)
    ask(tariff, rider=rider)
    with time_machine.travel(timezone.now() + timedelta(minutes=30)):
        assert trips.dispatch_booking(trip.pk) == "rider_busy"
    with time_machine.travel(timezone.now() + timedelta(minutes=71)):
        trips.dispatch_booking(trip.pk)
    trip.refresh_from_db()
    assert trip.state == S.NO_DRIVER


@pytest.mark.parametrize(("minutes", "action"), [(50, "late_drop"), (90, "claim_given_back")])
def test_giving_a_booking_back(tariff, new_driver, minutes, action):
    from apps.core.models import AuditLog

    driver = new_driver()
    trip = book(tariff, minutes)
    trips.claim(driver=driver, trip_id=trip.pk)
    assert trips.unclaim(driver=driver, trip_id=trip.pk, reason="ill").driver_id is None
    assert AuditLog.objects.filter(entity="ride.driver").latest("at").after["action"] == action


def test_the_reminder_goes_once(tariff, monkeypatch, django_capture_on_commit_callbacks):
    from apps.notify import sms

    sent = []
    monkeypatch.setattr(sms, "queue", lambda **kw: sent.append(kw))
    trip = book(tariff, 120)
    assert tasks.remind_riders() == 0
    with (
        time_machine.travel(timezone.now() + timedelta(minutes=65)),
        django_capture_on_commit_callbacks(execute=True),
    ):
        assert tasks.remind_riders() == 1
        assert tasks.remind_riders() == 0
    assert [t["to_number"] for t in sent] == [trip.rider.mobile]


# ------------------------------------------------------------------ leaving
def test_an_account_goes_only_with_nothing_under_way(tariff, new_driver):
    driver = new_driver(20)
    trip = ask(tariff)
    picked(trip, driver)
    for account in (trip.rider, driver.account):
        refused("RIDE_TRIP_OPEN", accounts.delete_account, account=account)
    trips.rider_cancels(account=trip.rider, trip_id=trip.pk)
    booked = book(tariff, 300, rider=trip.rider)
    trips.claim(driver=driver, trip_id=booked.pk)
    loose = make_quote(trip.rider, tariff)
    accounts.delete_account(account=driver.account)
    booked.refresh_from_db()
    assert booked.driver_id is None
    accounts.delete_account(account=trip.rider)
    booked.refresh_from_db()
    assert booked.state == S.CANCELLED_RIDER
    assert not Quote.objects.filter(pk=loose.pk).exists()
