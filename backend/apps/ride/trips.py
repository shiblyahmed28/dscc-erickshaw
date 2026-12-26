"""What riders, drivers and officers do with a trip (spec §5.3 to §5.5)."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.contrib.gis.geos import Point
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, city, pii, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError

from . import accounts, dispatch, fares, live, push, routing, selectors, signals_out
from .account_models import RideAccount, RideDriver
from .enums import TripBy
from .enums import TripState as S
from .models import Quote
from .transitions import begin, move
from .trip_models import BUSY, Trip

ARRIVED_M = 150
PIN_TRIES = 5
BACK_TO_SEARCH_S = 60  # a driver who gives up this early costs the rider nothing
LATE_DROP = timedelta(minutes=60)
CLAIM_GAP = timedelta(minutes=60)
TOO_LATE = timedelta(minutes=30)


def _value(key: str) -> Any:
    return settings_store.get_value(key)


def _lock(pk: Any, **mine: Any) -> Trip:
    """The trip, locked, when it belongs to this person. Else it does not exist (hard rule 19)."""
    trip = Trip.objects.select_for_update().filter(pk=pk, **mine).first()
    if trip is None:
        raise BusinessRuleError.from_code("RIDE_TRIP_UNKNOWN", status=404)
    return trip


# ---------------------------------------------------------------- the rider asks
@transaction.atomic
def request_trip(
    *, account: RideAccount, quote_id: Any, pickup_label: str = "", drop_label: str = ""
) -> Trip:
    selectors.need_ride_on()
    account = accounts.lock_active(account)
    quote = (
        Quote.objects.select_for_update(of=("self",))
        .filter(pk=quote_id, created_for=account.pk)
        .first()
    )
    if quote is None:
        raise BusinessRuleError.from_code("RIDE_QUOTE_UNKNOWN", status=404)
    known = Trip.objects.filter(quote=quote).first()
    if known is not None:
        return known  # the same tap twice
    if not quote.is_valid:
        raise BusinessRuleError.from_code("RIDE_QUOTE_OVER")
    pin = f"{secrets.randbelow(10_000):04d}"
    trip = Trip(
        rider=account, quote=quote, party_size=quote.party_size, pickup=quote.pickup,
        drop=quote.drop, pickup_zone=quote.pickup_zone, pickup_label=pickup_label[:200],
        drop_label=drop_label[:200], fare_quoted=quote.fare,
        scheduled_for=quote.pickup_at if quote.prebook else None,
    )  # fmt: skip
    trip.pin_hash, trip.pin_sealed = _pin_hash(trip, pin), pii.seal(pii.encrypt(pin))
    try:
        with transaction.atomic():
            begin(trip, S.SCHEDULED if quote.prebook else S.REQUESTED)
    except IntegrityError:
        raise ConflictError.from_code("RIDE_RIDER_BUSY") from None
    if not quote.prebook:
        dispatch.start_search(trip)
    signals_out.trip_changed(trip)
    return trip


def _pin_hash(trip: Trip, pin: str) -> str:
    key = settings.PII_HASH_PEPPER.encode()
    return hmac.new(key, f"ride-pin:{trip.pk}:{pin}".encode(), hashlib.sha256).hexdigest()


def pin_of(trip: Trip) -> str:
    """The PIN for the rider's own screen, until the ride begins."""
    return pii.unseal(trip.pin_sealed) if trip.pin_sealed else ""


# ---------------------------------------------------------------- pre-booking
def claims_on() -> bool:
    return bool(_value("RIDE_PREBOOK_DRIVER_CLAIM"))


