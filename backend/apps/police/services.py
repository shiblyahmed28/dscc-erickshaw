"""Police divisions, routing and inspection booking (W6.1). Every write is audited; the booking
checks run under row locks (the application, then the slot) so two citizens cannot take the last
place of a slot."""

from datetime import date, datetime, time
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, demo, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet import selectors as fleet_selectors
from apps.workflow import engine
from apps.workflow.enums import ApplicationState, StageKind, StepStatus
from apps.workflow.models import Application

from . import selectors
from .enums import MAX_PROPOSED_DATES, OPEN_STATUSES, BookingMode, BookingStatus, TaskAssignment
from .models import (
    InspectionBooking,
    InspectionPlace,
    InspectionSlot,
    PoliceDivision,
    PoliceDivisionWard,
)


def _audit(actor: Any, action: str, entity: str, obj: Any, **kw: Any) -> None:
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=action,
        entity=f"police.{entity}",
        entity_id=obj.pk,
        **kw,
    )


# ------------------------------------------------------------------ divisions, ward map, places


def save_division(
    *, actor: Any, division: PoliceDivision | None = None, **fields: Any
) -> PoliceDivision:
    before = None
    if division is None:
        division = PoliceDivision()
        action = AuditAction.CREATE
    else:
        action = AuditAction.UPDATE
        before = {k: getattr(division, k) for k in fields}
    for key, value in fields.items():
        setattr(division, key, value)
    division.stamp(actor)
    division.save()
    _audit(actor, action, "division", division, before=before, after=fields)
    return division


def set_ward_division(
    *, actor: Any, ward_id: Any, division: PoliceDivision, reviewed: bool = True
) -> PoliceDivisionWard:
    """Put a ward in a division (a ward belongs to exactly one) and mark the line reviewed."""
    with transaction.atomic():
        link = PoliceDivisionWard.objects.select_for_update().filter(ward_id=ward_id).first()
        before = None
        if link is None:
            link = PoliceDivisionWard(ward_id=ward_id, division=division)
            action = AuditAction.CREATE
        else:
            action = AuditAction.UPDATE
            before = {"division": str(link.division_id), "needs_review": link.needs_review}
            link.division = division
        link.needs_review = not reviewed
        link.stamp(actor)
        link.save()
        _audit(
            actor,
            action,
            "division_ward",
            link,
            before=before,
            after={"division": str(division.pk), "needs_review": link.needs_review},
        )
    return link


def save_place(
    *, actor: Any, place: InspectionPlace | None = None, **fields: Any
) -> InspectionPlace:
    before = None
    if place is None:
        place = InspectionPlace()
        action = AuditAction.CREATE
    else:
        action = AuditAction.UPDATE
        before = {k: str(getattr(place, k)) for k in fields}
    for key, value in fields.items():
        setattr(place, key, value)
    place.stamp(actor)
    place.save()
    _audit(
        actor, action, "place", place, before=before, after={k: str(v) for k, v in fields.items()}
    )
    return place


# ------------------------------------------------------------------ routing


def division_for(app: Application) -> PoliceDivision | None:
    """The division of the garage's ward (the vehicle's primary garage, else the ward the
    registration number was drawn from)."""
    ward_id = None
    if app.vehicle_id:
        current = fleet_selectors.current_garage(app.vehicle)  # type: ignore[arg-type]
        if current is not None:
            ward_id = current.garage.ward_id
    return selectors.division_of_ward(ward_id or app.registration_ward_id)


def route(app: Application, actor: Any = None, *, force: bool = False) -> PoliceDivision | None:
    """Set the application's police division from its garage's ward. Idempotent; a division set by
    hand stays unless ``force``. None when the ward is not mapped (the police admin is told by the
    booking refusal, and can route by hand)."""
    if app.police_division_id and not force:
        return app.police_division
    division = division_for(app)
    if division is None or division.pk == app.police_division_id:
        return division
    before = str(app.police_division_id) if app.police_division_id else None
    app.police_division = division
    app.save(update_fields=["police_division", "updated_at"])
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=app.pk,
        before={"police_division": before},
        after={"police_division": str(division.pk), "routed": True},
    )
    return division


