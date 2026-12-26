"""The driving exam: scheduling, the attempt and the retake rules (X6.2, REVISION_X §8.3 steps 5
and 6).

The exam runs on the X3.3 engine: the exam centre is an ``licensing.AppointmentPlace``, the time
is an ``AppointmentSlot`` taken under a row lock, the marks are a ``ChecklistRun`` of the seeded
``DL_EXAM`` template (three parts — written, oral and practical — each of which must reach
``DL_EXAM_PASS_PERCENT``). Nothing of that is rebuilt here.

What this module owns is the part the X3.3 engine has no word for: **the attempt**. A
``DrivingExamAttempt`` is the record of one sitting, and the rules read it:

* the applicant may sit the exam only while the learner permit is valid;
* after a failure the next attempt waits ``DL_RETAKE_WAIT_DAYS`` days;
* at most ``DL_MAX_ATTEMPTS`` attempts in all; beyond that the application is rejected
  (the learner permit stays valid — ADR-X53);
* an absence counts as an attempt when ``DL_MISSED_COUNTS_AS_ATTEMPT`` is on.

The chain's shape is the human's decision of 2026-12-04 (ADR-X53): the exam comes **after** the
learner permit is issued, so the permit is valid during the exam and a retake costs nothing.
"""

import logging
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import settings_store
from apps.core.audit import AuditAction
from apps.core.audit import record as audit_record
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.licensing.enums import AppointmentPurpose, AppointmentStatus, ChecklistKind

from . import enums
from .models import DrivingExamAttempt

logger = logging.getLogger(__name__)

# the settings the rules read (never hard-coded, AGENTS.md rule 21)
RETAKE_WAIT_SETTING = "DL_RETAKE_WAIT_DAYS"
MAX_ATTEMPTS_SETTING = "DL_MAX_ATTEMPTS"
MISSED_COUNTS_SETTING = "DL_MISSED_COUNTS_AS_ATTEMPT"
PASS_PERCENT_SETTING = "DL_EXAM_PASS_PERCENT"  # noqa: S105

# the appointment purpose and the checklist kind of the exam
PURPOSE = AppointmentPurpose.DL_EXAM
CHECKLIST = ChecklistKind.DL_EXAM


# ------------------------------------------------------------------ the settings


def retake_wait_days() -> int:
    """How many days the applicant waits before the next attempt."""
    return int(settings_store.get_value(RETAKE_WAIT_SETTING) or 0)


def max_attempts() -> int:
    """How many attempts the applicant may sit in all."""
    return max(1, int(settings_store.get_value(MAX_ATTEMPTS_SETTING) or 1))


def missed_counts_as_attempt() -> bool:
    """Whether an absence counts as an attempt."""
    return bool(settings_store.get_value(MISSED_COUNTS_SETTING))


def pass_percent() -> int:
    """The pass mark of each part, in percent."""
    return int(settings_store.get_value(PASS_PERCENT_SETTING) or 0)


# ------------------------------------------------------------------ reading the attempts


def attempts_of(app: Any) -> list[DrivingExamAttempt]:
    """Every attempt of an application, oldest first."""
    return list(
        DrivingExamAttempt.objects.filter(application=app)
        .order_by("attempt_no")
        .select_related("run")
    )


def attempts_made(app: Any) -> int:
    """How many attempts the applicant has sat (an absence counts when the setting says so)."""
    rows = attempts_of(app)
    if missed_counts_as_attempt():
        return len(rows)
    return len([row for row in rows if row.outcome != enums.ExamOutcome.ABSENT])


def last_attempt(app: Any) -> DrivingExamAttempt | None:
    """The latest attempt of an application, if it has one."""
    return attempts_of(app)[-1] if attempts_of(app) else None


