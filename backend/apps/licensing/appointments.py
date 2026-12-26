"""Appointments (X3.3): DSCC places and time slots, and the exams and visits of licence
applications.

A slot's ``booked`` counter changes only under the slot's row lock, and a database constraint keeps
it within the capacity, so a slot cannot be overbooked. Lock order: application → appointment →
slots (two slots in primary-key order). Every change adds a history row and an audit row;
``appointment.scheduled`` / ``.changed`` / ``.cancelled`` tell the applicant and the officers.

An appointment moves the application's state in one place only (X5.2): while the post-visit
committee stage is open, a booked factory visit shows VISIT_SCHEDULED. The other module chains
(X6, X7) decide what their exams and visits mean for them.
"""

from collections.abc import Callable, Iterable
from datetime import date, time, timedelta
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, calendar, demo, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.workflow.enums import (
    LICENCE_TYPES,
    ApplicationState,
    StepStatus,
)
from apps.workflow.models import Application

from .enums import (
    PURPOSES_OF_KIND,
    SLOT_ONLY_PURPOSES,
    AppointmentAction,
    AppointmentPurpose,
    AppointmentStatus,
    is_open_for_work,
)
from .models import Appointment, AppointmentChange, AppointmentPlace, AppointmentSlot

# the committee stages a factory visit prepares (``ROUND_OF_STEP``)
VISIT_STEPS = ("COMMITTEE_POST_VISIT", "COMMITTEE_MODEL")
PLACE_FIELDS = ("name_bn", "name_en", "address_bn", "address_en", "ward", "purposes", "is_active")
# a request-size guard of one bulk publish, not a rule of the city
MAX_BULK_SLOTS = 500
MAX_BULK_DAYS = 366


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _conflict(code: str) -> BusinessRuleError:
    return ConflictError.from_code(code)


# ------------------------------------------------------------------ places and slots


def _check_place(obj: AppointmentPlace) -> None:
    purposes = list(dict.fromkeys(obj.purposes or []))
    if (
        not obj.name_bn.strip()
        or not obj.name_en.strip()
        or not purposes
        or any(p not in AppointmentPurpose.values for p in purposes)
    ):
        raise _err("PLACE_INVALID")
    obj.purposes = purposes


@transaction.atomic
def save_place(
    *, actor: Any, place: AppointmentPlace | None = None, request: Any = None, **fields: Any
) -> AppointmentPlace:
    """Create a place, or change one (``is_active=False`` retires it; slots stay as history)."""
    unknown = set(fields) - set(PLACE_FIELDS)
    if unknown:
        raise TypeError(f"unknown place fields: {sorted(unknown)}")
    if place is None:
        obj, before, action = AppointmentPlace(), None, AuditAction.CREATE
    else:
        obj = AppointmentPlace.objects.select_for_update().get(pk=place.pk)
        before, action = audit.snapshot(obj, PLACE_FIELDS), AuditAction.UPDATE
    for name, value in fields.items():
        setattr(obj, name, value)
    _check_place(obj)
    obj.stamp(actor)
    obj.save()
    audit.record(
        actor=actor,
        action=action,
        entity="licensing.appointment_place",
        entity_id=obj.pk,
        before=before,
        after=audit.snapshot(obj, PLACE_FIELDS),
        request=request,
    )
    return obj


