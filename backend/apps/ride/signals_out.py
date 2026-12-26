"""What the apps are told (spec §7.1). A message goes to the open sockets after the commit; with no
socket open, a push wakes the telephone. A lost message harms nothing: the apps also ask."""

from typing import Any
from uuid import UUID

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from . import live, push, routing
from .account_models import RideDriver
from .enums import TripState
from .trip_models import BUSY, Trip, TripOffer


def group(account_id: UUID | str) -> str:
    return f"ride.account.{account_id}"


def _tell(account_id: UUID | str, kind: str, body: dict[str, Any]) -> None:
    def send() -> None:
        try:
            async_to_sync(get_channel_layer().group_send)(
                group(account_id), {"type": "ride.message", "kind": kind, "body": body}
            )
        finally:
            push.wake(account_id, kind, body)

    transaction.on_commit(send, robust=True)


def offer_sent(offer: TripOffer) -> None:
    _tell(offer.driver.account_id, "offer", {"offer_id": str(offer.pk)})


def offer_taken(offer: TripOffer) -> None:
    _tell(offer.driver.account_id, "offer.taken", {"offer_id": str(offer.pk)})


def trip_changed(trip: Trip) -> None:
    last = trip.events.order_by("-id").values_list("id", flat=True).first()
    body = {"trip_id": str(trip.pk), "state": trip.state, "event_id": last}
    _tell(trip.rider_id, "trip.update", body)
    if trip.driver is not None:
        _tell(trip.driver.account_id, "trip.update", body)
        if trip.state != TripState.SCHEDULED:
            _follow(trip.driver.pk, trip if trip.state in BUSY else None)


def _follow(driver_id: UUID, trip: Trip | None) -> None:
    now = (
        None
        if trip is None
        else {
            "trip": str(trip.pk),
            "rider": str(trip.rider_id),
            "state": str(trip.state),
            "pickup": f"{trip.pickup.x},{trip.pickup.y}",
            "drop": f"{trip.drop.x},{trip.drop.y}",
        }
    )
    transaction.on_commit(lambda: live.set_trip(driver_id, now), robust=True)


def trip_left(driver: RideDriver, trip: Trip) -> None:
    """The trip looks for another driver; this one has nothing to do with it any more."""
    _follow(driver.pk, None)
    _tell(driver.account_id, "trip.left", {"trip_id": str(trip.pk)})


def driver_moved(follow: dict[str, str], lng: float, lat: float) -> None:
    """Straight to an open socket: too often for a push, and the next one follows in seconds."""
    goal = follow["drop" if follow["state"] == TripState.ON_TRIP else "pickup"].split(",")
    way = routing.estimate((lng, lat), (float(goal[0]), float(goal[1])))
    async_to_sync(get_channel_layer().group_send)(
        group(follow["rider"]),
        {
            "type": "ride.message",
            "kind": "driver.location",
            "body": {"trip_id": follow["trip"], "lng": lng, "lat": lat, "eta_s": way.duration_s},
        },
    )


def signed_out(account_id: UUID | str) -> None:
    _tell(account_id, "signed.out", {})


def reminder(trip: Trip) -> None:
    _tell(trip.rider_id, "booking.reminder", {"trip_id": str(trip.pk)})
