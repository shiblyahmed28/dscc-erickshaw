"""The states of a trip (spec §5.1): the table of what may follow what, and the one function that
changes a state and writes the history. Nothing else sets ``Trip.state``."""

from typing import Any

from django.contrib.gis.geos import Point
from django.db import connection
from django.utils import timezone

from apps.core.exceptions import ConflictError

from .enums import TripBy
from .enums import TripState as S
from .trip_models import Trip, TripEvent

_CANCEL = {S.CANCELLED_RIDER, S.CANCELLED_DSCC}
NEXT: dict[str, frozenset[str]] = {
    # straight to NO_DRIVER: the rider was still on another trip long after the booked time
    S.SCHEDULED: frozenset({S.SEARCHING, S.ACCEPTED, S.NO_DRIVER, *_CANCEL}),
    S.REQUESTED: frozenset({S.SEARCHING, *_CANCEL}),
    S.SEARCHING: frozenset({S.ACCEPTED, S.NO_DRIVER, *_CANCEL}),
    # back to SEARCHING: the driver gave up within the first minute
    S.ACCEPTED: frozenset({S.ARRIVING, S.SEARCHING, S.CANCELLED_DRIVER, *_CANCEL}),
    S.ARRIVING: frozenset({S.ARRIVED, S.SEARCHING, S.CANCELLED_DRIVER, *_CANCEL}),
    S.ARRIVED: frozenset({S.ON_TRIP, S.CANCELLED_DRIVER, *_CANCEL}),
    S.ON_TRIP: frozenset({S.COMPLETED, S.CANCELLED_DSCC}),
    S.COMPLETED: frozenset(),
    S.NO_DRIVER: frozenset(),
    S.CANCELLED_RIDER: frozenset(),
    S.CANCELLED_DRIVER: frozenset(),
    S.CANCELLED_DSCC: frozenset(),
}


def allowed(before: str, after: str) -> bool:
    return after in NEXT[S(before)]


def move(
    trip: Trip,
    to: str,
    *,
    by: str,
    actor: Any = None,
    note: str = "",
    at: Point | None = None,
    **fields: Any,
) -> TripEvent:
    """Moves a trip the caller has locked, with the fields that go with it, and writes who, when
    and where."""
    if not connection.in_atomic_block:
        raise RuntimeError("a trip is moved inside a transaction, on a locked row")
    if not allowed(trip.state, to):
        raise ConflictError.from_code("RIDE_TRIP_STATE")
    before, now = trip.state, timezone.now()
    trip.state, trip.state_at = to, now
    for name, value in fields.items():
        setattr(trip, name, value)
    trip.save(update_fields=["state", "state_at", "updated_at", *fields])
    return TripEvent.objects.create(
        trip=trip, from_state=before, to_state=to, by=by, actor=actor, note=note, at=now,
        location=at,
    )  # fmt: skip


def begin(trip: Trip, state: str) -> TripEvent:
    """The first row of the history of a new trip."""
    trip.state = state
    trip.save()
    return TripEvent.objects.create(trip=trip, to_state=state, by=TripBy.RIDER, at=trip.state_at)