def publish_slots(
    *,
    actor: Any,
    place: AppointmentPlace,
    date_from: date,
    date_to: date,
    weekdays: Iterable[int],
    times: Iterable[tuple[time, time]],
    capacity: int,
    skip_holidays: bool = True,
    request: Any = None,
) -> list[AppointmentSlot]:
    """One slot per chosen weekday (Monday 0 … Sunday 6) and time between the two dates. Holidays
    of the working-day calendar are left out unless ``skip_holidays`` is off. A slot that already
    exists is left as it is."""
    days_wanted = {int(d) for d in weekdays}
    hours = sorted(set(times))
    today = timezone.localdate()
    invalid = (
        not days_wanted
        or not days_wanted <= set(range(7))
        or not hours
        or any(end <= start for start, end in hours)
        or capacity < 1
        or (date_from < today and not demo.any_inspection_date())
        or date_to < date_from
        or (date_to - date_from).days >= MAX_BULK_DAYS
    )
    if invalid:
        raise _err("SLOT_RANGE_INVALID", max=MAX_BULK_SLOTS)
    if not place.is_active:
        raise _err("SLOT_CLOSED")
    dates = [
        day
        for offset in range((date_to - date_from).days + 1)
        if (day := date_from + timedelta(days=offset)).weekday() in days_wanted
        and not (skip_holidays and calendar.exceptions_for_year(day.year).get(day) is False)
    ]
    if len(dates) * len(hours) > MAX_BULK_SLOTS:
        raise _err("SLOT_RANGE_INVALID", max=MAX_BULK_SLOTS)
    created: list[AppointmentSlot] = []
    with transaction.atomic():
        for day in dates:
            for start, end in hours:
                try:
                    with transaction.atomic():  # a savepoint: two publishers is not an error
                        slot, made = AppointmentSlot.objects.get_or_create(
                            place=place,
                            date=day,
                            start_time=start,
                            defaults={"end_time": end, "capacity": capacity},
                        )
                except IntegrityError:
                    continue
                if made:
                    slot.stamp(actor)
                    slot.save()
                    created.append(slot)
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="licensing.appointment_slot",
            entity_id=place.pk,
            after={
                "place": str(place.pk),
                "from": str(date_from),
                "to": str(date_to),
                "weekdays": sorted(days_wanted),
                "times": [f"{s:%H:%M}-{e:%H:%M}" for s, e in hours],
                "capacity": capacity,
                "created": len(created),
            },
            request=request,
        )
    return created