def next_attempt_no(app: Any) -> int:
    """The number the next attempt carries.

    The **highest** number already used plus one, never the number of attempts made: an absence
    that does not count as an attempt still took its number, so the two could collide and the
    unique constraint raised an ``IntegrityError`` instead of a clean refusal (X6.2 audit).
    """
    rows = attempts_of(app)
    return max((row.attempt_no for row in rows), default=0) + 1


def permit_of(app: Any) -> Any:
    """The learner permit of an application, when it has one."""
    from apps.licensing.models import Licence

    return Licence.objects.filter(source_application=app, kind=enums.KIND).first()


def permit_valid_on(app: Any, on: date | None = None) -> bool:
    """Whether the learner permit is valid on the day (the exam is only while it is)."""
    permit = permit_of(app)
    if permit is None:
        return False
    day = on or timezone.localdate()
    if permit.valid_from and permit.valid_from > day:
        return False
    return not (permit.valid_until and permit.valid_until < day)


def retake_available_on(app: Any, on: date | None = None) -> date | None:
    """The first day the applicant may sit the exam again, or ``None`` when they may sit now.

    ``None`` means "no wait" — either there is no attempt yet, or the last one passed.
    """
    last = last_attempt(app)
    if last is None or last.outcome == enums.ExamOutcome.PASS:
        return None
    wait = retake_wait_days()
    if wait <= 0:
        return None
    base = last.exam_date or last.created_at.date()
    return base + timedelta(days=wait)


# ------------------------------------------------------------------ the eligibility


def already_passed(app: Any) -> bool:
    """Whether the applicant has already passed the exam (they need no second attempt)."""
    return any(row.outcome == enums.ExamOutcome.PASS for row in attempts_of(app))


def assert_can_attempt(app: Any, on: date | None = None) -> None:
    """The rules that must hold before an exam is taken. Every refusal is neutral to the citizen.

    * the application must have a learner permit, and it must still be valid;
    * the applicant must not have passed already (a pass ends the exam);
    * the attempts must not be used up;
    * the wait after a failure must be over.
    """
    day = on or timezone.localdate()
    if permit_of(app) is None:
        raise BusinessRuleError.from_code("DL_EXAM_NOT_ELIGIBLE")
    if not permit_valid_on(app, day):
        raise BusinessRuleError.from_code("DL_EXAM_PERMIT_EXPIRED")
    if already_passed(app):
        # the exam is over: a second attempt could un-pass the applicant (X6.2 audit)
        raise BusinessRuleError.from_code("DL_EXAM_ALREADY_PASSED")
    if attempts_made(app) >= max_attempts():
        raise BusinessRuleError.from_code("DL_EXAM_ATTEMPTS_EXHAUSTED", max_attempts=max_attempts())
    ready = retake_available_on(app, day)
    if ready is not None and ready > day:
        raise BusinessRuleError.from_code("DL_EXAM_WAIT_NOT_OVER", wait_days=(ready - day).days)


def attempts_left(app: Any) -> int:
    """How many attempts the applicant has left."""
    return max(0, max_attempts() - attempts_made(app))


def can_attempt(app: Any, on: date | None = None) -> bool:
    """Whether the applicant may sit the exam now."""
    try:
        assert_can_attempt(app, on)
    except BusinessRuleError, ConflictError:
        return False
    return True


# ------------------------------------------------------------------ the appointment


def waiting_sheet(app: Any) -> Any:
    """The oldest signed score sheet whose result is not recorded yet, else None.

    The marks are final once signed. Without this an examiner could leave a failed sheet
    unrecorded and cancel the exam, write an absence or fill in a second, better sheet: the
    failed sitting never counted (B-153)."""
    from apps.licensing.enums import ChecklistRunStatus
    from apps.licensing.models import ChecklistRun

    recorded = DrivingExamAttempt.objects.filter(application=app, run__isnull=False)
    return (
        ChecklistRun.objects.filter(
            application=app, template__kind=CHECKLIST, status=ChecklistRunStatus.SIGNED
        )
        .exclude(pk__in=recorded.values("run_id"))
        .order_by("signed_at", "created_at")
        .first()
    )