@transaction.atomic
def claim(*, driver: RideDriver, trip_id: Any) -> Trip:
    """A driver takes a booking beforehand. Never two within an hour of each other."""
    if not claims_on():
        raise BusinessRuleError.from_code("RIDE_CLAIM_OFF")
    trip = _lock(trip_id, state=S.SCHEDULED)
    RideDriver.objects.select_for_update().get(pk=driver.pk)
    if trip.driver_id == driver.pk:
        return trip
    if trip.driver_id is not None:
        raise ConflictError.from_code("RIDE_OFFER_TAKEN")
    if trip.rider_id == driver.account_id:  # nobody hires themselves
        raise BusinessRuleError.from_code("RIDE_DRIVER_NOT_READY")
    link = next(
        (link for link in _links(driver) if link.vehicle.passenger_capacity >= trip.party_size),
        None,
    )
    if link is None:
        raise BusinessRuleError.from_code("RIDE_DRIVER_NOT_READY")
    when = _when(trip)
    if Trip.objects.filter(
        driver=driver, state=S.SCHEDULED,
        scheduled_for__gt=when - CLAIM_GAP, scheduled_for__lt=when + CLAIM_GAP,
    ).exists():  # fmt: skip
        raise ConflictError.from_code("RIDE_CLAIM_OVERLAP")
    trip.driver, trip.vehicle, trip.claimed_at = driver, link.vehicle, timezone.now()
    trip.save(update_fields=["driver", "vehicle", "claimed_at", "updated_at"])
    signals_out.trip_changed(trip)
    return trip


def _links(driver: RideDriver) -> list[Any]:
    from . import onboarding

    return [k for k in onboarding.open_links(driver) if not onboarding.problems(driver, k)]


def _when(trip: Trip) -> datetime:
    if trip.scheduled_for is None:
        raise ConflictError.from_code("RIDE_TRIP_STATE")
    return trip.scheduled_for


@transaction.atomic
def unclaim(*, driver: RideDriver, trip_id: Any, reason: str) -> Trip:
    """Giving a booking back. Within the last hour it is written down for the report."""
    trip = _lock(trip_id, state=S.SCHEDULED, driver=driver)
    late = _when(trip) - timezone.now() < LATE_DROP
    trip.driver = trip.vehicle = trip.claimed_at = None
    trip.save(update_fields=["driver", "vehicle", "claimed_at", "updated_at"])
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="ride.driver",
        entity_id=driver.pk,
        after={"action": "late_drop" if late else "claim_given_back", "trip": str(trip.pk),
               "reason": reason[:300]},
    )  # fmt: skip
    signals_out.trip_changed(trip)
    return trip


@transaction.atomic
def dispatch_booking(trip_id: Any) -> str:
    """At the pickup time less RIDE_PREBOOK_DISPATCH_MIN: the driver who took it gets it, if they
    may still drive; else a normal search."""
    trip = Trip.objects.select_for_update().filter(pk=trip_id, state=S.SCHEDULED).first()
    if trip is None:
        return "over"
    ahead = timedelta(minutes=int(_value("RIDE_PREBOOK_DISPATCH_MIN")))
    now = timezone.now()
    if _when(trip) - ahead > now:
        return "early"
    if (
        trip.driver_id is not None
        and trip.vehicle_id is not None
        and dispatch.ready_link(trip.driver_id, trip.vehicle_id) is not None
        and not dispatch.vehicle_busy(trip.vehicle_id)
    ):
        try:
            with transaction.atomic():
                move(trip, S.ACCEPTED, by=TripBy.SYSTEM, accepted_at=timezone.now())
            signals_out.trip_changed(trip)
            return "claimed"
        except IntegrityError:  # the driver is still on another trip
            trip.refresh_from_db()
    try:
        with transaction.atomic():
            dispatch.start_search(trip)
    except IntegrityError:  # the rider is on another trip: ask again at the next minute
        trip.refresh_from_db()
        if now < _when(trip) + TOO_LATE:
            return "rider_busy"
        move(trip, S.NO_DRIVER, by=TripBy.SYSTEM, note="the rider was on another trip")
    signals_out.trip_changed(trip)
    return "searching"


@transaction.atomic
def remind(trip_id: Any) -> bool:
    """One reminder an hour before: a push, and a text message where push is off (spec §7.2)."""
    trip = (
        Trip.objects.select_for_update(of=("self",))
        .select_related("rider")
        .filter(pk=trip_id, state=S.SCHEDULED, reminded_at__isnull=True)
        .first()
    )
    if trip is None:
        return False
    trip.reminded_at = timezone.now()
    trip.save(update_fields=["reminded_at", "updated_at"])
    signals_out.reminder(trip)
    if not push.enabled():
        at = timezone.localtime(_when(trip)).strftime("%H:%M")
        name = f"{city.get_city().short_en} Ride"
        accounts.text_to(
            trip.rider.mobile, f"{name}: your e-rickshaw is booked for {at} today.", "RIDE_TRIP"
        )
    return True


