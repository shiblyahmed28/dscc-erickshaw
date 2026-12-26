"""Reading trips for the apps: always through the account they belong to."""

from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from . import live, onboarding, trips
from .account_models import RideAccount, RideDriver
from .enums import OfferAnswer, TripState
from .trip_models import BUSY, Trip, TripEvent, TripOffer


def full() -> QuerySet[Trip]:
    return Trip.objects.select_related(
        "quote", "rider", "driver__account", "driver__licence__holder_person", "vehicle"
    ).prefetch_related("events", "vehicle__registrations")


def of_rider(account: RideAccount) -> QuerySet[Trip]:
    return full().filter(rider=account)


def of_driver(driver: RideDriver) -> QuerySet[Trip]:
    return full().filter(driver=driver)


def open_offer(driver: RideDriver) -> TripOffer | None:
    return (
        TripOffer.objects.select_related("trip__quote")
        .filter(driver=driver, answer=OfferAnswer.OPEN, expires_at__gt=timezone.now())
        .first()
    )


def bookings(driver: RideDriver) -> QuerySet[Trip]:
    """The driver's own bookings and the free ones their e-rickshaws have the seats for, in the
    zones those belong to ("near their usual area", spec §5.3)."""
    rows = Trip.objects.select_related("quote", "pickup_zone").filter(
        state=TripState.SCHEDULED, scheduled_for__gt=timezone.now()
    )
    mine = rows.filter(driver=driver)
    cars = [k.vehicle for k in onboarding.open_links(driver)]
    if not cars or not trips.claims_on():
        return mine.order_by("scheduled_for")
    free = rows.filter(
        driver__isnull=True,
        party_size__lte=max(c.passenger_capacity or 0 for c in cars),
        pickup_zone_id__in=[c.op_zone_id for c in cars],
    ).exclude(rider=driver.account_id)
    return (mine | free).order_by("scheduled_for")


def driver_of(account: RideAccount) -> RideDriver | None:
    return RideDriver.objects.select_related("account").filter(account=account).first()


def now_of(account: RideAccount, after: int = 0) -> dict[str, Any]:
    """What an app shows when it opens or comes back; ``after`` is the last event it saw."""
    driver = driver_of(account)
    trip = of_rider(account).filter(state__in=BUSY).first()
    driving = of_driver(driver).filter(state__in=BUSY).first() if driver else None
    seen = [t.pk for t in (trip, driving) if t is not None]
    if after:  # a trip that ended while the app was away
        last = TripEvent.objects.select_related("trip").filter(pk=after).first()
        if last is not None and (
            last.trip.rider_id == account.pk
            or (driver is not None and last.trip.driver_id == driver.pk)
        ):
            seen.append(last.trip_id)
    return {
        "trip": trip,
        "driving": driving,
        "offer": open_offer(driver) if driver else None,
        "owed": trips.owed(account),
        "events": TripEvent.objects.filter(trip__in=seen, pk__gt=after).order_by("pk"),
        "online_with": live.duty(driver.pk) if driver else None,
    }