def _assert_no_waiting_sheet(app: Any) -> None:
    if waiting_sheet(app) is not None:
        raise ConflictError.from_code("DL_EXAM_SHEET_WAITS")


def booked_appointment(app: Any) -> Any:
    """The exam appointment of an application, when one is booked."""
    from apps.licensing.models import Appointment

    return (
        Appointment.objects.filter(
            application=app, purpose=PURPOSE, status=AppointmentStatus.SCHEDULED
        )
        .order_by("-date", "-created_at")
        .first()
    )


def book(
    *,
    actor: Any,
    app: Any,
    slot_id: Any,
    officer_ids: tuple[Any, ...] = (),
    note: str = "",
    request: Any = None,
) -> Any:
    """Book the exam at an exam-centre slot.

    The slot is taken under a row lock by the X3.3 engine (``appointments.schedule``), so two
    officers booking the last place cannot both get it. The applicant is notified on every channel
    by the engine's own ``appointment.scheduled`` event.
    """
    from apps.licensing import appointments
    from apps.licensing.models import AppointmentSlot

    assert_can_attempt(app)
    slot = AppointmentSlot.objects.filter(pk=slot_id).first()
    if slot is not None and not permit_valid_on(app, slot.date):
        raise BusinessRuleError.from_code("DL_EXAM_PERMIT_ENDS_BEFORE")
    appointment = appointments.schedule(
        actor=actor,
        application=app,
        purpose=PURPOSE,
        slot_id=slot_id,
        officer_ids=officer_ids,
        note=note,
    )
    sync_state(app, actor=actor)
    audit_record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="driving.exam_attempt",
        entity_id=appointment.pk,
        after={
            "application_id": str(app.pk),
            "purpose": PURPOSE,
            "slot_id": str(slot_id),
            "date": appointment.date.isoformat() if appointment.date else "",
        },
        request=request,
    )
    return appointment


def cancel_booking(*, actor: Any, app: Any, reason: str, request: Any = None) -> Any:
    """Cancel the booked exam; the slot's place is given back."""
    from apps.licensing import appointments

    appointment = booked_appointment(app)
    if appointment is None:
        raise ConflictError.from_code("DL_EXAM_NOT_BOOKED")
    _assert_no_waiting_sheet(app)
    cancelled = appointments.cancel(actor=actor, appointment=appointment, reason=reason)
    sync_state(app, actor=actor)
    audit_record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="driving.exam_attempt",
        entity_id=cancelled.pk,
        after={"application_id": str(app.pk), "cancelled": True, "reason": reason},
        request=request,
    )
    return cancelled


# ------------------------------------------------------------------ the attempt


def _parts_of(run: Any) -> list[dict[str, Any]]:
    """The parts of a signed score sheet: the code, the marks and whether the part passed."""
    sections = (run.summary or {}).get("sections") or []
    return [
        {
            "code": section.get("code", ""),
            "points": str(section.get("points", "")),
            "max_points": str(section.get("max_points", "")),
            "percent": str(section.get("percent", "")),
            "pass_mark": str(section.get("pass_mark", "")),
            "passed": bool(section.get("passed")),
        }
        for section in sections
    ]


def _pass_mark_of(run: Any) -> str:
    """The pass mark the score sheet was signed against.

    The signed run keeps the mark that was in force when it was signed (X3.3 freezes the result),
    so a change of the setting afterwards never rewrites a result. The parts' own marks are the
    ones that decide the exam; the overall mark is kept beside them for the record.
    """
    summary = run.summary or {}
    parts = _parts_of(run)
    marks = {part["pass_mark"] for part in parts if part["pass_mark"]}
    if len(marks) == 1:
        return marks.pop()
    return str(summary.get("pass_mark") or pass_percent())


