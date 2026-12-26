"""The clock of the trips (RD1.3). Every task may run twice or late without harm."""

import logging
from datetime import datetime, timedelta

from celery import shared_task
from django.db.models import Q
from django.utils import timezone

from apps.core import settings_store

from . import dispatch, trips
from .enums import TripState
from .trip_models import Trip, TripPoint

log = logging.getLogger(__name__)
LOST_S = 10  # a search with no open offer this long after its last one lost its task


@shared_task(name="ride.dispatch_round")
def dispatch_round(trip_id: str) -> str:
    return dispatch.round_of(trip_id)


@shared_task(name="ride.sweep_searches")
def sweep_searches() -> int:
    """Every half minute: a search whose next round never came (a restarted worker) goes on."""
    late = timezone.now() - timedelta(seconds=LOST_S)
    stuck = Trip.objects.filter(state=TripState.SEARCHING, search_from__lte=late).exclude(
        Q(offers__answer="OPEN") & Q(offers__expires_at__gt=late)
    )
    return _each(stuck, dispatch.round_of)


@shared_task(name="ride.dispatch_bookings")
def dispatch_bookings() -> int:
    """Every minute: the bookings whose time is near."""
    ahead = timedelta(minutes=int(settings_store.get_value("RIDE_PREBOOK_DISPATCH_MIN")))
    due = Trip.objects.filter(state=TripState.SCHEDULED, scheduled_for__lte=timezone.now() + ahead)
    return _each(due, trips.dispatch_booking)


@shared_task(name="ride.remind_riders")
def remind_riders() -> int:
    """Every five minutes: one reminder an hour before a booked pickup."""
    now = timezone.now()
    due = Trip.objects.filter(
        state=TripState.SCHEDULED,
        reminded_at__isnull=True,
        scheduled_for__gt=now,
        scheduled_for__lte=now + timedelta(hours=1),
        # a booking made for less than an hour from now needs none
        created_at__lt=now - timedelta(minutes=5),
    )
    return _each(due, trips.remind)


def _each(rows, do) -> int:
    done = 0
    for pk in list(rows.values_list("pk", flat=True).distinct()):
        try:
            do(pk)
            done += 1
        except Exception:  # one bad trip must not stop the others
            log.exception("ride: a trip could not be moved on", extra={"trip": str(pk)})
    return done


@shared_task(name="ride.purge_routes")
def purge_routes(now: datetime | None = None) -> dict[str, int]:
    """Every night (spec §12): routes older than RIDE_ROUTE_RETENTION_DAYS go, and so do the
    quotes nobody used (they hold where somebody wanted to go)."""
    from .models import Quote

    now = now or timezone.now()
    days = int(settings_store.get_value("RIDE_ROUTE_RETENTION_DAYS"))
    points, _ = TripPoint.objects.filter(at__lt=now - timedelta(days=days)).delete()
    quotes, _ = Quote.objects.filter(
        trip__isnull=True, expires_at__lt=now - timedelta(days=1)
    ).delete()
    return {"points": points, "quotes": quotes}


@shared_task(name="ride.send_push", ignore_result=True)
def send_push(account_id: str, kind: str, body: dict[str, str]) -> int:
    from . import push

    return push.deliver(account_id, kind, body)
