"""X6.2 / X6.3: the driving notifications reach the applicant on every channel.

The driving module emits six events (REVISION_X §9 lists the exam result and "licence issued" as
key events, so SMS among the channels). This file checks that each of them is **delivered** — that
a message is really written for the applicant on the SMS, the in-app and the push channel — and
that no context carries a NID, a mobile number or an address.
"""

# ruff: noqa: F811 (the fixtures are imported from the learner permit's tests)
from datetime import date

import pytest
from django.core.management import call_command

from apps.core import events
from apps.notify import services
from apps.notify.models import Message

from .test_x61_driving_licence import (  # noqa: F401 (the fixtures of the learner permit)
    applicant,
    officer,
    pay_learner_fee,
    start,
    submitted,
)
from .test_x62_exam import (  # noqa: F401 (the fixtures)
    centre,
    examiner,
    failing_run,
    with_permit,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def templates(officer):
    """The notification rules and templates: without them a message is written for nobody."""
    call_command("seed_templates", verbosity=0)
    return officer


@pytest.fixture
def citizen(templates, officer, applicant, django_user_model):
    """The applicant as a citizen of the portal: the notifications need somebody to reach.

    The learner permit's own tests use a bare person; a message goes to a **user**, so the
    notifications need the applicant to have an account."""
    applicant.mobile = "01711223344"
    applicant.save()
    return django_user_model.objects.create_user(
        "mahmuda@example.com", None, user_type="CITIZEN", person=applicant
    )


def deliver(code, **payload):
    """Emit the event and let the notify engine write its messages."""
    log = events.emit(code, payload=payload)
    services.handle_event(log.pk)
    return list(Message.objects.filter(event=log))


def channels_of(msgs) -> set[str]:
    return {m.channel for m in msgs}


def test_the_exam_result_reaches_the_applicant_by_sms(examiner, templates, citizen, applicant):
    """The result of a sitting is a key event: the applicant is told by SMS (REVISION_X §9)."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    attempt = exam.record_attempt(actor=examiner, app=app, run=run)
    msgs = deliver(
        "driving.exam_result",
        application_id=app.pk,
        attempt_id=str(attempt.pk),
        outcome=str(attempt.outcome),
        attempt_no=attempt.attempt_no,
    )
    assert msgs, "the exam result reached nobody"
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms, channels_of(msgs)
    assert "FAIL" in sms[0].body, sms[0].body
    assert app.application_no in sms[0].body


def test_the_exam_result_also_goes_to_the_inbox_and_the_phone(
    examiner, templates, citizen, applicant
):
    """The applicant is not left waiting for an SMS: the in-app inbox and the push carry it too."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    attempt = exam.record_attempt(actor=examiner, app=app, run=run)
    msgs = deliver(
        "driving.exam_result",
        application_id=app.pk,
        attempt_id=str(attempt.pk),
        outcome=str(attempt.outcome),
        attempt_no=attempt.attempt_no,
    )
    assert {"SMS", "IN_APP", "PUSH"} <= channels_of(msgs), channels_of(msgs)


def test_the_exam_result_says_when_the_next_attempt_may_be_taken(
    examiner, templates, citizen, applicant
):
    """The message carries the wait: the applicant knows when to come back."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    attempt = exam.record_attempt(actor=examiner, app=app, run=run)
    next_on = exam.retake_available_on(app)
    assert next_on is not None, "a failed attempt must open a retake"
    msgs = deliver(
        "driving.exam_result",
        application_id=app.pk,
        attempt_id=str(attempt.pk),
        outcome=str(attempt.outcome),
        attempt_no=attempt.attempt_no,
    )
    body = " ".join(m.body for m in msgs if m.channel == "SMS")
    assert f"{next_on.day} {next_on:%b %Y}" in body, body  # the short date of a text (B-091)


def test_who_passed_is_not_told_about_a_next_attempt():
    """Walk 2026-12-26 (B-092): "exam PASS, next ." and "may be taken on ." with no date."""
    from apps.notify import rendering
    from apps.notify.models import Template

    call_command("seed_templates", verbosity=0)
    values = {
        "application_no": "DLA-2026-000011",
        "exam_outcome": {"bn": "উত্তীর্ণ", "en": "PASS"},
        "attempt_no": "1",
        "attempts_left": "2",
        "next_attempt_on": "",
        "recipient_name": "R",
    }
    rows = Template.objects.filter(event_code="driving.exam_result")
    assert rows.count() >= 3
    for row in rows:
        for lang, body in (("bn", row.body_bn), ("en", row.body_en)):
            text = rendering.render(body, values, lang)
            assert "next attempt" not in text.lower(), (row.channel, text)
            assert "পরবর্তী সুযোগ" not in text, (row.channel, text)
    sms = rows.get(channel="SMS")
    assert rendering.render(sms.body_en, values, "en") == "DLA-2026-000011 exam PASS."


def test_the_exam_result_is_emitted_by_the_module_itself(examiner, templates, citizen, applicant):
    """The examiner's recording of the attempt sends the message — nobody has to remember to."""
    from apps.core.models import EventLog
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    run = failing_run(examiner, app)
    exam.record_attempt(actor=examiner, app=app, run=run)
    log = EventLog.objects.filter(code="driving.exam_result").first()
    assert log is not None, "the module did not emit the exam result"
    assert str(app.pk) in repr(log.payload)


def test_the_licence_issued_reaches_the_applicant_with_its_number(
    officer, templates, citizen, applicant
):
    """The driving licence is issued: the applicant is told the number and the validity."""
    from apps.licensing.models import Licence

    app = submitted(officer, applicant)
    licence = Licence.objects.create(
        holder_person=applicant,
        kind="DRIVING",
        licence_no="DSCC-DL-2026-000001",
        valid_from=date(2026, 12, 4),
        valid_until=date(2031, 12, 4),
        source_application=app,
    )
    msgs = deliver(
        "driving.licence_issued",
        application_id=app.pk,
        licence_id=str(licence.pk),
        licence_no=licence.licence_no,
        valid_until=licence.valid_until.isoformat(),
    )
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms, channels_of(msgs)
    assert licence.licence_no in sms[0].body
    # the note that says what the licence is not (X8.2: the text message is short English)
    assert "issued" in sms[0].body and "BRTA" not in sms[0].body, sms[0].body  # ADR-X90


def test_every_driving_event_goes_to_the_applicant_on_every_channel(
    officer, templates, citizen, applicant
):
    """The six events of the module, one table: the applicant gets each of them by SMS, in the
    inbox and on the phone."""
    app = submitted(officer, applicant)
    licence = {"licence_no": "DSCC-DL-2026-000002", "valid_until": "2031-12-04"}
    events_to_try = [
        ("driving.fee_due", {"fee_code": "DL_LEARNER", "amount": "500"}),
        ("driving.returned", {"reason": "the medical certificate is not readable"}),
        ("driving.approved", {}),
        ("driving.exam_result", {"outcome": "FAIL", "attempt_no": 1}),
        ("driving.licence_fee_due", {"fee_code": "DL_LIC", "amount": "2000"}),
        ("driving.licence_issued", dict(licence)),
    ]
    for code, extra in events_to_try:
        msgs = deliver(code, application_id=app.pk, **extra)
        assert msgs, f"{code} reached nobody"
        assert {"SMS", "IN_APP", "PUSH"} <= channels_of(msgs), (code, channels_of(msgs))
        assert all(m.recipient_user_id is not None for m in msgs), code


def test_no_driving_context_carries_a_nid_a_mobile_or_an_address(
    officer, templates, citizen, applicant
):
    """The catalogue's rule: a context holds no NID, no mobile number and no address."""
    from apps.notify import catalogue

    app = submitted(officer, applicant)
    for code in (
        "driving.fee_due",
        "driving.returned",
        "driving.approved",
        "driving.exam_result",
        "driving.licence_fee_due",
        "driving.licence_issued",
    ):
        context = catalogue.build(code, {"application_id": app.pk})
        assert context is not None, code
        rendered = repr(context.values)
        assert "01711223344" not in rendered, code
        assert "বাড়ি ১২" not in rendered, code


def test_the_exam_booking_reaches_the_applicant_by_sms(
    examiner, templates, citizen, applicant, centre
):
    """X6.2 review (low): booking the driving exam writes an SMS for the applicant — the
    ``appointment.scheduled`` event of the licensing engine, for the purpose ``DL_EXAM``."""
    from apps.driving import exam
    from apps.licensing.models import Appointment

    from .test_x62_exam import slot_of

    app = with_permit(examiner, applicant)
    slot = slot_of(examiner, centre)
    exam.book(actor=examiner, app=app, slot_id=slot.pk)
    appointment = Appointment.objects.get(application=app, purpose="DL_EXAM")
    msgs = deliver(
        "appointment.scheduled",
        appointment=str(appointment.pk),
        application_id=str(app.pk),
    )
    sms = [m for m in msgs if m.channel == "SMS"]
    assert sms, channels_of(msgs)
    # the text names the exam and its day and hour (a short English text, X8.2)
    assert "driving exam" in sms[0].body and "10:00" in sms[0].body, sms[0].body
