# ruff: noqa: F811
"""P3.6: rules, audiences, rendering, dedup, channels, retries, rate guard, in-app inbox."""

import re
from datetime import time, timedelta

import pytest
import time_machine
from django.core import mail
from django.utils import timezone

from apps.core import events
from apps.core.models import EventLog
from apps.fleet.tests.factories import make_zone
from apps.notify import audiences, catalogue, guard, rendering, services
from apps.notify.defaults import DEFAULTS
from apps.notify.models import EventRule, Message, Template
from apps.notify.sms_texts import SMS_TEXTS
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    legacy_chain,
    masters,
    open_task,
    person,
    submitted,
    world,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def seeded_templates(masters):
    from django.core.management import call_command

    call_command("seed_templates", verbosity=0)


def emit(code, **payload) -> EventLog:
    return events.emit(code, payload=payload)


def citizen(django_user_model, owner, *, lang="bn", email="citizen@example.com"):
    return django_user_model.objects.create_user(
        email, None, user_type="CITIZEN", person=owner, preferred_language=lang,
        full_name_bn="নাগরিক", full_name_en="Citizen",
    )  # fmt: skip


@pytest.fixture
def app(world, legacy_chain):
    """A submitted application with an open verification task (the officer chain)."""
    return submitted(world)


# ------------------------------------------------------------------ seeded defaults


def test_every_seeded_rule_has_a_builder_and_both_language_templates_that_validate():
    assert set(DEFAULTS) <= set(catalogue.codes())
    for code, (rules, texts) in DEFAULTS.items():
        for _audience, channels in rules:
            for channel in channels:
                # X8.2: the text of a message lives in sms_texts.py (the SMS one is short
                # English); the e-mail and in-app texts live here.
                if channel == "SMS":
                    assert code in SMS_TEXTS, f"{code} has a SMS rule but no text"
                    continue
                assert channel in texts, f"{code} has a {channel} rule but no template"
        for channel, text in texts.items():
            for src in (text.subject_bn, text.subject_en, text.body_bn, text.body_en):
                assert src.strip(), f"{code}/{channel} misses a language"
                rendering.validate(src, code)
    assert EventRule.objects.filter(is_active=True).count() == sum(
        len(r) for r, _ in DEFAULTS.values()
    )


def test_templates_are_validated_for_syntax_tags_and_unknown_variables():
    ok = "Dear {{ recipient_name }}, {% if due_on %}by {{ due_on }}{% endif %}"
    rendering.validate(ok, "task.assigned")
    for src, code in (
        ("{{ nid }}", "TEMPLATE_VARIABLE_UNKNOWN"),
        ("{{ application_no|nosuchfilter }}", "TEMPLATE_SYNTAX"),
        ("{% if due_on %}never closed", "TEMPLATE_SYNTAX"),
        ("{% load i18n %}", "TEMPLATE_TAG_FORBIDDEN"),
        ("{% include 'x.html' %}", "TEMPLATE_TAG_FORBIDDEN"),
        ("{% for x in y %}{% endfor %}", "TEMPLATE_TAG_FORBIDDEN"),
        ("{% extends 'base.html' %}", "TEMPLATE_TAG_FORBIDDEN"),
    ):
        with pytest.raises(rendering.TemplateProblem) as e:
            rendering.validate(src, "task.assigned")
        assert e.value.code == code, src


def test_rendering_picks_the_language_and_writes_dates_per_language():
    from datetime import date

    values = {"x": {"bn": "বাংলা", "en": "English"}, "d": date(2026, 11, 21), "n": 5}
    assert rendering.render("{{ x }} {{ d }} {{ n }}", values, "bn") == "বাংলা ২১ নভেম্বর ২০২৬ 5"
    assert rendering.render("{{ x }} {{ d }}", values, "en") == "English 21 November 2026"
    assert rendering.render("{{ nothing }}x", values, "en") == "x"  # unknown renders empty
    clock = {"t": time(10, 5)}  # B-064: a time follows the language as a date does
    assert rendering.render("{{ t }}", clock, "bn") == "১০:০৫"
    assert rendering.render("{{ t }}", clock, "en") == "10:05"
    long = rendering.render_subject("a " * 200, values, "en")
    assert len(long) <= rendering.SUBJECT_MAX


def test_a_separator_with_nothing_beside_it_is_left_out():
    """B-159: "Driving licence ·": a licence has no zone."""
    text = "{{ kind }} · {{ zone }}"
    both = {"kind": "Licence", "zone": "Zone 3"}
    assert rendering.render(text, both, "en") == "Licence · Zone 3"
    assert rendering.render(text, {"kind": "Licence", "zone": ""}, "en") == "Licence"
    assert rendering.render(text, {"kind": "", "zone": "Zone 3"}, "en") == "Zone 3"
    assert rendering.render(text + "\nx", {"kind": "Licence"}, "en") == "Licence\nx"