def set_division(*, actor: Any, application: Application, division: PoliceDivision) -> Application:
    """The police administrator routes an application by hand (ward not mapped, or a correction)."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        if InspectionBooking.objects.filter(application=app, status__in=OPEN_STATUSES).exists():
            raise BusinessRuleError.from_code("BOOKING_EXISTS")
        app.police_division = division
        app.save(update_fields=["police_division", "updated_at"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            after={"police_division": str(division.pk), "routed_by_hand": True},
        )
    return app


# ------------------------------------------------------------------ slots


def publish_slots(
    *,
    actor: Any,
    place: InspectionPlace,
    dates: list[date],
    start_time: time,
    end_time: time,
    capacity: int,
) -> list[InspectionSlot]:
    """One slot per date at the same hours. A date that already has the slot is left as it is; one
    that was closed is opened again with the new end and capacity (a slot closed by mistake had no
    way back, B-145). Returns the slots made or opened."""
    today = timezone.localdate()
    if end_time <= start_time or capacity < 1 or not dates:
        raise BusinessRuleError.from_code("validation")
    created: list[InspectionSlot] = []
    with transaction.atomic():
        for day in sorted(set(dates)):
            if day < today and not demo.any_inspection_date():
                raise BusinessRuleError.from_code("SLOT_PAST")
            try:
                with transaction.atomic():  # a savepoint: two publishers at once is not an error
                    slot, made = InspectionSlot.objects.get_or_create(
                        place=place,
                        date=day,
                        start_time=start_time,
                        defaults={"end_time": end_time, "capacity": capacity},
                    )
            except IntegrityError:
                continue  # the other publisher made it first
            if not made:
                slot = InspectionSlot.objects.select_for_update().get(pk=slot.pk)
                if slot.is_open:
                    continue
                slot.is_open, slot.end_time, slot.capacity = True, end_time, capacity
            slot.stamp(actor)
            slot.save()
            _audit(
                actor,
                AuditAction.CREATE if made else AuditAction.UPDATE,
                "slot",
                slot,
                after={
                    "date": str(day),
                    "capacity": capacity,
                    "place": str(place.pk),
                    "is_open": True,
                },
            )
            created.append(slot)
    return created


def close_slot(*, actor: Any, slot: InspectionSlot) -> InspectionSlot:
    with transaction.atomic():
        locked = InspectionSlot.objects.select_for_update().get(pk=slot.pk)
        if locked.bookings.filter(status__in=OPEN_STATUSES).exists():
            raise BusinessRuleError.from_code("SLOT_HAS_BOOKINGS")
        locked.is_open = False
        locked.stamp(actor)
        locked.save(update_fields=["is_open", "updated_at", "updated_by"])
        _audit(actor, AuditAction.UPDATE, "slot", locked, after={"is_open": False})
    return locked


def _has_begun(day: date, start: time) -> bool:
    """A time that can no longer be booked (never so while the demonstration aid is on)."""
    if demo.any_inspection_date():
        return False
    return selectors.when(day, start) <= timezone.now()


def _take_slot(
    slot_id: Any, division: PoliceDivision, *, exclude: InspectionBooking | None = None
) -> InspectionSlot:
    """Lock the slot and check it can take one more booking."""
    slot = (
        InspectionSlot.objects.select_for_update()
        .select_related("place")
        .filter(pk=slot_id)
        .first()
    )
    if slot is None or not slot.is_open or not slot.place.is_active:
        raise BusinessRuleError.from_code("SLOT_CLOSED")
    if slot.place.division_id != division.pk:
        raise BusinessRuleError.from_code("SLOT_OTHER_DIVISION")
    if _has_begun(slot.date, slot.start_time):
        raise BusinessRuleError.from_code("SLOT_PAST")
    taken = slot.bookings.filter(status__in=OPEN_STATUSES)
    if exclude is not None:
        taken = taken.exclude(pk=exclude.pk)
    if taken.count() >= slot.capacity:
        raise BusinessRuleError.from_code("SLOT_FULL")
    return slot


def _apply_slot(booking: InspectionBooking, slot: InspectionSlot) -> None:
    booking.slot = slot
    booking.place = slot.place
    booking.scheduled_on = slot.date
    booking.start_time = slot.start_time
    booking.end_time = slot.end_time


# ------------------------------------------------------------------ booking


def _booking_open(app: Application) -> bool:
    """A booking may be asked for while the booking step waits, and again after the police marked a
    no-show or the booking was cancelled (the step is done by then, the inspection step waits)."""
    if app.workflow_steps.filter(stage_kind=StageKind.BOOKING, status=StepStatus.ACTIVE).exists():
        return True
    if (
        app.state == ApplicationState.FITNESS_FAILED
    ):  # a re-inspection, if the Police settings allow
        from apps.compliance import services as compliance_services

        return compliance_services.reinspection_left(app.vehicle_id, app.pk) > 0
    if app.state != ApplicationState.INSPECTION_SCHEDULED:
        return False
    # the inspection has started (its booking is DONE) but is not completed: no second booking
    # while the inspector is working on it (W6 audit)
    latest = InspectionBooking.objects.filter(application=app).order_by("-created_at").first()
    if latest is not None and latest.status == BookingStatus.DONE:
        from apps.compliance.models import Inspection

        if Inspection.objects.filter(application_id=app.pk, completed_at__isnull=True).exists():
            return False
    return True


def request_booking(
    *,
    actor: Any,
    application: Application,
    slot_id: Any = None,
    dates: list[date] | None = None,
    note: str = "",
) -> InspectionBooking:
    """The citizen takes a published slot, or proposes one to three dates (as the booking mode
    allows). The booking waits for the police to confirm."""
    dates = sorted(set(dates or []))
    if (slot_id is None) == (not dates):
        raise BusinessRuleError.from_code("validation")
    mode = selectors.booking_mode()
    if slot_id is not None and mode == BookingMode.PROPOSE_ONLY:
        raise BusinessRuleError.from_code("BOOKING_MODE_OFF")
    if dates and mode == BookingMode.SLOTS_ONLY:
        raise BusinessRuleError.from_code("BOOKING_MODE_OFF")
    today = timezone.localdate()
    too_early = bool(dates) and dates[0] <= today and not demo.any_inspection_date()
    if dates and (len(dates) > MAX_PROPOSED_DATES or too_early):
        raise BusinessRuleError.from_code("BOOKING_DATES_INVALID")
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        if not _booking_open(app):
            raise BusinessRuleError.from_code("BOOKING_NOT_OPEN")
        if InspectionBooking.objects.filter(application=app, status__in=OPEN_STATUSES).exists():
            raise BusinessRuleError.from_code("BOOKING_EXISTS")
        division = route(app, actor)
        if division is None:
            raise BusinessRuleError.from_code("DIVISION_UNROUTED")
        booking = InspectionBooking(
            application=app,
            division=division,
            status=BookingStatus.REQUESTED,
            proposed_dates=dates,
            note=note[:300],
        )
        if slot_id is not None:
            _apply_slot(booking, _take_slot(slot_id, division))
        if selectors.task_assignment() == TaskAssignment.LEAST_BUSY:
            booking.assigned_to = selectors.least_busy(division.pk)
        booking.stamp(actor)
        booking.save()
        _audit(
            actor,
            AuditAction.CREATE,
            "booking",
            booking,
            after={
                "application": str(app.pk),
                "division": str(division.pk),
                "slot": str(booking.slot_id) if booking.slot_id else None,
                "proposed_dates": [str(d) for d in dates],
            },
        )
        _emit("booking.requested", booking, actor)
    return booking


def _lock(booking: InspectionBooking) -> InspectionBooking:
    return (
        InspectionBooking.objects.select_for_update()
        .select_related("application")
        .get(pk=booking.pk)
    )


def _target(
    booking: InspectionBooking,
    *,
    slot_id: Any,
    place_id: Any,
    on: date | None,
    start: time | None,
    end: time | None,
    require_proposed: bool,
) -> None:
    """Set where and when the booking takes place, from a slot or from a place, date and time."""
    division = booking.division
    if slot_id is not None:
        _apply_slot(booking, _take_slot(slot_id, division, exclude=booking))
        return
    if place_id is None or on is None or start is None or end is None or end <= start:
        raise BusinessRuleError.from_code("BOOKING_PLACE_REQUIRED")
    place = InspectionPlace.objects.filter(pk=place_id, division=division, is_active=True).first()
    if place is None:
        raise BusinessRuleError.from_code("SLOT_OTHER_DIVISION")
    if require_proposed and booking.proposed_dates and on not in booking.proposed_dates:
        raise BusinessRuleError.from_code("BOOKING_DATE_NOT_PROPOSED")
    if _has_begun(on, start):
        raise BusinessRuleError.from_code("SLOT_PAST")
    booking.slot = None
    booking.place = place
    booking.scheduled_on = on
    booking.start_time = start
    booking.end_time = end


def confirm(
    *,
    actor: Any,
    booking: InspectionBooking,
    slot_id: Any = None,
    place_id: Any = None,
    on: date | None = None,
    start: time | None = None,
    end: time | None = None,
) -> InspectionBooking:
    """Police confirm a requested booking: as asked (a slot) or at a place, date and time chosen
    from the proposed dates. The first confirmation finishes the application's booking step."""
    with transaction.atomic():
        locked = _lock(booking)
        if locked.status != BookingStatus.REQUESTED:
            raise BusinessRuleError.from_code("BOOKING_STATE")
        if slot_id is None and place_id is None and locked.slot_id is None:
            raise BusinessRuleError.from_code("BOOKING_PLACE_REQUIRED")
        if slot_id is not None or place_id is not None:
            _target(
                locked,
                slot_id=slot_id,
                place_id=place_id,
                on=on,
                start=start,
                end=end,
                require_proposed=True,
            )
        if slot_id is None and place_id is None and locked.slot_id is not None:
            held = locked.slot
            if held is not None and _has_begun(held.date, held.start_time):
                raise BusinessRuleError.from_code("SLOT_PAST")  # the held slot has begun already
        _set_confirmed(locked, actor)
        _audit(
            actor,
            AuditAction.UPDATE,
            "booking",
            locked,
            before={"status": BookingStatus.REQUESTED},
            after={
                "status": BookingStatus.CONFIRMED,
                "scheduled_on": str(locked.scheduled_on),
                "start_time": str(locked.start_time),
                "place": str(locked.place_id),
            },
        )
        app = Application.objects.select_for_update().get(pk=locked.application_id)
        engine.confirm_booking(app=app, actor=actor)  # False when the step was done already
        if app.state == ApplicationState.FITNESS_FAILED:  # a re-inspection: reopen the inspection
            from apps.workflow import approvals

            approvals.reopen_inspection(actor=actor, application=app)
        _emit("booking.confirmed", locked, actor)
    return locked


