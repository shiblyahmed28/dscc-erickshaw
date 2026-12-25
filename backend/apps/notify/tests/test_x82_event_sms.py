# ruff: noqa: F811
"""X8.2: the text message that goes with every e-mail.

Every event that sends an e-mail also sends a short English text, so a citizen who does not read
e-mail still hears what happened. The text is short enough for the gateway, it lives in the
``Template`` row (an administrator can edit it), and the seed never overwrites an edited row.
"""

import re
from datetime import date

import pytest
from django.core.management import call_command

from apps.notify import catalogue, rendering, sms
from apps.notify.models import EventRule, Template
from apps.notify.sms_texts import SMS_TEXTS
from apps.notify.tests.test_notify import emit
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    legacy_chain,
    masters,
    open_task,
    person,
    submitted,
    world,
)
from integrations.sms.text import fit

pytestmark = pytest.mark.django_db

#: the limit the gateway charges for (settings.SMS_MAX_CHARS); the prefix counts towards it
LIMIT = 60

#: The longest values the system really writes: a full application number, a full plate, a long
#: reason, a long money amount. A text must fit with these, not only with the catalogue's
#: placeholder samples.
REAL_VALUES = {
    "application_no": "DLA-2026-000001",
    "case_no": "CASE-2026-000123",
    "invoice_no": "INV-2026-000123",
    "payment_no": "PAY-2026-000123",
    "receipt_no": "RCP-2026-000123",
    "licence_no": "DSCC-DL-2026-000123",
    "plate_no": "Dhaka South-KHA-01-00011",
    "cert_no": "FIT-2026-000123",
    "batch_no": "BAT-2026-000123",
    "chassis_no": "CH-2026-000123",
    "accident_no": "ACC-2026-000123",
    "appeal_no": "APL-2026-000123",
    "registration_no": "REG-2026-000123",
    "subject": "Dhaka South-KHA-01-00011",  # X13.5: a registration number, or a tag's UID
    "manufacturer": "Bangladesh E-Rickshaw Manufacturing Ltd.",
    "model_name": "Model X-200",
    "decision": "approved",
    "purpose": "Licence renewal",
    "reason": "the meter number does not match",
    "offence_name": "Overloading the vehicle",
    "payer_name": "Rahim Uddin",
    "amount": "Tk 11,500",
    "fee_amount": "Tk 11,500",
    "fine_amount": "Tk 2,000",
    "total": "5,750.00",
    "count": "150",
    "quota": "5,000",
    "due_date": "20 Dec 2026",
    "due_on": "20 Dec 2026",
    "appeal_deadline": "20 Dec 2026",
    "valid_until": "20 Dec 2026",
    "valid_to": "20 Dec 2026",
    "life_end": "20 Dec 2026",
    "next_attempt_on": "20 Dec 2026",
    "scheduled_on": "20 Dec 2026",
    "start_time": "10:30",
    "exam_outcome": "FAIL",
    "attempt_no": "1",
    "days_left": "30",
    "licence_kind": "Garage+Charging",
    "definition_name": "Revenue summary",
}


def _with_the_real_values(text: str) -> str:
    """The text with every placeholder replaced by the longest value the system writes."""
    body = re.sub(r"{% (if \w+|endif) %}", "", text)  # every optional part is there
    for key, value in REAL_VALUES.items():
        body = body.replace("{{ " + key + " }}", value)
    return body


# ----------------------------------------------------------------------- the texts themselves


def test_every_event_that_sends_an_email_has_a_text_too():
    """The rule of the phase: no event sends an e-mail without a text message (X8.2)."""
    from apps.notify.defaults import DEFAULTS

    email_events = {code for code, (_, texts) in DEFAULTS.items() if "EMAIL" in texts}
    # 84 + the four citizen-account events of X9.3 (contact changed, reset link sent, locked,
    # unlocked): each has its short text in ``sms_texts``, as the check below proves
    # + the three licence status notices (suspended, reinstated, cancelled; ADR-X92)
    # + the chassis chip mismatch alert (X13.2)
    # + the reader's watch hit, whose duty officers are texted by setting (X13.5)
    # + the chassis protection change notice (X16)
    assert len(email_events) == 97
    missing = email_events - set(SMS_TEXTS)
    assert not missing, f"these e-mail events have no short text: {sorted(missing)}"


def test_every_event_with_a_text_rule_has_one_text():
    """An event whose rule sends a text message needs a text for it (X8.2)."""
    from apps.notify.defaults import DEFAULTS

    sms_events = {
        code
        for code, (rules, _texts) in DEFAULTS.items()
        if any("SMS" in channels for _audience, channels in rules)
    }
    missing = sms_events - set(SMS_TEXTS)
    assert not missing, f"these events send a text but have no text: {sorted(missing)}"