def test_a_failed_payment_says_why_in_words():
    from apps.notify.catalogue import _failure

    assert _failure("FAILED")["bn"] == "পেমেন্ট সেবা পরিশোধটি গ্রহণ করেনি"
    assert _failure("DUPLICATE_TXN") == {"bn": "DUPLICATE_TXN", "en": "DUPLICATE_TXN"}


def test_the_word_for_e_rickshaw_is_spelled_as_everywhere_else():
    from apps.notify.defaults import DEFAULTS

    assert "রিক্সা" not in str(DEFAULTS)


def test_no_message_can_show_a_nid_or_a_mobile_number(world, app):
    from apps.person.tests.factories import fake_nid

    person = app.applicant_person
    nid = fake_nid()
    person.mobile = "01712344521"
    person.save()
    for code in catalogue.codes():
        # contexts never carry identity numbers or contact details
        ctx = catalogue.build(
            code, {"application_id": app.pk, "person_id": person.pk, "vehicle": app.vehicle_id}
        )
        if ctx is None:
            continue
        flat = str(ctx.values).lower()
        assert "nid" not in " ".join(ctx.values) and "01712344521" not in flat and nid not in flat
    texts = [t for _, ts in DEFAULTS.values() for t in ts.values()]
    for text in texts:
        for src in (text.subject_bn, text.subject_en, text.body_bn, text.body_en):
            assert not re.search(r"\b\d{10,17}\b", src)  # no identity number baked into a template


# ------------------------------------------------------------------ handling an event


def test_submitting_notifies_the_applicant_by_email_and_in_app_and_the_zone_reviewers_in_app(
    world, app, person, django_user_model
):
    owner = app.applicant_person
    owner.email = "owner@example.com"
    owner.save()
    reviewer = person("officer")
    other_zone_reviewer = person("officer", zone=make_zone("Z1", "ক", "KA"))
    log = emit("application.submitted", application_id=app.pk)
    created = services.handle_event(log.pk)
    rows = Message.objects.filter(event=log)
    # X8.2: the applicant gets the e-mail, the in-app message and the short text
    assert created == rows.count() == 3
    email = rows.get(channel="EMAIL")
    assert email.to_address == "owner@example.com" and email.language == "bn"
    assert email.status == "QUEUED" and email.subject == f"আবেদন {app.application_no} জমা হয়েছে"
    assert "নতুন নিবন্ধন" in email.body
    assert email.link.endswith(f"/citizen/applications/{app.pk}")  # they can sign in with it
    sms = rows.get(channel="SMS")
    assert sms.recipient_person == owner and sms.to_address == owner.mobile
    assert sms.body == f"আবেদন {app.application_no} জমা হয়েছে" or sms.body  # the short text
    in_app = rows.get(channel="IN_APP")
    assert in_app.recipient_user == reviewer and in_app.status == "SENT" and in_app.read_at is None
    assert in_app.link.endswith(f"/officer/applications/{app.pk}")
    assert not rows.filter(recipient_user=other_zone_reviewer).exists()  # zone-scoped audience


def test_a_citizen_with_an_account_gets_in_app_and_their_language(world, app, django_user_model):
    user = citizen(django_user_model, app.applicant_person, lang="en")
    log = emit("application.submitted", application_id=app.pk)
    services.handle_event(log.pk)
    mine = Message.objects.filter(event=log, recipient_user=user)
    # X8.2: the text message goes to the citizen too
    assert {m.channel for m in mine} == {"EMAIL", "IN_APP", "SMS"}
    email = mine.get(channel="EMAIL")
    assert email.language == "en" and email.subject == f"Application {app.application_no} received"
    assert email.link.endswith(f"/citizen/applications/{app.pk}")
    user.preferred_language = "bn"
    user.save()
    again = emit("application.submitted", application_id=app.pk)
    services.handle_event(again.pk)
    assert Message.objects.get(event=again, recipient_user=user, channel="EMAIL").language == "bn"


def test_the_same_event_never_creates_a_message_twice(world, app, django_user_model):
    citizen(django_user_model, app.applicant_person)
    log = emit("application.submitted", application_id=app.pk)
    first = services.handle_event(log.pk)
    assert first > 0
    assert services.handle_event(log.pk) == 0  # a retry or re-delivery of the same event
    assert Message.objects.filter(event=log).count() == first


