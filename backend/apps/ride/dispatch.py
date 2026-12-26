"""Finding a driver (spec §5.2). A search runs in rounds: each offers the trip to the nearest free
drivers at the same time; when all have answered or the time is over, the next round asks the next
ones, farther out. A round is a Celery task; a sweep every half minute picks up a search whose
task was lost, so two rounds at once must be harmless: every one locks the trip first.

Lock order everywhere: trip → offers (by id) → driver."""

from datetime import timedelta
from typing import Any
from uuid import UUID

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.fleet.models import Vehicle

from . import live, onboarding, selectors, signals_out
from .account_models import DriverVehicleLink, RideDriver
from .enums import OfferAnswer, TripBy, TripState
from .transitions import move
from .trip_models import BUSY, Trip, TripOffer


def _number(key: str) -> int:
    return int(settings_store.get_value(key))


def ready_link(driver_id: UUID | str, vehicle_id: UUID | str) -> DriverVehicleLink | None:
    """The consent under which this driver may drive this e-rickshaw now: the checks of RD1.2."""
    link = (
        DriverVehicleLink.objects.select_related("driver", "vehicle")
        .filter(driver_id=UUID(str(driver_id)), vehicle_id=vehicle_id, revoked_at__isnull=True)
        .first()
    )
    return link if link is not None and not onboarding.problems(link.driver, link) else None


def is_busy(driver_id: UUID | str) -> bool:
    return Trip.objects.filter(driver_id=UUID(str(driver_id)), state__in=BUSY).exists()


def vehicle_busy(vehicle_id: UUID | str) -> bool:
    return Trip.objects.filter(vehicle_id=vehicle_id, state__in=BUSY).exists()


def candidates(trip: Trip, *, radius_m: int, most: int) -> list[tuple[live.Spot, int]]:
    """The nearest drivers who are free, fit to drive, have enough seats and were not asked."""
    asked = {str(pk) for pk in trip.offers.values_list("driver_id", flat=True)}
    # nobody hires themselves
    asked |= {
        str(pk)
        for pk in RideDriver.objects.filter(account=trip.rider_id).values_list("pk", flat=True)
    }
    open_now = {
        str(pk)
        for pk in TripOffer.objects.filter(answer=OfferAnswer.OPEN).values_list(
            "driver_id", flat=True
        )
    }
    found = []
    areas = selectors.service_areas().filter(boundary__intersects=trip.pickup)
    around = [
        pair
        for area in areas
        for pair in live.near(
            area=area.code, lng=trip.pickup.x, lat=trip.pickup.y, radius_m=radius_m
        )
    ]
    for spot, metres in sorted(around, key=lambda pair: pair[1]):
        if spot.driver in asked or spot.driver in open_now:
            continue
        seats = (
            Vehicle.objects.filter(pk=spot.vehicle)
            .values_list("passenger_capacity", flat=True)
            .first()
        )
        if not seats or seats < trip.party_size:
            continue
        if is_busy(spot.driver) or vehicle_busy(spot.vehicle):
            continue
        if ready_link(spot.driver, spot.vehicle) is None:
            continue
        asked.add(spot.driver)
        found.append((spot, metres))
        if len(found) == most:
            break
    return found


def start_search(trip: Trip, *, by: str = TripBy.SYSTEM, note: str = "") -> None:
    """The caller holds the trip."""
    move(trip, TripState.SEARCHING, by=by, note=note, search_from=timezone.now(),
         driver=None, vehicle=None, accepted_at=None)  # fmt: skip
    next_round(trip.pk)


def next_round(trip_id: UUID | str, after_s: int = 0) -> None:
    from .tasks import dispatch_round

    transaction.on_commit(
        lambda: dispatch_round.apply_async(args=[str(trip_id)], countdown=after_s)
    )