def _set_confirmed(booking: InspectionBooking, actor: Any) -> None:
    booking.status = BookingStatus.CONFIRMED
    booking.confirmed_by = actor
    booking.confirmed_at = timezone.now()
    booking.reminder_day_sent = False
    booking.reminder_hours_sent = False
    booking.stamp(actor)
    booking.save()


def reschedule(
    *,
    actor: Any,
    booking: InspectionBooking,
    reason: str,
    slot_id: Any = None,
    place_id: Any = None,
    on: date | None = None,
    start: time | None = None,
    end: time | None = None,
) -> InspectionBooking:
    """Police move a booking to another slot or time; the citizen is told."""
    with transaction.atomic():
        locked = _lock(booking)
        if locked.status not in OPEN_STATUSES:
            raise BusinessRuleError.from_code("BOOKING_STATE")
        old = {"scheduled_on": str(locked.scheduled_on), "start_time": str(locked.start_time)}
        _target(
            locked,
            slot_id=slot_id,
            place_id=place_id,
            on=on,
            start=start,
            end=end,
            require_proposed=False,
        )
        locked.reschedule_count += 1
        locked.reason = reason[:300]
        _set_confirmed(locked, actor)
        _audit(
            actor,
            AuditAction.UPDATE,
            "booking",
            locked,
            before=old,
            after={
                "scheduled_on": str(locked.scheduled_on),
                "start_time": str(locked.start_time),
                "reason": bool(reason),
            },
        )
        app = Application.objects.select_for_update().get(pk=locked.application_id)
        engine.confirm_booking(app=app, actor=actor)
        _emit("booking.rescheduled", locked, actor)
    return locked