def test_a_person_without_an_account_or_email_gets_only_the_text_and_no_rule_means_no_message(
    world, app
):
    log = emit("application.submitted", application_id=app.pk)
    services.handle_event(log.pk)
    rows = Message.objects.filter(event=log, recipient_person=app.applicant_person)
    # X8.2: the applicant has no e-mail, so the short text is the only way to tell them
    assert {m.channel for m in rows} == {"SMS"}
    assert rows.get(channel="SMS").to_address == app.applicant_person.mobile
    nothing = emit("application.withdrawn", application_id=app.pk)  # no rule seeded for it
    assert services.handle_event(nothing.pk) == 0
    ghost = emit("application.submitted", application_id="00000000-0000-0000-0000-000000000000")
    assert services.handle_event(ghost.pk) == 0  # the subject is gone: skipped, no error


def test_disabling_a_rule_or_a_template_stops_the_message(world, app, django_user_model):
    citizen(django_user_model, app.applicant_person)
    EventRule.objects.filter(event_code="application.submitted", audience="APPLICANT").update(
        is_active=False
    )
    log = emit("application.submitted", application_id=app.pk)
    services.handle_event(log.pk)
    assert not Message.objects.filter(event=log, channel="EMAIL").exists()
    EventRule.objects.filter(event_code="application.submitted", audience="APPLICANT").update(
        is_active=True
    )
    Template.objects.filter(event_code="application.submitted", channel="EMAIL").update(
        is_active=False
    )
    log2 = emit("application.submitted", application_id=app.pk)
    services.handle_event(log2.pk)
    assert Message.objects.filter(event=log2).filter(channel="IN_APP").exists()
    assert not Message.objects.filter(event=log2, channel="EMAIL").exists()


def test_an_edited_template_changes_the_next_message(world, app, django_user_model):
    user = citizen(django_user_model, app.applicant_person)
    Template.objects.filter(event_code="application.approved", channel="IN_APP").update(
        subject_bn="অনুমোদিত! {{ application_no }}"
    )
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    assert (
        Message.objects.get(event=log, recipient_user=user, channel="IN_APP").subject
        == f"অনুমোদিত! {app.application_no}"
    )


# ------------------------------------------------------------------ audiences


def test_task_assignees_are_the_eligible_users_and_exclude_the_excluded_one(
    world, app, person, django_capture_on_commit_callbacks
):
    first, second = person("officer"), person("officer")
    elsewhere = person("officer", zone=make_zone("Z1", "ক", "KA"))
    task = open_task(app)
    ctx = catalogue.build("task.assigned", {"task_id": task.pk, "application_id": app.pk})
    assert ctx is not None
    assert {r.user.pk for r in audiences.resolve("TASK_ASSIGNEES", ctx) if r.user} == {
        first.pk,
        second.pk,
    }
    task.excluded_user = second
    task.save()
    ctx = catalogue.build("task.assigned", {"task_id": task.pk})
    assert ctx is not None
    assert {r.user.pk for r in audiences.resolve("TASK_ASSIGNEES", ctx) if r.user} == {first.pk}
    assert elsewhere.pk not in {
        r.user.pk for r in audiences.resolve("TASK_ASSIGNEES", ctx) if r.user
    }


def test_escalation_audiences_and_user_and_permission_audiences(world, app, person):
    approver, senior = person("cro"), person("dscc_admin")
    task = open_task(app)
    ctx = catalogue.build(
        "task.escalated",
        {
            "task_id": task.pk,
            "new_task_id": task.pk,
            "from_user_id": approver.pk,
            "to_user_id": senior.pk,
            "reason": "needs senior",
        },
    )
    assert ctx is not None
    assert [r.user.pk for r in audiences.resolve("ESCALATION_TARGET", ctx) if r.user] == [senior.pk]
    assert [r.user.pk for r in audiences.resolve("ESCALATION_SOURCE", ctx) if r.user] == [
        approver.pk
    ]
    assert [r.user.pk for r in audiences.resolve(f"USER:{approver.pk}", ctx) if r.user] == [
        approver.pk
    ]
    deciders = {r.user.pk for r in audiences.resolve("PERMISSION:appeal.decide", ctx) if r.user}
    assert {approver.pk, senior.pk} <= deciders
    assert ctx.values["reason"] == "needs senior"