def test_every_text_is_short_enough_for_the_gateway():
    """Each text, with the values of its event, fits in the limit *including* the prefix."""
    too_long = []
    for code, english in SMS_TEXTS.items():
        values = catalogue.sample_values(code)
        body = rendering.render(english, values, "en")
        if len(fit(body)) > LIMIT:
            too_long.append((code, len(fit(body)), fit(body)))
    assert not too_long, f"these texts are longer than {LIMIT} characters: {too_long}"


def test_every_text_is_short_enough_with_the_real_values():
    """The limit holds with the **longest** values the system writes, not only with the samples.

    The catalogue's sample values are the placeholder ``…`` — a text that fits with them can still
    be too long with a real application number, a real plate or a real reason. This is the check
    that keeps the texts short in practice.

    A free-text reason is the one value that cannot be known: the officer writes it. The service
    shortens it to the room that is left (X8.2), so this test does the same.
    """
    too_long = []
    for code, english in SMS_TEXTS.items():
        body = _with_the_real_values(english)
        assert "{{" not in body, f"{code} asks for a value this test does not know"
        if len(body) + len("DSCC: ") > LIMIT:
            # the reason gives way: it is shortened to the room the rest of the text leaves
            rest = body.replace(REAL_VALUES["reason"], "")
            budget = LIMIT - len("DSCC: ") - len(rest)
            body = body.replace(
                REAL_VALUES["reason"], catalogue.short_reason(REAL_VALUES["reason"], budget)
            )
        if len(body) + len("DSCC: ") > LIMIT:
            too_long.append((code, len(body) + len("DSCC: "), body))
    assert not too_long, f"these texts are longer than {LIMIT} characters: {too_long}"


def test_a_long_reason_is_shortened_to_what_the_message_has_room_for():
    """A reason is the officer's own words: it cannot be known in advance (X8.2).

    The text message shortens it to the room that is left — cut at a word boundary, never inside
    a number — so the application number always survives. The whole reason stays in the e-mail.
    """
    reason = "the meter number 12345 does not match the paper on file"
    shortened = catalogue.short_reason(reason, 31)
    assert len(shortened) <= 31
    assert "12345" in shortened  # a number is never cut
    assert not shortened.endswith(" ") and not shortened.endswith(",")
    # a reason that already fits is left alone
    assert catalogue.short_reason("too short", 31) == "too short"


def test_an_english_text_carries_ascii_only():
    """The gateway cannot carry "৳" or Bangla (walk 2026-12-26): the receipt number was lost."""
    from apps.notify.services import _sms_body

    paid = _sms_body(
        SMS_TEXTS["payment.received"],
        {"amount": {"bn": "এগারো হাজার", "en": "৳ 11,500.00"}, "receipt_no": "RCP-2026-000090"},
        "en",
        "payment.received",
    )
    assert paid == "Paid Tk 11,500. Receipt RCP-2026-000090."
    assert fit(paid, LIMIT).endswith("RCP-2026-000090.")
    returned = SMS_TEXTS["garage.returned"]
    number = {"application_no": "GLA-2026-000004"}
    bangla = _sms_body(returned, {**number, "reason": "ছবি স্পষ্ট নয়"}, "en", "garage.returned")
    assert bangla == "GLA-2026-000004 back: see the portal"
    english = _sms_body(returned, {**number, "reason": "blurred photo"}, "en", "garage.returned")
    assert english == "GLA-2026-000004 back: blurred photo"
    rejected = _sms_body(
        SMS_TEXTS["application.rejected"],
        {"application_no": "APP-2026-000022", "appeal_deadline": date(2027, 1, 7)},
        "en",
        "application.rejected",
    )
    assert rejected.endswith("7 Jan 2027.") and len(fit(rejected, LIMIT)) == len(rejected) + 6
    # the paisa stay when there are any
    odd = _sms_body("Fee {{ amount }}.", {"amount": "৳ 1,150.50"}, "en", "payment.received")
    assert odd == "Fee Tk 1,150.50."


def test_the_prefix_is_counted_in_the_limit():
    """``DSCC:`` is part of what the gateway charges for."""
    body = "word " * 20
    assert len(body) > LIMIT  # the body alone is too long
    assert len(fit(body, LIMIT)) <= LIMIT  # the message that goes out fits
    # the prefix eats into the room the body has: a body that fills the limit on its own is cut
    alone = "a" * (LIMIT - 2) + " b"
    assert len(alone) == LIMIT  # exactly the limit on its own
    assert len(fit(alone, LIMIT)) < LIMIT  # the prefix pushed it over, so it is cut


