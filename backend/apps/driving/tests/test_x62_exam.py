"""X6.2: the driving exam — the scheduling, the marks, the retake rules and the attempt cap.

Every rule is tested with the setting that governs it changed: the wait before a retake, the
number of attempts in all, the pass mark of each part and whether an absence counts. The slot
booking is tested for the concurrency the X3.3 engine promises: two examiners cannot both take
the last place.
"""

# ruff: noqa: F811 (the fixtures are imported from the learner permit's tests)
from datetime import timedelta

import pytest
import time_machine
from django.core.management import call_command
from django.utils import timezone

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.licensing import appointments, checklists
from apps.licensing.enums import AppointmentPurpose, AppointmentStatus, ChecklistKind
from apps.licensing.models import AppointmentSlot
from apps.workflow.enums import ApplicationState, ApplicationType

from .test_x61_driving_licence import (  # noqa: F401 (the fixtures of the learner permit)
    applicant,
    officer,
    pay_learner_fee,
    start,
    submitted,
)

pytestmark = pytest.mark.django_db
S = ApplicationState
T = ApplicationType


@pytest.fixture
def examiner(officer):
    """The examiner: the officer with the exam roles."""
    call_command("seed_checklist_templates", verbosity=0)
    return officer


@pytest.fixture
def centre(officer):
    """An exam centre that takes the exam."""
    return appointments.save_place(
        actor=officer,
        name_bn="পরীক্ষা কেন্দ্র",
        name_en="Exam Centre",
        purposes=[AppointmentPurpose.DL_EXAM],
    )


def tomorrow(days: int = 1):
    return timezone.localdate() + timedelta(days=days)


def slot_of(officer, place, *, day=None, capacity=2, start=None):
    from datetime import time

    day = day or tomorrow()
    start = start or time(10, 0)
    return AppointmentSlot.objects.create(
        place=place, date=day, start_time=start, end_time=time(start.hour + 1, 0), capacity=capacity
    )


def with_permit(officer, applicant):
    """An application that has its learner permit: the whole chain up to the issue."""
    app = submitted(officer, applicant)
    app = pay_learner_fee(app, officer)
    _approve_verification(app, officer)
    app.refresh_from_db()
    assert app.state == S.ISSUED, app.state
    return app


def _approve_verification(app, officer):
    """The licence verification officer approves the application."""
    from apps.workflow import approvals

    task = (
        app.workflow_steps.filter(code="VERIFICATION")
        .first()
        .tasks.filter(status="PENDING")
        .first()
    )
    assert task is not None, app.state
    approvals.approve(actor=officer, task=task, comment="ok")
    app.refresh_from_db()
    return app


def sign_run(officer, app, *, marks: dict[str, int], appointment=None):
    """A DL_EXAM score sheet with the given marks per part, signed."""
    run = checklists.start_run(
        actor=officer, application=app, kind=ChecklistKind.DL_EXAM, appointment=appointment
    )
    answers = []
    for key in checklists.items_of(run.template):
        part = key.split(".")[0]
        answers.append({"item": key, "number": str(marks.get(part, 0))})
    checklists.save_answers(actor=officer, run=run, answers=answers)
    return checklists.sign(actor=officer, run=run)


def failing_run(officer, app, *, appointment=None):
    """A score sheet where the practical part failed."""
    return sign_run(
        officer, app, marks={"written": 80, "oral": 70, "practical": 30}, appointment=appointment
    )


def passing_run(officer, app, *, appointment=None):
    """A score sheet where every part reached the pass mark."""
    return sign_run(
        officer, app, marks={"written": 80, "oral": 70, "practical": 60}, appointment=appointment
    )


# ------------------------------------------------------------------ the chain


def test_the_exam_comes_after_the_learner_permit(examiner, applicant):
    """ADR-X53: the chain is submit → fee → verification → the permit → the exam → the licence fee
    → the decision → the driving licence. The permit is valid while the applicant sits the exam.

    X6.3 added the tail: the exam is followed by the ``DL_LIC`` fee, the issuing officer's
    decision and the second issue (the DRIVING licence).
    """
    app = with_permit(examiner, applicant)
    steps = list(app.workflow_steps.order_by("step_no").values_list("code", flat=True))
    assert steps == [
        "SUBMIT",
        "LEARNER_FEE",
        "VERIFICATION",
        "ISSUE",
        "EXAM",
        "LICENCE_FEE",
        "DECISION",
        "ISSUE_LICENCE",
    ]
    assert app.state == S.ISSUED