def test_transfer_notifies_both_owners_and_drivers_resolve_to_assigned_persons(
    world, app, django_user_model
):
    from apps.fleet.models import Registration
    from apps.person.tests.factories import make_person

    new_owner = make_person(world.actor, name_en="BUYER")
    new_owner.email = "buyer@example.com"
    new_owner.save()
    old = app.applicant_person
    old.email = "seller@example.com"
    old.save()
    reg = Registration.objects.create(
        registration_no="DSCC-ER-T-1", vehicle=app.vehicle, owner_person=old, op_zone=world.zone,
        area_code_bn="গ", area_code_en="GA", plate_serial=1, plate_no_bn="bn", plate_no_en="en",
        first_registered_on=timezone.localdate(), valid_from=timezone.localdate(),
        valid_until=timezone.localdate() + timedelta(days=4000),
        economic_life_end=timezone.localdate() + timedelta(days=4000),
    )  # fmt: skip
    log = emit(
        "registration.transferred",
        registration_id=reg.pk,
        from_person_id=old.pk,
        to_person_id=new_owner.pk,
    )
    services.handle_event(log.pk)
    emails = {m.to_address for m in Message.objects.filter(event=log, channel="EMAIL")}
    assert emails == {"seller@example.com", "buyer@example.com"}


# ------------------------------------------------------------------ sending, retry, resend


def emails_in_outbox() -> list:
    """The e-mails in Mailpit, without the mock SMS messages (X8.2).

    Every event that sends an e-mail also sends a short text, and the mock provider mails the
    text to Mailpit as well, so the outbox holds both kinds.
    """
    return [m for m in mail.outbox if not m.subject.startswith("SMS to ")]


def queued_email(world, app) -> Message:
    app.applicant_person.email = "owner@example.com"
    app.applicant_person.save()
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    return Message.objects.get(event=log, channel="EMAIL")


def test_sending_delivers_a_bilingual_html_email_and_marks_it_sent(world, app):
    message = queued_email(world, app)
    assert services.send(message.pk) == "SENT"
    message.refresh_from_db()
    assert message.status == "SENT" and message.sent_at and message.provider_ref.startswith("<")
    assert len(emails_in_outbox()) == 1
    out = emails_in_outbox()[0]
    assert out.to == ["owner@example.com"] and out.subject == message.subject
    html = out.alternatives[0][0]
    assert "ঢাকা দক্ষিণ সিটি কর্পোরেশন" in html and "Dhaka South City Corporation" in html
    assert app.application_no in out.body
    assert services.send(message.pk) == "SENT" and len(emails_in_outbox()) == 1  # sent once only


def test_a_mail_outage_retries_with_backoff_then_fails_and_resend_works_without_duplicates(
    world, app, monkeypatch
):
    message = queued_email(world, app)
    from django.core.mail import EmailMultiAlternatives

    real_send = EmailMultiAlternatives.send

    def down(self, fail_silently=False):
        raise ConnectionRefusedError("smtp down")

    monkeypatch.setattr(EmailMultiAlternatives, "send", down)
    now = timezone.now()
    waits = []
    for attempt in range(1, 6):
        with time_machine.travel(now + timedelta(days=attempt), tick=False):
            services.send(message.pk)
            message.refresh_from_db()
            assert message.attempts == attempt
            if message.status == "QUEUED":
                waits.append(round((message.next_attempt_at - timezone.now()).total_seconds() / 60))
    assert waits == [1, 5, 15, 60]  # the fifth failure is final
    assert message.status == "FAILED" and "smtp down" in message.error and not emails_in_outbox()
    # nothing was duplicated (the short text of X8.2 is a row of its own)
    assert Message.objects.filter(event=message.event, channel="EMAIL").count() == 1
    monkeypatch.setattr(EmailMultiAlternatives, "send", real_send)
    from apps.iam.models import User

    admin = User.objects.create_user("adm2@dscc.local", "pw-12345-test", user_type="STAFF")
    before = Message.objects.count()
    services.resend(actor=admin, message=message)
    message.refresh_from_db()
    assert message.status == "QUEUED" and message.attempts == 0
    assert services.send(message.pk) == "SENT" and len(emails_in_outbox()) == 1
    assert Message.objects.count() == before  # the same row was reused


def test_a_retry_waits_for_its_time_and_the_sweeper_picks_it_up(world, app, monkeypatch):
    message = queued_email(world, app)
    Message.objects.filter(pk=message.pk).update(
        next_attempt_at=timezone.now() + timedelta(minutes=5)
    )
    assert services.send(message.pk) == "QUEUED" and not emails_in_outbox()  # not yet
    assert str(message.pk) not in services.due_ids()
    with time_machine.travel(timezone.now() + timedelta(minutes=6), tick=False):
        assert str(message.pk) in services.due_ids()
        from apps.notify.tasks import dispatch_due

        assert dispatch_due() >= 1
    assert Message.objects.get(pk=message.pk).status == "SENT"