def test_no_text_carries_a_link():
    """A link in a text message is a link that gets cut. The portal is one tap away."""
    for code, english in SMS_TEXTS.items():
        assert "{{ link }}" not in english, code
        assert "http" not in english.lower(), code


def test_the_texts_use_only_the_variables_their_event_offers():
    """A text must not ask for a value the event does not carry."""
    for code, english in SMS_TEXTS.items():
        try:
            rendering.validate(english, code)
        except rendering.TemplateProblem as exc:
            raise AssertionError(f"{code}: {exc.code} {exc.detail}") from exc


def test_the_text_of_an_event_is_english():
    """The gateway carries ASCII only for now, and a Bangla text costs more (X8.2)."""
    for code, english in SMS_TEXTS.items():
        assert english == english.encode("ascii", "ignore").decode("ascii"), code


# ----------------------------------------------------------------------- the seed


def test_the_seed_gives_every_email_event_a_text_template():
    call_command("seed_templates", verbosity=0)
    missing = [
        code
        for code in SMS_TEXTS
        if not Template.objects.filter(event_code=code, channel="SMS").exists()
    ]
    assert not missing, f"no SMS template for {missing}"


def test_the_seed_gives_the_rules_the_sms_channel():
    """The rules that carry the e-mail also carry the text (X8.2).

    A recipient who is told **for information only** (the vehicle owner when somebody else pays
    the fine, X4.1) is left out: a text message on the phone of a person who owes nothing is a
    nuisance.
    """
    from apps.notify.enums import INFORMATION_ONLY_AUDIENCES

    call_command("seed_templates", verbosity=0)
    without = [
        (rule.event_code, rule.audience)
        for rule in EventRule.objects.filter(channels__contains="EMAIL")
        if "SMS" not in rule.channels and rule.audience not in INFORMATION_ONLY_AUDIENCES
    ]
    assert not without, f"these rules send an e-mail but no text: {without}"


def test_a_recipient_who_is_told_for_information_only_is_not_texted():
    """The vehicle owner owes nothing, so the phone of the owner stays quiet (X4.1, X8.2)."""
    call_command("seed_templates", verbosity=0)
    rules = EventRule.objects.filter(
        event_code__startswith="enforcement.", audience="VEHICLE_OWNER", channels__contains="EMAIL"
    )
    assert rules.exists(), "the enforcement rules for the vehicle owner are gone"
    for rule in rules:
        assert "SMS" not in rule.channels, rule.event_code


def test_the_seed_is_idempotent():
    """A second run changes nothing (X8.2)."""
    call_command("seed_templates", verbosity=0)
    before = sorted(
        Template.objects.filter(channel="SMS").values_list("event_code", "body_en", "updated_at")
    )
    rules_before = sorted(EventRule.objects.values_list("event_code", "audience", "channels"))
    call_command("seed_templates", verbosity=0)
    after = sorted(
        Template.objects.filter(channel="SMS").values_list("event_code", "body_en", "updated_at")
    )
    rules_after = sorted(EventRule.objects.values_list("event_code", "audience", "channels"))
    assert after == before
    assert rules_after == rules_before


def test_an_edited_text_is_never_overwritten():
    """An administrator's own words survive a re-run of the seed (X8.2)."""
    call_command("seed_templates", verbosity=0)
    row = Template.objects.get(event_code="application.approved", channel="SMS")
    row.body_en = "My own short text."
    row.is_edited = True
    row.save()
    call_command("seed_templates", verbosity=0)
    row.refresh_from_db()
    assert row.body_en == "My own short text."


def test_an_unedited_text_is_left_alone_too():
    """Without the edited mark the seed still does not overwrite the row (get_or_create)."""
    call_command("seed_templates", verbosity=0)
    row = Template.objects.get(event_code="application.approved", channel="SMS")
    row.body_en = "Another text."
    row.save()
    call_command("seed_templates", verbosity=0)
    row.refresh_from_db()
    assert row.body_en == "Another text."