def test_the_exam_stage_waits_for_a_settled_exam(examiner, applicant):
    """The exam stage is gated: it cannot be approved while the exam is unsettled."""
    from apps.workflow import gates

    app = with_permit(examiner, applicant)
    assert gates.is_known("EXAM_SETTLED")
    # the exam has not been sat yet: the gate holds the step back
    assert gates.failed(app, ["EXAM_SETTLED"])


# ------------------------------------------------------------------ the booking


def test_the_exam_is_booked_at_a_slot_and_the_applicant_is_told(examiner, applicant, centre):
    """Booking the exam takes the slot and notifies the applicant on every channel."""
    from apps.core.models import EventLog

    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    appointment = appointments.schedule(
        actor=examiner, application=app, purpose=AppointmentPurpose.DL_EXAM, slot_id=slot.pk
    )
    assert appointment.status == AppointmentStatus.SCHEDULED
    slot.refresh_from_db()
    assert slot.booked == 1
    assert EventLog.objects.filter(code="appointment.scheduled").exists()


def test_the_state_becomes_exam_scheduled_when_the_exam_is_booked(examiner, applicant, centre):
    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    from apps.driving import exam

    exam.book(actor=examiner, app=app, slot_id=slot.pk)
    app.refresh_from_db()
    assert app.state == S.EXAM_SCHEDULED


@pytest.mark.django_db(transaction=True)
def test_two_examiners_cannot_take_the_last_place(examiner, applicant, centre):
    """The slot is taken under a row lock: the last place goes to one examiner only.

    The booking runs in real transactions (not the test's rolled-back one), so the two threads
    contend for the same row exactly as two officers would. Two applicants, one place: the slot
    has a single seat and only one of them may have it.
    """
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections

    from apps.driving import exam
    from apps.person.tests.factories import make_person

    apps_ = []
    for number in range(2):
        person = make_person(examiner, name_bn=f"পরীক্ষার্থী {number}", name_en=f"Applicant {number}")
        apps_.append(with_permit(examiner, person))
    slot = slot_of(examiner, centre, capacity=1)
    start = threading.Barrier(2)

    def take(app) -> str:
        try:
            start.wait()
            exam.book(actor=examiner, app=app, slot_id=slot.pk)
            return "OK"
        except BusinessRuleError as exc:
            return exc.code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(take, apps_))

    assert results.count("OK") == 1, results
    assert results.count("SLOT_FULL") == 1, results
    slot.refresh_from_db()
    assert slot.booked == 1


def test_the_exam_needs_a_slot_not_a_free_date(examiner, applicant):
    """An exam is held at an exam centre in a published slot (X3.3's rule)."""

    app = with_permit(examiner, applicant)
    with pytest.raises(BusinessRuleError) as exc:
        appointments.schedule(
            actor=examiner,
            application=app,
            purpose=AppointmentPurpose.DL_EXAM,
            day=tomorrow(),
            start_time=None,
            end_time=None,
        )
    assert exc.value.code == "APPOINTMENT_SLOT_REQUIRED"


# ------------------------------------------------------------------ the pass and the fail


def test_a_pass_moves_the_application_to_exam_passed(examiner, applicant):
    """Every part reaches the pass mark → the exam is passed."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()
    assert app.state == S.EXAM_PASSED
    assert exam.attempts_made(app) == 1


def test_a_failed_part_fails_the_exam(examiner, applicant):
    """One part below the pass mark fails the whole exam."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()
    assert app.state == S.EXAM_FAILED
    assert exam.last_attempt(app).outcome == "FAIL"


def test_the_pass_mark_of_each_part_is_the_setting(examiner, applicant):
    """``DL_EXAM_PASS_PERCENT`` decides each part: raise it and the same marks fail."""

    app = with_permit(examiner, applicant)
    run = sign_run(examiner, app, marks={"written": 70, "oral": 70, "practical": 70})
    assert run.result == "PASS"

    setting.change_setting(actor=examiner, key="DL_EXAM_PASS_PERCENT", value=80)
    # another applicant: one person holds one learner permit at a time (X10.3 audit, block A4)
    from apps.person.tests.factories import make_person

    other = make_person(examiner, name_bn="দ্বিতীয় পরীক্ষার্থী", name_en="SECOND APPLICANT")
    app2 = with_permit(examiner, other)
    run2 = sign_run(examiner, app2, marks={"written": 70, "oral": 70, "practical": 70})
    assert run2.result == "FAIL"