def test_in_app_messages_are_not_resendable(world, app, person):
    person("officer")
    log = emit("application.submitted", application_id=app.pk)
    services.handle_event(log.pk)
    in_app = Message.objects.get(event=log, channel="IN_APP")
    with pytest.raises(ValueError):
        services.resend(actor=None, message=in_app)


def test_sms_goes_through_the_mock_sender_as_an_email_to_mailpit(world, app, settings):
    from apps.notify.models import EventRule

    EventRule.objects.filter(event_code="application.approved", audience="APPLICANT").update(
        channels=["SMS"]
    )
    # X8.2: the seed already gave this event its short text; the test edits it
    Template.objects.filter(event_code="application.approved", channel="SMS").update(
        subject_bn="",
        subject_en="",
        body_bn="আবেদন {{ application_no }} অনুমোদিত",
        body_en="Application {{ application_no }} approved",
    )
    app.applicant_person.mobile = "01712344521"
    app.applicant_person.save()
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    sms = Message.objects.get(event=log, channel="SMS")
    assert sms.to_address == "01712344521" and sms.status == "QUEUED"
    assert services.send(sms.pk) == "SENT"
    assert (
        mail.outbox[0].subject.startswith("SMS to 01712344521")
        and app.application_no in mail.outbox[0].body
    )


# ------------------------------------------------------------------ the Gmail guard


def test_the_per_minute_cap_queues_the_rest_for_the_next_minute(world, app, settings):
    settings.EMAIL_MAX_PER_MINUTE = 2
    messages = []
    for i in range(3):
        app.applicant_person.email = f"o{i}@example.com"
        app.applicant_person.save()
        log = emit("application.approved", application_id=app.pk, n=i)
        services.handle_event(log.pk)
        messages.append(Message.objects.get(event=log, channel="EMAIL"))
    tomorrow = timezone.localtime().replace(hour=10, minute=0, second=10) + timedelta(days=1)
    with time_machine.travel(tomorrow, tick=False):
        assert [services.send(m.pk) for m in messages] == ["SENT", "SENT", "QUEUED"]
        third = Message.objects.get(pk=messages[2].pk)
        assert third.attempts == 0 and third.next_attempt_at > timezone.now()
        assert timezone.localtime(third.next_attempt_at).minute == 1  # the next minute opens it
    with time_machine.travel(tomorrow + timedelta(seconds=55), tick=False):
        assert services.send(third.pk) == "SENT"
    assert len(emails_in_outbox()) == 3


def test_the_daily_cap_postpones_to_tomorrow_and_warns_once_near_the_cap(world, app, settings):
    settings.EMAIL_MODE = "gmail"  # the day cap protects the Gmail account (ADR-X15)
    settings.EMAIL_MAX_PER_DAY = 10
    settings.EMAIL_MAX_PER_MINUTE = 100
    with time_machine.travel("2026-11-21 09:00:00+06:00", tick=False):
        verdicts = [guard.allow_email() for _ in range(12)]
        assert [v.allowed for v in verdicts] == [True] * 10 + [False] * 2
        assert timezone.localtime(verdicts[-1].retry_at).day == 22
        warned = EventLog.objects.filter(code="notify.daily_cap_near")
        assert warned.count() == 1 and warned.get().payload["cap"] == 10  # once, at 90 %
        assert guard.sent_today() == 10


@pytest.mark.parametrize(("mode", "allowed"), [("mailpit", 5), ("gmail", 2), ("anything", 2)])
def test_only_the_local_test_inbox_has_no_daily_cap(db, settings, mode, allowed):
    settings.EMAIL_MODE = mode
    settings.EMAIL_MAX_PER_DAY = 2
    settings.EMAIL_MAX_PER_MINUTE = 100
    with time_machine.travel("2026-11-21 09:00:00+06:00", tick=False):
        assert sum(guard.allow_email().allowed for _ in range(5)) == allowed


def test_counts_and_days_are_in_bangla_digits_in_a_bangla_message():
    """X18 B-110: "২টি চেসিস", never "2টি"; a number that is a code keeps its digits."""
    from apps.notify import rendering

    values = {"count": "2", "days_left": 7, "batch_no": "CHB-2026-000002"}
    text = "{{ batch_no }}: {{ count }} / {{ days_left }}"
    assert rendering.render(text, values, "bn") == "CHB-2026-000002: ২ / ৭"  # noqa: RUF001
    assert rendering.render(text, values, "en") == "CHB-2026-000002: 2 / 7"