@transaction.atomic
def close_slot(*, actor: Any, slot: AppointmentSlot, request: Any = None) -> AppointmentSlot:
    """Stop new appointments on a slot. A slot with scheduled appointments must be emptied first."""
    locked = AppointmentSlot.objects.select_for_update().get(pk=slot.pk)
    if locked.appointments.filter(status=AppointmentStatus.SCHEDULED).exists():
        raise _err("SLOT_HAS_BOOKINGS")
    locked.is_open = False
    locked.stamp(actor)
    locked.save(update_fields=["is_open", "updated_at", "updated_by"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="licensing.appointment_slot",
        entity_id=locked.pk,
        after={"is_open": False},
        request=request,
    )
    return locked


@transaction.atomic
def reopen_slot(*, actor: Any, slot: AppointmentSlot, request: Any = None) -> AppointmentSlot:
    """Take appointments again on a slot that was closed (a time cannot be published twice)."""
    locked = AppointmentSlot.objects.select_for_update().get(pk=slot.pk)
    if locked.is_open:
        return locked
    locked.is_open = True
    locked.stamp(actor)
    locked.save(update_fields=["is_open", "updated_at", "updated_by"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="licensing.appointment_slot",
        entity_id=locked.pk,
        before={"is_open": False},
        after={"is_open": True},
        request=request,
    )
    return locked


# ------------------------------------------------------------------ who and what


def licence_kind_of(app: Application) -> str:
    """The licence kind an application is about (a renewal: the kind of the licence)."""
    return str(((app.form_data or {}).get("licence") or {}).get("kind") or "")


# X7.2: an application may need **more than one** licence kind, and which ones it needs can
# depend on what the applicant asked for (a garage and/or a charging point). A module registers
# its own resolver here and the engine asks the module; an application with no resolver keeps the
# one kind of ``form_data["licence"]["kind"]``.
_Purposes = Callable[[Application], tuple[str, ...]]
_purposes: dict[str, _Purposes] = {}


def register_purposes(application_type: str, purposes: _Purposes) -> None:
    """A module says which appointment purposes its application needs. The callback gets the
    application and answers with the purposes, in order."""
    _purposes[str(application_type)] = purposes


def purposes_for(app: Application) -> tuple[str, ...]:
    """The appointment purposes this application may be given: the module's own answer when it
    registered one, else the purposes of its licence kind."""
    rule = _purposes.get(str(app.type))
    if rule is not None:
        return tuple(p for p in rule(app) if p)
    return PURPOSES_OF_KIND.get(licence_kind_of(app), ())


def _open_application(application: Application) -> Application:
    app = Application.objects.select_for_update().get(pk=application.pk)
    if app.type not in LICENCE_TYPES or not is_open_for_work(app):
        raise _err("APPOINTMENT_APPLICATION_NOT_OPEN")
    return app


def assignable_officers() -> list[Any]:
    """Staff who may be put on an appointment: holders of ``page.appointments`` today (DSCC,
    Police and, from X3.4, Committee users)."""
    from apps.iam.models import Role, organisation_kind_of
    from apps.workflow import engine

    from .selectors import is_staff_side

    seen: dict[Any, Any] = {}
    roles = Role.objects.filter(
        is_active=True, role_permissions__permission__code="page.appointments"
    )
    for role in roles.distinct():
        for assignment in engine.role_assignments(role):
            user = assignment.user
            if is_staff_side(user) or organisation_kind_of(user) == "COMMITTEE":
                seen.setdefault(assignment.user_id, assignment.user)
    return sorted(seen.values(), key=lambda u: (u.full_name_en or u.email).lower())


def officer_options() -> list[dict[str, Any]]:
    """The same people with their roles: two officers may have the same name."""
    from apps.workflow import engine

    users = assignable_officers()
    roles: dict[Any, dict[str, Any]] = {}
    for row in engine.role_assignments():
        roles.setdefault(row.user_id, {})[str(row.role_id)] = row.role
    return [
        {
            "id": str(u.pk),
            "name": u.shown_name or u.email,
            "role_bn": ", ".join(r.name_bn for r in roles.get(u.pk, {}).values()),
            "role_en": ", ".join(r.name_en for r in roles.get(u.pk, {}).values()),
        }
        for u in users
    ]


def _officers(ids: Iterable[Any]) -> list[Any]:
    wanted = list(dict.fromkeys(str(i) for i in ids))
    if not wanted:
        return []
    by_id = {str(u.pk): u for u in assignable_officers()}
    if any(i not in by_id for i in wanted):
        raise _err("APPOINTMENT_OFFICER_INVALID")
    return [by_id[i] for i in wanted]


# ------------------------------------------------------------------ booking the time


def _take(slot_id: Any, purpose: str) -> AppointmentSlot:
    """Lock the slot, check it can take one more, and count it."""
    slot = (
        AppointmentSlot.objects.select_for_update(of=("self",))
        .select_related("place")
        .filter(pk=slot_id)
        .first()
    )
    if slot is None or not slot.is_open or not slot.place.is_active:
        raise _err("SLOT_CLOSED")
    if purpose not in slot.place.purposes:
        raise _err("SLOT_OTHER_PURPOSE")
    if _starts_in_past(slot.date, slot.start_time):
        raise _err("SLOT_PAST")
    if slot.booked >= slot.capacity:
        raise _err("SLOT_FULL")
    slot.booked += 1
    slot.save(update_fields=["booked", "updated_at"])
    return slot


def _release(slot_id: Any) -> None:
    """Give a place on a slot back (the caller's transaction holds the appointment)."""
    if slot_id is None:
        return
    slot = AppointmentSlot.objects.select_for_update().get(pk=slot_id)
    if slot.booked > 0:
        slot.booked -= 1
        slot.save(update_fields=["booked", "updated_at"])


def _starts_in_past(day: date, start: time | None) -> bool:
    if demo.any_inspection_date():
        return False
    now = timezone.localtime()
    if day < now.date():
        return True
    return day == now.date() and start is not None and start <= now.time()


def _time_fields(
    *,
    purpose: str,
    slot_id: Any,
    day: date | None,
    start_time: time | None,
    end_time: time | None,
    place: AppointmentPlace | None,
    location: str,
) -> dict[str, Any]:
    """The when and where of an appointment, from a slot (taken here) or a free date."""
    if slot_id is not None and day is not None:
        raise _err("APPOINTMENT_TIME_REQUIRED")
    if slot_id is not None:
        slot = _take(slot_id, purpose)
        return {
            "slot": slot,
            "place": slot.place,
            "date": slot.date,
            "start_time": slot.start_time,
            "end_time": slot.end_time,
            "location": "",
        }
    if purpose in SLOT_ONLY_PURPOSES:
        raise _err("APPOINTMENT_SLOT_REQUIRED")
    if day is None:
        raise _err("APPOINTMENT_TIME_REQUIRED")
    bad_order = start_time is not None and end_time is not None and end_time <= start_time
    now = timezone.localtime()
    past = not demo.any_inspection_date() and (
        day < now.date()
        or (day == now.date() and start_time is not None and start_time < now.time())
    )
    if past or bad_order or (end_time is not None and start_time is None):
        raise _err("APPOINTMENT_DATE_INVALID")
    if place is not None and (not place.is_active or purpose not in place.purposes):
        raise _err("SLOT_OTHER_PURPOSE")
    return {
        "slot": None,
        "place": place,
        "date": day,
        "start_time": start_time,
        "end_time": end_time,
        "location": location.strip()[:255],
    }


# where the application itself says the place is: (section, field)
_ADDRESS_IN_FORM = {
    AppointmentPurpose.SITE_VISIT.value: ("premises", "address"),
    AppointmentPurpose.FACTORY_VISIT.value: ("company", "factory_address"),
}


def _address_of(app: Application, purpose: str) -> str:
    """The address on the form, for a visit whose officer wrote none: the applicant's message
    said "at 11:00, at ." and the officer's list named no place (B-151)."""
    section, field = _ADDRESS_IN_FORM.get(str(purpose), ("", ""))
    sections = (app.form_data or {}).get("sections") or {}
    return str((sections.get(section) or {}).get(field) or "").strip()[:255]


def _when(appt: Appointment) -> dict[str, Any]:
    return {
        "date": str(appt.date),
        "start_time": f"{appt.start_time:%H:%M}" if appt.start_time else None,
        "end_time": f"{appt.end_time:%H:%M}" if appt.end_time else None,
        "slot": str(appt.slot_id) if appt.slot_id else None,
        "place": str(appt.place_id) if appt.place_id else None,
        "location": appt.location,
        "officers": sorted(str(u.pk) for u in appt.officers.all()),
    }


def _log(
    appt: Appointment,
    action: str,
    *,
    actor: Any,
    reason: str = "",
    data: dict[str, Any] | None = None,
) -> None:
    row = AppointmentChange(
        appointment=appt,
        action=action,
        actor=actor if getattr(actor, "pk", None) else None,
        reason=reason[:300],
        data=data or {},
        at=timezone.now(),
    )
    row.stamp(actor if getattr(actor, "pk", None) else None)
    row.save()
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE if action != AppointmentAction.SCHEDULED else AuditAction.CREATE,
        entity="licensing.appointment",
        entity_id=appt.pk,
        after={
            "action": action,
            "application": str(appt.application_id),
            "reason": reason[:300],
            **(data or {}),
        },
    )


def _tell(
    code: str, appt: Appointment, actor: Any, *, only_officers: list[str] | None = None
) -> None:
    """``only_officers``: tell just these officers (newly put on it), not the applicant."""
    payload: dict[str, Any] = {
        "appointment": str(appt.pk),
        "application_id": str(appt.application_id),
    }
    if only_officers is not None:
        payload["only_officers"] = only_officers
    events.emit(code, payload=payload, actor=actor if getattr(actor, "pk", None) else None)


def sync_visit_state(application: Application, *, actor: Any) -> None:
    """While the post-visit committee stage is open: VISIT_SCHEDULED as long as a factory visit
    is booked, UNDER_COMMITTEE_REVIEW otherwise. The caller holds the application row lock."""
    from apps.workflow import transitions

    app = Application.objects.get(pk=application.pk)
    states = (ApplicationState.UNDER_COMMITTEE_REVIEW, ApplicationState.VISIT_SCHEDULED)
    step = app.workflow_steps.filter(code__in=VISIT_STEPS, status=StepStatus.ACTIVE).first()
    if step is None or app.state not in states:
        return
    booked = Appointment.objects.filter(
        application=app,
        purpose=AppointmentPurpose.FACTORY_VISIT,
        status=AppointmentStatus.SCHEDULED,
    ).exists()
    wanted = states[1] if booked else states[0]
    if app.state != wanted:
        transitions.set_state(
            app, wanted, actor=actor if getattr(actor, "pk", None) else None, step=step
        )
        application.state = app.state


@transaction.atomic
def schedule(
    *,
    actor: Any,
    application: Application,
    purpose: str,
    slot_id: Any = None,
    day: date | None = None,
    start_time: time | None = None,
    end_time: time | None = None,
    place: AppointmentPlace | None = None,
    location: str = "",
    officer_ids: Iterable[Any] = (),
    note: str = "",
) -> Appointment:
    """Set an exam or a visit for an application under review."""
    app = _open_application(application)
    if purpose not in purposes_for(app):
        raise _err("APPOINTMENT_PURPOSE_INVALID")
    if Appointment.objects.filter(
        application=app, purpose=purpose, status=AppointmentStatus.SCHEDULED
    ).exists():
        raise _conflict("APPOINTMENT_EXISTS")
    officers = _officers(officer_ids)
    fields = _time_fields(
        purpose=purpose,
        slot_id=slot_id,
        day=day,
        start_time=start_time,
        end_time=end_time,
        place=place,
        location=location,
    )
    if fields["place"] is None and not fields["location"]:
        fields["location"] = _address_of(app, purpose)
    appt = Appointment(application=app, purpose=purpose, note=note.strip()[:300], **fields)
    appt.stamp(actor)
    appt.save()
    appt.officers.set(officers)
    _log(
        appt, AppointmentAction.SCHEDULED, actor=actor, data={"to": _when(appt), "note": appt.note}
    )
    _tell("appointment.scheduled", appt, actor)
    sync_visit_state(app, actor=actor)
    return appt


def _locked_scheduled(appointment: Appointment) -> Appointment:
    """Lock the application, then the appointment, which must still be scheduled."""
    Application.objects.select_for_update().get(pk=appointment.application_id)
    appt = Appointment.objects.select_for_update().get(pk=appointment.pk)
    if appt.status != AppointmentStatus.SCHEDULED:
        raise _conflict("APPOINTMENT_NOT_OPEN")
    return appt


@transaction.atomic
def reschedule(
    *,
    actor: Any,
    appointment: Appointment,
    slot_id: Any = None,
    day: date | None = None,
    start_time: time | None = None,
    end_time: time | None = None,
    place: AppointmentPlace | None = None,
    location: str = "",
    officer_ids: Iterable[Any] | None = None,
    reason: str = "",
) -> Appointment:
    """Move a scheduled appointment (and, if given, change its officers). With neither a slot nor
    a date the time stays. The old slot's place is given back; the history keeps both times."""
    _open_application(appointment.application)
    appt = _locked_scheduled(appointment)
    before = _when(appt)
    old_slot = appt.slot_id
    officers = None if officer_ids is None else _officers(officer_ids)
    if slot_id is None and day is None and (place is not None or location.strip()):
        raise _err("APPOINTMENT_TIME_REQUIRED")  # a new place needs its time too
    same_time = (slot_id is None and day is None) or (
        slot_id is not None and old_slot is not None and str(slot_id) == str(old_slot)
    )
    if not same_time:
        # lock both slots in one order so that two moves can never wait on each other
        ids = sorted(str(i) for i in (old_slot, slot_id) if i)
        list(AppointmentSlot.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
        _release(old_slot)
        if old_slot is None and slot_id is None:
            # a visit of the officer's own date moved to another: what the form leaves empty stays
            if place is None and not location.strip():
                place, location = appt.place, appt.location
            if start_time is None and end_time is None:
                start_time, end_time = appt.start_time, appt.end_time
            elif end_time is None and start_time == appt.start_time:
                end_time = appt.end_time
        for name, value in _time_fields(
            purpose=appt.purpose,
            slot_id=slot_id,
            day=day,
            start_time=start_time,
            end_time=end_time,
            place=place,
            location=location,
        ).items():
            setattr(appt, name, value)
    appt.reschedule_count += 1
    appt.stamp(actor)
    appt.save()
    if officers is not None:
        appt.officers.set(officers)
    after = _when(appt)
    _log(
        appt,
        AppointmentAction.RESCHEDULED,
        actor=actor,
        reason=reason.strip(),
        data={"from": before, "to": after},
    )
    keys = ("date", "start_time", "end_time", "place", "location")
    if any(before[k] != after[k] for k in keys):
        _tell("appointment.changed", appt, actor)
    else:
        added = sorted(set(after["officers"]) - set(before["officers"]))
        if added:
            _tell("appointment.scheduled", appt, actor, only_officers=added)
    return appt


def drop_officer(user: Any, application_ids: Any, *, actor: Any, reason: str) -> int:
    """Take a user off the scheduled appointments of these applications (their committee seat
    ended, X3.4); history and audit keep it. The caller's transaction."""
    rows = Appointment.objects.select_for_update().filter(
        application_id__in=application_ids, status=AppointmentStatus.SCHEDULED
    )
    dropped = 0
    for appt in rows:
        if not appt.officers.filter(pk=user.pk).exists():
            continue
        before = _when(appt)
        appt.officers.remove(user)
        _log(
            appt,
            AppointmentAction.RESCHEDULED,
            actor=actor,
            reason=reason,
            data={"from": before, "to": _when(appt)},
        )
        dropped += 1
    return dropped


def _end(appt: Appointment, status: str, *, actor: Any, reason: str) -> Appointment:
    appt.status = status
    if status == AppointmentStatus.CANCELLED:
        appt.reason = reason[:300]
        _release(appt.slot_id)
    appt.stamp(actor if getattr(actor, "pk", None) else None)
    appt.save()
    _log(appt, AppointmentAction(status), actor=actor, reason=reason)
    sync_visit_state(appt.application, actor=actor)
    return appt


@transaction.atomic
def cancel(*, actor: Any, appointment: Appointment, reason: str) -> Appointment:
    """Cancel a scheduled appointment (a reason is required); the slot place is given back."""
    if not reason.strip():
        raise _err("REASON_REQUIRED")
    appt = _locked_scheduled(appointment)
    _end(appt, AppointmentStatus.CANCELLED, actor=actor, reason=reason.strip())
    _tell("appointment.cancelled", appt, actor)
    return appt


@transaction.atomic
def record_outcome(*, actor: Any, appointment: Appointment, status: str) -> Appointment:
    """Mark a scheduled appointment DONE or MISSED, from its day onwards."""
    if status not in (AppointmentStatus.DONE, AppointmentStatus.MISSED):
        raise _err("validation")
    appt = _locked_scheduled(appointment)
    if appt.date > timezone.localdate() and not demo.any_inspection_date():
        raise _err("APPOINTMENT_TOO_EARLY")
    if status == AppointmentStatus.DONE and appt.purpose == AppointmentPurpose.FACTORY_VISIT:
        from . import committees  # it imports this module

        committees.require_documents_approved(appt.application)
    return _end(appt, status, actor=actor, reason="")


def cancel_for_application(app: Application, state: str, actor: Any) -> None:
    """The application ended refused: its scheduled appointments are cancelled and their slot
    places given back (``workflow.transitions`` end hook; the application row is locked)."""
    for appt in Appointment.objects.select_for_update().filter(
        application=app, status=AppointmentStatus.SCHEDULED
    ):
        _end(appt, AppointmentStatus.CANCELLED, actor=actor, reason=f"APPLICATION_{state}")
        _tell("appointment.cancelled", appt, actor)