@transaction.atomic
def record_attempt(
    *,
    actor: Any,
    app: Any,
    run: Any,
    exam_date: date | None = None,
    request: Any = None,
) -> DrivingExamAttempt:
    """Record the result of an exam: the signed score sheet becomes the application's attempt.

    The applicant may sit the exam only while the permit is valid, only within the attempt cap
    and only after the wait. The attempt is written once: a run that was already recorded cannot
    be recorded again.
    """
    from apps.licensing.enums import ChecklistResult, ChecklistRunStatus

    # the application row first (the lock order of the appointment engine): two score sheets
    # posted at once must not both pass the cap and take the same attempt number (XR-2)
    _lock_application(app)
    locked = (
        DrivingExamAttempt.objects.select_for_update()
        .filter(run=run)
        .order_by("attempt_no")
        .first()
    )
    if locked is not None:
        raise ConflictError.from_code("DL_EXAM_ALREADY_RECORDED")
    assert_can_attempt(app)
    day = _exam_day(app, exam_date)
    if run.application_id != app.pk:
        raise BusinessRuleError.from_code("DL_EXAM_NOT_ELIGIBLE")
    if run.status != ChecklistRunStatus.SIGNED:
        raise BusinessRuleError.from_code("CHECKLIST_INCOMPLETE")
    if run.template.kind != CHECKLIST:
        raise BusinessRuleError.from_code("CHECKLIST_KIND_INVALID")
    first = waiting_sheet(app)
    if first is not None and first.pk != run.pk:
        raise ConflictError.from_code("DL_EXAM_SHEET_WAITS")
    # the booking the sitting was held at: the score sheet's own, or the one booked for that day
    appointment = run.appointment
    if appointment is None:
        booked = booked_appointment(app)
        appointment = booked if booked is not None and booked.date <= day else None
    if appointment is not None and (
        appointment.application_id != app.pk or appointment.purpose != PURPOSE
    ):
        raise BusinessRuleError.from_code("DL_EXAM_NOT_ELIGIBLE")

    outcome = (
        enums.ExamOutcome.PASS if run.result == ChecklistResult.PASS else enums.ExamOutcome.FAIL
    )
    attempt = DrivingExamAttempt(
        application=app,
        appointment=appointment,
        run=run,
        attempt_no=next_attempt_no(app),
        outcome=outcome,
        exam_date=day,
        examiner=actor,
        signed_at=run.signed_at or timezone.now(),
        details={
            "pass_percent": _pass_mark_of(run),
            "parts": _parts_of(run),
            "total_percent": str(run.percent or ""),
        },
    )
    attempt.stamp(actor)
    attempt.save()
    _close_booking(appointment, actor=actor)
    _drop_later_booking(app, actor=actor)
    audit_record(
        actor=actor,
        action=AuditAction.SUBMIT,
        entity="driving.exam_attempt",
        entity_id=attempt.pk,
        after={
            "application_id": str(app.pk),
            "attempt_no": attempt.attempt_no,
            "outcome": attempt.outcome,
            "exam_date": day.isoformat(),
        },
        request=request,
    )
    _after_attempt(app, actor=actor, attempt=attempt)
    return attempt


