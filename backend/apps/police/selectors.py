"""Reads for police divisions, slots and bookings (every booking list is scoped by division)."""

from datetime import date, datetime, time
from typing import Any

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.core import demo, settings_store
from apps.iam.enums import ScopeType
from apps.iam.models import Role, User
from apps.iam.scoping import scope_queryset
from apps.workflow import engine
from apps.workflow.models import Application

from .enums import OPEN_STATUSES, BookingStatus
from .models import (
    InspectionBooking,
    InspectionPlace,
    InspectionSlot,
    PoliceDivision,
    PoliceDivisionWard,
)

PAGE = "page.police_bookings"
MANAGE = "booking.manage"


def booking_mode() -> str:
    return str(settings_store.get_value("BOOKING_MODE"))


def task_assignment() -> str:
    return str(settings_store.get_value("TASK_ASSIGNMENT"))


def when(on: date, at: time) -> datetime:
    return timezone.make_aware(datetime.combine(on, at))


def division_of_ward(ward_id: Any) -> PoliceDivision | None:
    if ward_id is None:
        return None
    link = (
        PoliceDivisionWard.objects.select_related("division")
        .filter(ward_id=ward_id, division__is_active=True)
        .first()
    )
    return link.division if link else None


def scope_bookings(
    user: Any, qs: QuerySet[InspectionBooking] | None = None
) -> QuerySet[InspectionBooking]:
    base = qs if qs is not None else InspectionBooking.objects.all()
    return scope_queryset(base, user, PAGE, scope_paths={ScopeType.POLICE_DIVISION: "division_id"})


def get_booking(user: Any, pk: Any) -> InspectionBooking | None:
    return (
        scope_bookings(user)
        .select_related("application", "division", "slot", "place", "assigned_to")
        .filter(pk=pk)
        .first()
    )


def current_booking(app: Application) -> InspectionBooking | None:
    """The open booking, or else the latest one."""
    qs = InspectionBooking.objects.select_related("slot", "place", "division").filter(
        application=app
    )
    return qs.filter(status__in=OPEN_STATUSES).first() or qs.order_by("-created_at").first()


def slots_with_room(
    division: PoliceDivision, *, from_day: date | None = None
) -> QuerySet[InspectionSlot]:
    """Open slots of the division from today (or ``from_day``), each with ``used`` and ``free``."""
    day = from_day or timezone.localdate()
    begun = Q()
    if from_day is None and demo.any_inspection_date():
        day = date.min  # TEMPORARY (ADR-X93): earlier days are offered too
    elif from_day is None:
        # today's slot that has started can no longer be booked, so it is not offered (B-051)
        begun = Q(date=day, start_time__lte=timezone.localtime().time())
    open_now = Q(bookings__status__in=[s.value for s in OPEN_STATUSES])
    return (
        InspectionSlot.objects.select_related("place")
        .filter(place__division=division, place__is_active=True, is_open=True, date__gte=day)
        .exclude(begun or Q(pk__in=[]))
        .annotate(used=Count("bookings", filter=open_now))
        .order_by("date", "start_time")
    )


def used(slot: InspectionSlot) -> int:
    return slot.bookings.filter(status__in=OPEN_STATUSES).count()


def scope_by_division(qs: QuerySet[Any], user: Any, permission: str) -> QuerySet[Any]:
    """Rows of ``qs`` (with a ``division_id``) in the divisions the user holds ``permission``."""
    return scope_queryset(
        qs, user, permission, scope_paths={ScopeType.POLICE_DIVISION: "division_id"}
    )


def places(user: Any) -> QuerySet[InspectionPlace]:
    return scope_queryset(
        InspectionPlace.objects.select_related("division"),
        user,
        PAGE,
        scope_paths={ScopeType.POLICE_DIVISION: "division_id"},
    )


def division_staff(division_id: Any) -> list[User]:
    """Police officers who may handle this division's bookings: holders of a police role with
    ``booking.manage`` whose scope is everything or this division."""
    seen: dict[Any, User] = {}
    roles = Role.objects.filter(
        is_active=True,
        organisation_kind="POLICE",
        role_permissions__permission__code=MANAGE,
    ).distinct()
    for role in roles:
        for a in engine.role_assignments(role):
            if a.user_id in seen:
                continue
            if a.scope_type == ScopeType.ALL or str(division_id) in {str(i) for i in a.scope_ids}:
                seen[a.user_id] = a.user
    return sorted(seen.values(), key=lambda u: u.email)


def least_busy(division_id: Any) -> User | None:
    staff = division_staff(division_id)
    if not staff:
        return None
    load = dict(
        InspectionBooking.objects.filter(assigned_to__in=staff, status__in=OPEN_STATUSES)
        .values_list("assigned_to")
        .annotate(n=Count("pk"))
        .values_list("assigned_to", "n")
    )
    return min(staff, key=lambda u: (load.get(u.pk, 0), u.email))


def due_for_reminder(now: datetime, *, day_hours: int, soon_hours: int) -> list[InspectionBooking]:
    """Confirmed bookings that start within the reminder window and were not reminded yet."""
    from datetime import timedelta

    qs = InspectionBooking.objects.select_related("application", "place").filter(
        status=BookingStatus.CONFIRMED, scheduled_on__isnull=False, start_time__isnull=False
    )
    out = []
    for b in qs.filter(
        scheduled_on__lte=timezone.localtime(now + timedelta(hours=day_hours)).date()
    ):
        start = when(b.scheduled_on, b.start_time)  # type: ignore[arg-type]
        left = start - now
        if left <= timedelta(0):
            continue
        if (not b.reminder_day_sent and left <= timedelta(hours=day_hours)) or (
            not b.reminder_hours_sent and left <= timedelta(hours=soon_hours)
        ):
            out.append(b)
    return out