# ---------------------------------------------------------------- pickup, start, end
@transaction.atomic
def coming(*, driver: RideDriver, trip_id: Any) -> Trip:
    """The driver of a booking sets out."""
    trip = _lock(trip_id, driver=driver)
    move(trip, S.ARRIVING, by=TripBy.DRIVER, at=_here(driver))
    signals_out.trip_changed(trip)
    return trip


def _here(driver: RideDriver) -> Point | None:
    spot = live.spot(driver.pk)
    return Point(spot.lng, spot.lat, srid=4326) if spot is not None else None


@transaction.atomic
def arrived(*, driver: RideDriver, trip_id: Any) -> Trip:
    trip = _lock(trip_id, driver=driver)
    here = _here(driver)
    if here is None:
        raise BusinessRuleError.from_code("RIDE_LOCATION_NEEDED")
    if routing.straight_line_m((here.x, here.y), (trip.pickup.x, trip.pickup.y)) > ARRIVED_M:
        raise BusinessRuleError.from_code("RIDE_NOT_AT_PICKUP", metres=ARRIVED_M)
    move(trip, S.ARRIVED, by=TripBy.DRIVER, at=here, arrived_at=timezone.now())
    signals_out.trip_changed(trip)
    return trip


def start(*, driver: RideDriver, trip_id: Any, pin: str = "") -> Trip:
    """The rider is in. A wrong PIN is counted although the call is refused."""
    with transaction.atomic():
        trip = _lock(trip_id, driver=driver)
        if trip.state != S.ARRIVED:
            raise ConflictError.from_code("RIDE_TRIP_STATE")
        right = True
        if _value("RIDE_START_PIN"):
            if trip.pin_tries >= PIN_TRIES:
                raise BusinessRuleError.from_code("RIDE_PIN_LOCKED")
            right = hmac.compare_digest(trip.pin_hash, _pin_hash(trip, pin))
        if right:
            now = timezone.now()
            move(trip, S.ON_TRIP, by=TripBy.DRIVER, at=_here(driver), started_at=now,
                 fare_waiting=waiting_fee(trip, now), pin_sealed="")  # fmt: skip
            signals_out.trip_changed(trip)
            return trip
        trip.pin_tries += 1
        trip.save(update_fields=["pin_tries", "updated_at"])
    raise BusinessRuleError.from_code("RIDE_PIN_WRONG", left=PIN_TRIES - trip.pin_tries)