@transaction.atomic
def record_absence(
    *, actor: Any, app: Any, appointment: Any, exam_date: date | None = None, request: Any = None
) -> DrivingExamAttempt | None:
    """Record that the applicant did not come to the exam.

    The appointment is marked MISSED by the X3.3 engine. When ``DL_MISSED_COUNTS_AS_ATTEMPT`` is
    off, an absence is not an attempt: nothing is written and the applicant may book again at
    once. When it is on, the absence is the next attempt and it counts towards the cap.

    An absence that **is** an attempt obeys the same rules as a sitting one: the wait, the cap
    and the permit's validity. It did not, so an examiner could record an absence past the cap
    and the attempt number went beyond it (X6.2 audit).
    """
    from apps.licensing import appointments

    _lock_application(app)
    _assert_no_waiting_sheet(app)
    if not missed_counts_as_attempt():
        appointments.record_outcome(
            actor=actor, appointment=appointment, status=AppointmentStatus.MISSED
        )
        sync_state(app, actor=actor)
        return None

    assert_can_attempt(app)
    day = _exam_day(app, exam_date or appointment.date)
    attempt = DrivingExamAttempt(
        application=app,
        appointment=appointment,
        attempt_no=next_attempt_no(app),
        outcome=enums.ExamOutcome.ABSENT,
        exam_date=day,
        examiner=actor,
        details={"pass_percent": str(pass_percent())},
    )
    attempt.stamp(actor)
    attempt.save()
    appointments.record_outcome(
        actor=actor, appointment=appointment, status=AppointmentStatus.MISSED
    )
    audit_record(
        actor=actor,
        action=AuditAction.SUBMIT,
        entity="driving.exam_attempt",
        entity_id=attempt.pk,
        after={
            "application_id": str(app.pk),
            "attempt_no": attempt.attempt_no,
            "outcome": enums.ExamOutcome.ABSENT,
            "exam_date": day.isoformat(),
        },
        request=request,
    )
    _after_attempt(app, actor=actor, attempt=attempt)
    return attempt


def _lock_application(app: Any) -> None:
    """Lock the application row (the first lock of every exam write)."""
    from apps.workflow.models import Application

    Application.objects.select_for_update().get(pk=app.pk)


def _exam_day(app: Any, exam_date: date | None) -> date:
    """The day of the sitting: today, or a day the examiner gives that is not in the future and
    not before the learner permit began. The rules (the permit, the wait, the cap) are judged on
    that day, so a late entry can neither shorten the next wait nor slip past the permit (XR-2).
    """
    today = timezone.localdate()
    day = exam_date or today
    permit = permit_of(app)
    if day > today or (permit is not None and permit.valid_from and day < permit.valid_from):
        raise BusinessRuleError.from_code("DL_EXAM_DATE_INVALID")
    if day != today:
        # the rules are judged on the day of the sitting as well as today
        assert_can_attempt(app, day)
    return day


def _close_booking(appointment: Any, *, actor: Any) -> None:
    """The sitting is over: the booking it was held at is DONE, so the retake can be booked.

    It stayed SCHEDULED, and the next booking was refused with ``APPOINTMENT_EXISTS`` (XR-2).
    """
    from apps.licensing import appointments

    if appointment is not None and appointment.status == AppointmentStatus.SCHEDULED:
        appointments.record_outcome(
            actor=actor, appointment=appointment, status=AppointmentStatus.DONE
        )


def _drop_later_booking(app: Any, *, actor: Any) -> None:
    """A result recorded before the booked day: that sitting will not happen, so its place is
    given back. It stayed SCHEDULED, holding the slot after a pass and blocking the retake's
    booking after a fail (B-055).
    """
    from apps.licensing import appointments

    later = booked_appointment(app)
    if later is not None:
        appointments.cancel(actor=actor, appointment=later, reason="EXAM_RECORDED_EARLIER")


def _after_attempt(app: Any, *, actor: Any, attempt: DrivingExamAttempt) -> None:
    """What an attempt does to the application: its state, its notification and the rejection."""
    from apps.workflow import transitions
    from apps.workflow.enums import ApplicationState

    from . import notifications

    app.refresh_from_db()
    if attempt.outcome == enums.ExamOutcome.PASS:
        transitions.set_state(app, ApplicationState.EXAM_PASSED, actor=actor)
    else:
        transitions.set_state(app, ApplicationState.EXAM_FAILED, actor=actor)
        if attempts_made(app) >= max_attempts():
            # the attempts are used up: the application is rejected. The learner permit stays
            # valid to its own expiry (ADR-X53) — failing the exam does not stop someone learning.
            transitions.set_state(
                app, ApplicationState.REJECTED, actor=actor, note="DL_MAX_ATTEMPTS"
            )
    notifications.emit_exam_result(application=app, attempt=attempt, actor=actor)