def cancel(*, actor: Any, booking: InspectionBooking, reason: str = "") -> InspectionBooking:
    with transaction.atomic():
        locked = _lock(booking)
        if locked.status not in OPEN_STATUSES:
            raise BusinessRuleError.from_code("BOOKING_STATE")
        before = locked.status
        locked.status = BookingStatus.CANCELLED
        locked.reason = reason[:300]
        locked.stamp(actor)
        locked.save()
        _audit(
            actor,
            AuditAction.UPDATE,
            "booking",
            locked,
            before={"status": before},
            after={"status": BookingStatus.CANCELLED, "reason": bool(reason)},
        )
        _emit("booking.cancelled", locked, actor)
    return locked


def mark_no_show(*, actor: Any, booking: InspectionBooking) -> InspectionBooking:
    """The vehicle did not come at the confirmed time. The citizen books again."""
    with transaction.atomic():
        locked = _lock(booking)
        if locked.status != BookingStatus.CONFIRMED or locked.scheduled_on is None:
            raise BusinessRuleError.from_code("BOOKING_STATE")
        starts: datetime = selectors.when(locked.scheduled_on, locked.start_time)  # type: ignore[arg-type]
        if starts > timezone.now() and not demo.any_inspection_date():
            raise BusinessRuleError.from_code("BOOKING_STATE")
        locked.status = BookingStatus.NO_SHOW
        locked.stamp(actor)
        locked.save()
        _audit(
            actor,
            AuditAction.UPDATE,
            "booking",
            locked,
            before={"status": BookingStatus.CONFIRMED},
            after={"status": BookingStatus.NO_SHOW},
        )
        _emit("booking.no_show", locked, actor)
    return locked