def test_the_pass_mark_is_read_at_the_time_of_the_exam(examiner, applicant):
    """A signed score sheet keeps the pass mark that was in force when it was signed."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    setting.change_setting(actor=examiner, key="DL_EXAM_PASS_PERCENT", value=95)
    exam.record_attempt(actor=examiner, app=app, run=run)
    attempt = exam.last_attempt(app)
    assert attempt.outcome == "PASS"
    assert attempt.details["pass_percent"] == "60"


# ------------------------------------------------------------------ the retake rules


def test_a_retake_waits_the_setting_number_of_days(examiner, applicant):
    """``DL_RETAKE_WAIT_DAYS``: after a failure the applicant waits before the next attempt."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()

    assert exam.retake_wait_days() == 7
    assert not exam.can_attempt(app)
    with pytest.raises(BusinessRuleError) as exc:
        exam.assert_can_attempt(app)
    assert exc.value.code == "DL_EXAM_WAIT_NOT_OVER"

    ready = exam.retake_available_on(app)
    assert ready is not None
    assert ready == exam.last_attempt(app).exam_date + timedelta(days=7)


def test_the_wait_setting_is_read_at_use_time(examiner, applicant):
    """The wait comes from the settings, not from the code."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)

    setting.change_setting(actor=examiner, key="DL_RETAKE_WAIT_DAYS", value=0)
    assert exam.retake_wait_days() == 0
    assert exam.can_attempt(app) is True


def test_the_wait_is_over_after_the_days(examiner, applicant):
    """On the day the wait ends the applicant may sit the exam again."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    attempt = exam.last_attempt(app)

    later = attempt.exam_date + timedelta(days=7)
    with time_machine.travel(later, tick=False):
        assert exam.can_attempt(app) is True


def test_the_attempts_are_capped(examiner, applicant):
    """``DL_MAX_ATTEMPTS``: after the last attempt the application is rejected."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    assert exam.max_attempts() == 3

    for number in range(3):
        # each attempt waits the retake days (7) after the one before it
        with time_machine.travel(tomorrow(number * 8), tick=False):
            run = failing_run(examiner, app)
            exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()
    assert exam.attempts_made(app) == 3
    assert app.state == S.REJECTED
    with pytest.raises(BusinessRuleError) as exc:
        exam.assert_can_attempt(app)
    assert exc.value.code == "DL_EXAM_ATTEMPTS_EXHAUSTED"


def test_the_cap_setting_is_read_at_use_time(examiner, applicant):
    """The cap comes from the settings: lower it and the attempts run out sooner."""
    from apps.driving import exam

    setting.change_setting(actor=examiner, key="DL_MAX_ATTEMPTS", value=1)
    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()
    assert app.state == S.REJECTED


def test_the_learner_permit_stays_valid_after_the_attempts_run_out(examiner, applicant):
    """ADR-X53: the application is rejected, but the learner permit stays valid to its own
    expiry — failing the driving exam does not stop someone learning."""
    from apps.driving import exam
    from apps.licensing.models import Licence

    app = with_permit(examiner, applicant)
    permit = Licence.objects.get(source_application=app, kind="LEARNER")

    setting.change_setting(actor=examiner, key="DL_MAX_ATTEMPTS", value=1)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    app.refresh_from_db()

    assert app.state == S.REJECTED
    permit.refresh_from_db()
    assert permit.status == "ACTIVE"
    assert permit.valid_until is not None
    assert permit.valid_until >= timezone.localdate()


def test_the_exam_needs_a_valid_permit(examiner, applicant):
    """The applicant may sit the exam only while the learner permit is valid."""
    from apps.driving import exam

    app = submitted(examiner, applicant)  # no permit yet
    with pytest.raises(BusinessRuleError) as exc:
        exam.assert_can_attempt(app)
    assert exc.value.code == "DL_EXAM_NOT_ELIGIBLE"


def test_an_expired_permit_stops_the_exam(examiner, applicant):
    """The permit's own expiry ends the exam: the applicant may not sit it afterwards."""
    from apps.driving import exam
    from apps.licensing.models import Licence

    app = with_permit(examiner, applicant)
    permit = Licence.objects.get(source_application=app, kind="LEARNER")
    # the permit was issued today and ran for 90 days: it ends yesterday
    permit.valid_from = timezone.localdate() - timedelta(days=90)
    permit.valid_until = timezone.localdate() - timedelta(days=1)
    permit.save(update_fields=["valid_from", "valid_until"])

    with pytest.raises(BusinessRuleError) as exc:
        exam.assert_can_attempt(app)
    assert exc.value.code == "DL_EXAM_PERMIT_EXPIRED"