def waiting_fee(trip: Trip, until: datetime) -> Decimal:
    """Whole minutes after the free ones, at the price of the quote's tariff."""
    if trip.arrived_at is None:
        return Decimal("0.00")
    tariff = trip.quote.tariff
    waited = int((until - trip.arrived_at).total_seconds() // 60)
    return max(0, waited - tariff.free_wait_min) * tariff.per_wait_min


@transaction.atomic
def end(*, driver: RideDriver, trip_id: Any) -> Trip:
    """The ride is over: the fare is settled and shown. The trip ends with the money."""
    trip = _lock(trip_id, driver=driver)
    if trip.state != S.ON_TRIP:
        raise ConflictError.from_code("RIDE_TRIP_STATE")
    if trip.ended_at is None:
        total = trip.fare_quoted + trip.fare_waiting
        trip.ended_at = timezone.now()
        trip.fare_final = fares.round_up(total, trip.quote.tariff.rounding)
        trip.save(update_fields=["ended_at", "fare_final", "updated_at"])
        signals_out.trip_changed(trip)
    return trip


@transaction.atomic
def collected(*, driver: RideDriver, trip_id: Any) -> Trip:
    trip = _lock(trip_id, driver=driver)
    if trip.state == S.COMPLETED:
        return trip
    if trip.ended_at is None:
        raise ConflictError.from_code("RIDE_TRIP_STATE")
    move(trip, S.COMPLETED, by=TripBy.DRIVER, at=_here(driver), collected_at=timezone.now())
    signals_out.trip_changed(trip)
    return trip


# ---------------------------------------------------------------- cancelling (spec §5.5)
@transaction.atomic
def rider_cancels(*, account: RideAccount, trip_id: Any, reason: str = "") -> Trip:
    trip = _lock(trip_id, rider=account)
    fee = Decimal("0.00")
    if trip.state == S.ARRIVED and trip.arrived_at is not None and trip.accepted_at is not None:
        now, tariff = timezone.now(), trip.quote.tariff
        free = timedelta(seconds=int(_value("RIDE_RIDER_CANCEL_FREE_S")))
        waited = now - trip.arrived_at >= timedelta(minutes=tariff.free_wait_min)
        if waited and now - trip.accepted_at > free:
            fee = tariff.cancel_fee_after_arrival
    move(trip, S.CANCELLED_RIDER, by=TripBy.RIDER, note=reason[:300],
         cancel_reason=reason[:300], cancel_fee=fee, pin_sealed="")  # fmt: skip
    _close_offers(trip)
    signals_out.trip_changed(trip)
    return trip


def _close_offers(trip: Trip) -> None:
    for offer in list(trip.offers.filter(answer="OPEN").select_related("driver")):
        signals_out.offer_taken(offer)
    trip.offers.filter(answer="OPEN").update(answer="TAKEN")


@transaction.atomic
def driver_cancels(*, driver: RideDriver, trip_id: Any, reason: str) -> Trip:
    """Early: the search goes on, without this driver. Later: the rider is told."""
    trip = _lock(trip_id, driver=driver)
    why = accounts.need_reason(reason)
    early = (
        trip.accepted_at is not None
        and trip.state in (S.ACCEPTED, S.ARRIVING)
        and (timezone.now() - trip.accepted_at).total_seconds() <= BACK_TO_SEARCH_S
    )
    if early:
        dispatch.start_search(trip, by=TripBy.DRIVER, note=why)
        signals_out.trip_left(driver, trip)
    else:
        move(trip, S.CANCELLED_DRIVER, by=TripBy.DRIVER, note=why, cancel_reason=why,
             pin_sealed="")  # fmt: skip
    signals_out.trip_changed(trip)
    return trip


@transaction.atomic
def office_cancels(*, actor: Any, trip_id: Any, reason: str, request: Any = None) -> Trip:
    trip = _lock(trip_id)
    why = accounts.need_reason(reason)
    before = trip.state
    move(trip, S.CANCELLED_DSCC, by=TripBy.OFFICE, actor=actor, note=why, cancel_reason=why,
         pin_sealed="")  # fmt: skip
    _close_offers(trip)
    audit.record(
        actor=actor, action=AuditAction.CANCEL, entity="ride.trip", entity_id=trip.pk,
        before={"state": before}, after={"state": trip.state, "reason": why}, request=request,
    )  # fmt: skip
    signals_out.trip_changed(trip)
    return trip


def owed(account: RideAccount) -> Decimal:
    """Cancellation fees not settled yet: shown at the next hire, never in its way."""
    from django.db.models import Sum

    total = Trip.objects.filter(rider=account).aggregate(s=Sum("cancel_fee"))["s"]
    return total or Decimal("0.00")


def active_of(account: RideAccount) -> Trip | None:
    return Trip.objects.filter(rider=account, state__in=BUSY).first()


def leave_all(account: RideAccount, driver: RideDriver | None) -> None:
    """Before an account goes: nothing may be under way; bookings are cancelled or given back, and
    quotes that led to nothing go."""
    mine = Trip.objects.filter(rider=account)
    if mine.filter(state__in=BUSY).exists() or (driver and dispatch.is_busy(driver.pk)):
        raise BusinessRuleError.from_code("RIDE_TRIP_OPEN")
    for pk in mine.filter(state=S.SCHEDULED).values_list("pk", flat=True):
        rider_cancels(account=account, trip_id=pk, reason="account deleted")
    if driver is not None:
        for pk in driver.trips.filter(state=S.SCHEDULED).values_list("pk", flat=True):
            unclaim(driver=driver, trip_id=pk, reason="account deleted")
        transaction.on_commit(lambda: live.end_duty(driver.pk), robust=True)
    Quote.objects.filter(created_for=account.pk, trip__isnull=True).delete()