def test_the_saving_of_a_template_marks_it_as_edited(django_user_model, grant):
    """The template editor's save path sets the mark (X8.2)."""
    from apps.notify.tests.test_api import api

    user = django_user_model.objects.create_user(
        "template-editor@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "notification.templates_manage")
    call_command("seed_templates", verbosity=0)
    row = Template.objects.get(event_code="application.approved", channel="SMS")
    resp = api(user).patch(
        f"/api/v1/notify/templates/{row.pk}/",
        {"body_en": "A new short text.", "body_bn": "A new short text."},
        format="json",
    )
    assert resp.status_code == 200, resp.content
    row.refresh_from_db()
    assert row.is_edited is True
    assert row.body_en == "A new short text."


# ----------------------------------------------------------------------- sending one


def test_an_email_event_also_puts_a_text_in_the_outbox(world, app, settings):
    """The event sends the text next to the e-mail, through the outbox (X8.2)."""
    from apps.notify import services
    from apps.notify.models import SmsMessage

    call_command("seed_templates", verbosity=0)
    settings.SMS_PROVIDER = "mock"
    owner = app.applicant_person
    owner.email = "owner@example.com"
    owner.mobile = "+8801712345678"
    owner.save()
    log = emit("application.approved", application_id=app.pk)
    services.handle_event(log.pk)
    row = SmsMessage.objects.filter(event_code="application.approved").first()
    assert row is not None, "no text message was queued"
    assert row.to_number == "+8801712345678"
    assert row.text.startswith("DSCC: ")
    assert row.is_otp is False


def test_the_text_is_switched_off_for_one_event(settings):
    """The per-event switch works (X8.2)."""
    from apps.core import settings_store

    settings_store.save_current("SMS_ENABLED_APPLICATION_APPROVED", "false", group="system")
    assert sms.enabled("application.approved") is False
    assert sms.enabled("application.rejected") is True
    settings_store.save_current("SMS_ENABLED_APPLICATION_APPROVED", "true", group="system")
    assert sms.enabled("application.approved") is True


# ----------------------------------------------------------------------- the reason in a text


def test_a_reason_that_is_too_long_is_shortened_and_the_number_survives():
    """A reason is the officer's own words: it cannot be known in advance (X8.2).

    The text message shortens the reason to the room that is left — cut at a word boundary, never
    inside a number — so the application number always survives. The whole reason stays in the
    e-mail.
    """
    from apps.notify import services

    values = {
        "application_no": "GLA-2026-000001",
        "reason": "the meter number on the paper does not match the meter on the vehicle at all",
    }
    body = services._sms_body(
        "{{ application_no }} back: {{ reason }}", values, "en", "garage.returned"
    )
    assert len(body) + len("DSCC: ") <= LIMIT
    assert "GLA-2026-000001" in body  # the number is never cut
    assert "meter number on the paper" in body  # the beginning of the reason survives
    assert "at all" not in body  # the end of the reason is left out


def test_a_reason_that_fits_is_left_alone():
    """A short reason is not shortened (X8.2)."""
    from apps.notify import services

    values = {"application_no": "GLA-2026-000001", "reason": "the meter number does not match"}
    body = services._sms_body(
        "{{ application_no }} back: {{ reason }}", values, "en", "garage.returned"
    )
    assert body == "GLA-2026-000001 back: the meter number does not match"
    assert len(body) + len("DSCC: ") <= LIMIT


def test_a_text_without_a_reason_is_not_shortened():
    """A text that carries no reason is written as it is (X8.2)."""
    from apps.notify import services

    body = services._sms_body(
        "App {{ application_no }} approved.", {"application_no": "GLA-2026-000001"}, "en", "x"
    )
    assert body == "App GLA-2026-000001 approved."


def test_the_bangla_text_goes_only_when_the_administrator_allows_it(world, app, settings):
    """The human, 2026-12-22: a master setting (``SMS_SEND_BANGLA``, default off) lets the
    administrator send the Bangla words written for the SMS channel to a recipient who chose
    Bangla. Off, or with no Bangla words written, the English text goes."""
    from apps.core import settings_store
    from apps.notify import services
    from apps.notify.models import SmsMessage

    call_command("seed_templates", verbosity=0)
    settings.SMS_PROVIDER = "mock"
    template = Template.objects.get(event_code="application.approved", channel="SMS")
    template.body_bn = "আবেদন {{ application_no }} অনুমোদিত"
    template.save()
    owner = app.applicant_person
    owner.email = "owner@example.com"
    owner.mobile = "+8801712345678"
    owner.save()

    def _text() -> str:
        SmsMessage.objects.all().delete()
        from apps.notify.models import Message

        Message.objects.all().delete()
        services.handle_event(emit("application.approved", application_id=app.pk).pk)
        sent = SmsMessage.objects.filter(event_code="application.approved").first()
        assert sent is not None
        return sent.text

    assert settings_store.get_value("SMS_SEND_BANGLA") is False
    assert _text().isascii()  # off: English, as before
    settings_store.save_current("SMS_SEND_BANGLA", True, group="system")
    assert not _text().isascii()  # on: the Bangla words
    template.body_bn = ""
    template.save()
    assert _text().isascii()  # no Bangla words written: English again


def test_the_approval_text_does_not_ask_for_a_payment():
    """The fee is paid before the final approval (REVISION_W, W7.1): nothing is left to pay
    (X11, I-55)."""
    assert "pay" not in SMS_TEXTS["application.approved"].lower()