def test_the_exam_cannot_be_booked_for_a_day_after_the_permit_ends(examiner, applicant, centre):
    """X11 I-11: the permit is checked for the day of the slot, not only for today."""
    from apps.driving import exam
    from apps.licensing.models import Licence

    app = with_permit(examiner, applicant)
    Licence.objects.filter(source_application=app, kind="LEARNER").update(valid_until=tomorrow(3))
    late = slot_of(examiner, centre, day=tomorrow(4))
    with pytest.raises(BusinessRuleError) as exc:
        exam.book(actor=examiner, app=app, slot_id=late.pk)
    assert exc.value.code == "DL_EXAM_PERMIT_ENDS_BEFORE"
    late.refresh_from_db()
    assert late.booked == 0
    exam.book(actor=examiner, app=app, slot_id=slot_of(examiner, centre, day=tomorrow(3)).pk)


# ------------------------------------------------------------------ the absence


def test_an_absence_counts_as_an_attempt_when_the_setting_says_so(examiner, applicant, centre):
    """``DL_MISSED_COUNTS_AS_ATTEMPT`` (on): not coming to the exam costs one attempt."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    appointment = appointments.schedule(
        actor=examiner, application=app, purpose=AppointmentPurpose.DL_EXAM, slot_id=slot.pk
    )
    # the examiner writes it down on the day of the exam
    with time_machine.travel(tomorrow(), tick=False):
        exam.record_absence(actor=examiner, app=app, appointment=appointment)
    app.refresh_from_db()

    assert exam.attempts_made(app) == 1
    assert exam.last_attempt(app).outcome == "ABSENT"
    appointment.refresh_from_db()
    assert appointment.status == AppointmentStatus.MISSED


def test_an_absence_costs_nothing_when_the_setting_is_off(examiner, applicant, centre):
    """The setting off: the absence is recorded but it is not an attempt."""
    from apps.driving import exam

    setting.change_setting(actor=examiner, key="DL_MISSED_COUNTS_AS_ATTEMPT", value=False)
    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    appointment = appointments.schedule(
        actor=examiner, application=app, purpose=AppointmentPurpose.DL_EXAM, slot_id=slot.pk
    )
    with time_machine.travel(tomorrow(), tick=False):
        exam.record_absence(actor=examiner, app=app, appointment=appointment)
    app.refresh_from_db()

    assert exam.attempts_made(app) == 0
    appointment.refresh_from_db()
    assert appointment.status == AppointmentStatus.MISSED


# ------------------------------------------------------------------ the gate


def test_the_gate_opens_once_the_exam_is_passed(examiner, applicant):
    """The exam stage opens the next stage when the applicant passed."""
    from apps.driving import exam
    from apps.workflow import gates

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    assert gates.failed(app, ["EXAM_SETTLED"]) == []


def test_the_gate_opens_when_the_attempts_run_out(examiner, applicant):
    """The gate also opens when the attempts are used up: the application is then rejected
    rather than waiting for ever."""
    from apps.driving import exam
    from apps.workflow import gates

    setting.change_setting(actor=examiner, key="DL_MAX_ATTEMPTS", value=1)
    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    assert gates.failed(app, ["EXAM_SETTLED"]) == []


def test_an_attempt_cannot_be_recorded_twice(examiner, applicant):
    """A signed score sheet is the attempt: it cannot become two."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    with pytest.raises(ConflictError) as exc:
        exam.record_attempt(actor=examiner, app=app, run=run)
    assert exc.value.code == "DL_EXAM_ALREADY_RECORDED"