# ------------------------------------------------------------------ the state


def sync_state(app: Any, *, actor: Any) -> Any:
    """Move the application to the state its exam puts it in.

    A booked exam puts it in ``EXAM_SCHEDULED``; an attempt that has been recorded leaves it in
    ``EXAM_PASSED`` or ``EXAM_FAILED``. Before the exam is booked the application stays
    ``ISSUED``: the permit is held and the examiner gives the time (ADR-X53).
    """
    from apps.workflow import transitions
    from apps.workflow.enums import ApplicationState

    app.refresh_from_db()
    if app.state in (ApplicationState.EXAM_PASSED, ApplicationState.REJECTED):
        return app
    booked = booked_appointment(app) is not None
    if booked:
        # a retake booked after a failure is scheduled again (XR-2: it stayed EXAM_FAILED)
        if app.state != ApplicationState.EXAM_SCHEDULED:
            transitions.set_state(app, ApplicationState.EXAM_SCHEDULED, actor=actor)
        return app
    last = last_attempt(app)
    if app.state == ApplicationState.EXAM_SCHEDULED and last is not None:
        # the booking ended without an attempt (cancelled, or an absence that does not count):
        # the application is back where the last attempt left it
        transitions.set_state(app, ApplicationState.EXAM_FAILED, actor=actor)
    return app


def exam_settled(app: Any) -> bool:
    """Whether the exam is over for the application: it passed, or the attempts are used up.

    This is the gate of the chain's exam stage: it opens the next stage (X6.3's licence fee) when
    the applicant passed, and lets the application be rejected when they ran out of attempts.
    """
    rows = attempts_of(app)
    if not rows:
        return False
    if rows[-1].outcome == enums.ExamOutcome.PASS:
        return True
    return attempts_made(app) >= max_attempts()


def summary(app: Any) -> dict[str, Any]:
    """What the examiner's screen shows about the exam: the attempts, the rules and the booking."""
    app.refresh_from_db()
    rows = attempts_of(app)
    appointment = booked_appointment(app)
    last = rows[-1] if rows else None
    ready = retake_available_on(app)
    return {
        "application_id": str(app.pk),
        "state": app.state,
        "permit_valid": permit_valid_on(app),
        "attempts_made": attempts_made(app),
        "max_attempts": max_attempts(),
        "attempts_left": attempts_left(app),
        "retake_wait_days": retake_wait_days(),
        "retake_available_on": ready.isoformat() if ready else "",
        "can_attempt": can_attempt(app),
        "sheet_waiting": waiting_sheet(app) is not None,
        "pass_percent": pass_percent(),
        "missed_counts_as_attempt": missed_counts_as_attempt(),
        "appointment": _appointment_payload(appointment),
        "attempts": [
            {
                "id": str(row.pk),
                "run_id": str(row.run_id or ""),
                "attempt_no": row.attempt_no,
                "outcome": row.outcome,
                "exam_date": row.exam_date.isoformat(),
                "signed_at": row.signed_at.isoformat() if row.signed_at else "",
                "details": row.details or {},
            }
            for row in rows
        ],
        "last_outcome": last.outcome if last else "",
    }


def _appointment_payload(appointment: Any) -> dict[str, Any]:
    """The booked exam: when, where and in which centre."""
    if appointment is None:
        return {}
    return {
        "id": str(appointment.pk),
        "date": appointment.date.isoformat() if appointment.date else "",
        "start_time": appointment.start_time.strftime("%H:%M") if appointment.start_time else "",
        "end_time": appointment.end_time.strftime("%H:%M") if appointment.end_time else "",
        "place_name_bn": appointment.place.name_bn if appointment.place else "",
        "place_name_en": appointment.place.name_en if appointment.place else "",
        "status": appointment.status,
    }