def mark_inspected(*, actor: Any, application_id: Any) -> None:
    """The inspection of the application started: its confirmed booking is DONE (W6.2)."""
    with transaction.atomic():
        for locked in InspectionBooking.objects.select_for_update().filter(
            application_id=application_id, status=BookingStatus.CONFIRMED
        ):
            locked.status = BookingStatus.DONE
            locked.stamp(actor)
            locked.save()
            _audit(
                actor,
                AuditAction.UPDATE,
                "booking",
                locked,
                before={"status": BookingStatus.CONFIRMED},
                after={"status": BookingStatus.DONE},
            )


def claim(*, actor: Any, booking: InspectionBooking) -> InspectionBooking:
    """An officer takes a booking from the shared queue."""
    with transaction.atomic():
        locked = _lock(booking)
        if locked.status not in OPEN_STATUSES or locked.assigned_to_id not in (None, actor.pk):
            raise BusinessRuleError.from_code("BOOKING_STATE")
        locked.assigned_to = actor
        locked.stamp(actor)
        locked.save()
        _audit(actor, AuditAction.UPDATE, "booking", locked, after={"assigned_to": str(actor.pk)})
    return locked


def _emit(code: str, booking: InspectionBooking, actor: Any) -> None:
    events.emit(
        code,
        payload={
            "booking_id": booking.pk,
            "application_id": booking.application_id,
            "division_id": booking.division_id,
            "assigned_to_id": booking.assigned_to_id,
        },
        actor=actor,
    )