def test_a_signed_failed_sheet_cannot_be_walked_around(examiner, applicant, centre):
    """B-153: no second sheet, no cancelling and no absence before the failed one is recorded."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    exam.book(actor=examiner, app=app, slot_id=slot.pk)
    failed = failing_run(examiner, app)
    better = passing_run(examiner, app)
    assert exam.summary(app)["sheet_waiting"] is True
    booked = exam.booked_appointment(app)
    for action in (
        lambda: exam.record_attempt(actor=examiner, app=app, run=better),
        lambda: exam.cancel_booking(actor=examiner, app=app, reason="ভুল"),
        lambda: exam.record_absence(actor=examiner, app=app, appointment=booked),
    ):
        with pytest.raises(ConflictError) as err:
            action()
        assert err.value.code == "DL_EXAM_SHEET_WAITS"
    attempt = exam.record_attempt(actor=examiner, app=app, run=failed)
    assert attempt.outcome == "FAIL"


def test_every_attempt_is_audited(examiner, applicant):
    """Every write leaves an audit row."""
    from apps.core.models import AuditLog
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    assert AuditLog.objects.filter(entity="driving.exam_attempt").exists()


def test_the_summary_carries_the_rules_in_force(examiner, applicant):
    """The examiner's screen shows the settings in force, not the code's defaults."""
    from apps.driving import exam

    setting.change_setting(actor=examiner, key="DL_MAX_ATTEMPTS", value=5)
    setting.change_setting(actor=examiner, key="DL_RETAKE_WAIT_DAYS", value=2)
    app = with_permit(examiner, applicant)
    data = exam.summary(app)
    assert data["max_attempts"] == 5
    assert data["retake_wait_days"] == 2
    assert data["attempts_left"] == 5
    assert data["permit_valid"] is True
    assert data["can_attempt"] is True


def test_the_summary_names_the_score_sheet_of_each_attempt(examiner, applicant):
    """The screen must not offer to record the same sheet twice."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = passing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    assert [a["run_id"] for a in exam.summary(app)["attempts"]] == [str(run.pk)]


def test_the_exam_list_holds_only_applications_at_the_exam_stage(examiner, applicant):
    """Manual testing: the list also showed applications that had not reached the exam."""
    from rest_framework.test import APIClient

    client = APIClient()
    client.force_authenticate(examiner)

    def listed():
        got = client.get("/api/v1/driving/exam/applications/")
        assert got.status_code == 200, got.content
        return [r["id"] for r in got.json()["rows"]]

    app = submitted(examiner, applicant)
    assert str(app.pk) not in listed()  # not yet verified, no permit
    app = pay_learner_fee(app, examiner)
    _approve_verification(app, examiner)
    assert listed().count(str(app.pk)) == 1


def test_the_applicants_next_step_says_when_and_where_the_exam_is(examiner, applicant, centre):
    """Manual testing: "attend at the booked time" with no date or place."""
    from apps.citizen import next_actions

    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    from apps.driving import exam

    exam.book(actor=examiner, app=app, slot_id=slot.pk)
    app.refresh_from_db()
    step = next_actions.next_action(app)
    assert step["code"] == "ATTEND_EXAM"
    assert step["appointment"]["date"] == slot.date
    assert step["appointment"]["place_en"] == "Exam Centre"


@pytest.mark.parametrize("make_run", [passing_run, failing_run])
def test_a_result_recorded_before_the_booked_day_frees_the_slot(
    examiner, applicant, centre, make_run
):
    """B-055: the booking stayed open, holding the place and offering "cancel" after a pass."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    appointment = exam.book(actor=examiner, app=app, slot_id=slot.pk)
    exam.record_attempt(actor=examiner, app=app, run=make_run(examiner, app))
    appointment.refresh_from_db()
    slot.refresh_from_db()
    assert appointment.status == AppointmentStatus.CANCELLED
    assert slot.booked == 0
    assert exam.booked_appointment(app) is None


def test_a_wider_read_right_does_not_widen_who_may_book_the_exam(
    examiner, applicant, centre, django_user_model
):
    """Reading score sheets everywhere must not let a zone-limited scheduler book any exam."""
    from rest_framework.test import APIClient

    from apps.fleet.tests.factories import make_zone
    from apps.iam.enums import OrganisationKind, ScopeType
    from apps.iam.models import (
        Permission,
        Role,
        RolePermission,
        UserRole,
        organisation_of_kind,
    )

    call_command("seed_permissions", verbosity=0)
    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    user = django_user_model.objects.create_user(
        "split.exam@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        organisation=organisation_of_kind(OrganisationKind.DSCC),
    )

    def give(code: str, **scope):
        role = Role.objects.create(
            code=code.replace(".", "_"), name_bn=code, name_en=code, organisation_kind="DSCC"
        )
        RolePermission.objects.create(role=role, permission=Permission.objects.get(code=code))
        UserRole.objects.create(user=user, role=role, **scope)

    give("page.checklists")
    zone = make_zone()
    give("appointment.schedule", scope_type=ScopeType.OP_ZONE, scope_ids=[str(zone.pk)])
    client = APIClient()
    client.force_authenticate(user=user)

    base = f"/api/v1/driving/exam/applications/{app.pk}/"
    assert client.get(base).status_code == 200
    assert client.post(f"{base}book/", {"slot": str(slot.pk)}, format="json").status_code == 404