@transaction.atomic
def round_of(trip_id: UUID | str) -> str:
    """One round. Says what it did, for the log and the tests."""
    trip = Trip.objects.select_for_update().filter(pk=trip_id).first()
    if trip is None or trip.state != TripState.SEARCHING or trip.search_from is None:
        return "over"
    now = timezone.now()
    close_expired(trip)
    if trip.offers.filter(answer=OfferAnswer.OPEN).exists():
        return "waiting"
    passed = (now - trip.search_from).total_seconds()
    if passed >= _number("RIDE_SEARCH_TIMEOUT_S"):
        move(trip, TripState.NO_DRIVER, by=TripBy.SYSTEM)
        signals_out.trip_changed(trip)
        return "no_driver"
    # the first round looks close by; every later one as far as allowed
    first = not trip.offers.filter(sent_at__gte=trip.search_from).exists()
    near, far = _number("RIDE_SEARCH_RADIUS_M"), _number("RIDE_SEARCH_MAX_RADIUS_M")
    most = _number("RIDE_OFFER_DRIVERS")
    found = candidates(trip, radius_m=near, most=most) if first else []
    found = found or candidates(trip, radius_m=max(near, far), most=most)
    seconds = _number("RIDE_OFFER_SECONDS")
    sent = 0
    for spot, metres in found:
        try:
            with transaction.atomic():
                offer = TripOffer.objects.create(
                    trip=trip, driver_id=spot.driver, vehicle_id=spot.vehicle, away_m=metres,
                    sent_at=now, expires_at=now + timedelta(seconds=seconds),
                )  # fmt: skip
        except IntegrityError:  # another trip asked this driver in the same moment
            continue
        sent += 1
        signals_out.offer_sent(offer)
    # nobody there: look again soon, somebody may come online or become free
    next_round(trip.pk, seconds + 1 if sent else min(5, seconds))
    return "offered" if sent else "nobody"


def close_expired(trip: Trip) -> None:
    trip.offers.filter(answer=OfferAnswer.OPEN, expires_at__lte=timezone.now()).update(
        answer=OfferAnswer.EXPIRED
    )


# ---------------------------------------------------------------- the driver's answer
@transaction.atomic
def accept(*, driver: RideDriver, offer_id: Any) -> Trip:
    """The first one wins: the trip's row is the lock, the state says whether it is still free."""
    offer = TripOffer.objects.filter(pk=offer_id, driver=driver).first()
    if offer is None:
        raise BusinessRuleError.from_code("RIDE_OFFER_GONE", status=404)
    trip = Trip.objects.select_for_update().get(pk=offer.trip_id)
    offer = TripOffer.objects.select_for_update().get(pk=offer.pk)
    if offer.answer == OfferAnswer.ACCEPTED and trip.driver_id == driver.pk:
        return trip  # the same tap twice, or a retry after a lost answer
    if trip.state != TripState.SEARCHING or offer.answer == OfferAnswer.TAKEN:
        raise ConflictError.from_code("RIDE_OFFER_TAKEN")
    now = timezone.now()
    if offer.answer != OfferAnswer.OPEN or offer.expires_at <= now:
        raise ConflictError.from_code("RIDE_OFFER_OVER")
    RideDriver.objects.select_for_update().get(pk=driver.pk)
    if ready_link(driver.pk, offer.vehicle_id) is None or vehicle_busy(offer.vehicle_id):
        raise BusinessRuleError.from_code("RIDE_DRIVER_NOT_READY")
    offer.answer, offer.answered_at = OfferAnswer.ACCEPTED, now
    offer.save(update_fields=["answer", "answered_at", "updated_at"])
    try:
        with transaction.atomic():
            move(trip, TripState.ACCEPTED, by=TripBy.DRIVER, driver=driver,
                 vehicle_id=offer.vehicle_id, accepted_at=now)  # fmt: skip
    except IntegrityError:  # this driver has just been given another trip
        raise ConflictError.from_code("RIDE_DRIVER_BUSY") from None
    move(trip, TripState.ARRIVING, by=TripBy.DRIVER)  # an immediate hire: the driver comes now
    others = list(trip.offers.filter(answer=OfferAnswer.OPEN))
    trip.offers.filter(answer=OfferAnswer.OPEN).update(answer=OfferAnswer.TAKEN)
    for other in others:
        signals_out.offer_taken(other)
    signals_out.trip_changed(trip)
    return trip


@transaction.atomic
def decline(*, driver: RideDriver, offer_id: Any) -> None:
    offer = TripOffer.objects.filter(pk=offer_id, driver=driver).first()
    if offer is None:
        raise BusinessRuleError.from_code("RIDE_OFFER_GONE", status=404)
    trip = Trip.objects.select_for_update().get(pk=offer.trip_id)
    changed = TripOffer.objects.filter(pk=offer.pk, answer=OfferAnswer.OPEN).update(
        answer=OfferAnswer.DECLINED, answered_at=timezone.now()
    )
    if changed and not trip.offers.filter(answer=OfferAnswer.OPEN).exists():
        next_round(trip.pk)  # everybody has answered: no need to wait for the clock
