# ruff: noqa: F811
"""X8.2: the real SMS gateway (sendmysms.net), the outbox with its retries and the once-an-hour
provider-fault alert.

The HTTP call is a **seam** (``_http`` on the adapter), so no HTTP-mocking library is needed and
the key can be asserted to be in the request body and in no log.
"""

import json
import logging
from datetime import timedelta

import pytest
import requests
from django.core import mail
from django.utils import timezone

from apps.core.models import EventLog
from apps.notify import sms as sms_service
from apps.notify.enums import SmsStatus
from apps.notify.models import SmsMessage
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    submitted,
    world,
)
from integrations.sms import SmsOutcome, get_sender
from integrations.sms import providers as providers_module
from integrations.sms.providers import SendMySmsSender

pytestmark = pytest.mark.django_db

API_KEY = "super-secret-key-do-not-log"


class _Answer:
    """What the gateway answered: a status code and a body."""

    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text = text
        self.status_code = status_code


def _ok(message: str = "The SMS has been sent successfully.") -> _Answer:
    return _Answer(json.dumps({"status": "OK", "response": message}))


def _error(message: str) -> _Answer:
    return _Answer(json.dumps({"status": "ERROR", "response": message}))


@pytest.fixture
def gateway(settings, monkeypatch):
    """The real adapter, with the HTTP call replaced by a seam that records what was sent."""
    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    settings.SMS_API_USER = "shibly"
    settings.SMS_API_KEY = API_KEY
    settings.SMS_HTTP_METHOD = "POST"
    settings.SMS_MAX_CHARS = 60
    settings.SMS_PHONE_FORMAT = "LOCAL"
    settings.SMS_SENDER_PREFIX = "DSCC"

    calls: list[dict] = []
    answer = {"reply": _ok()}

    def _http(url: str, **kwargs):
        calls.append(
            {
                "method": "GET" if "params" in kwargs else "POST",
                "url": url,
                "data": kwargs.get("data") or {},
                "params": kwargs.get("params") or {},
                "timeout": kwargs.get("timeout"),
            }
        )
        reply = answer["reply"]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(providers_module.requests, "post", _http)
    monkeypatch.setattr(providers_module.requests, "get", _http)
    sender = SendMySmsSender()
    sender.calls = calls  # type: ignore[attr-defined]
    sender.answer = answer  # type: ignore[attr-defined]
    return sender


# ------------------------------------------------------------------ the adapter


def test_the_adapter_sends_a_form_encoded_post_and_the_key_is_in_the_body(gateway):
    result = gateway.send("+8801712345678", "hello", "DSCC")
    assert result.outcome is SmsOutcome.OK
    assert result.ok
    assert len(gateway.calls) == 1
    call = gateway.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://sendmysms.net/api.php"
    assert call["data"]["user"] == "shibly"
    assert call["data"]["key"] == API_KEY
    assert call["data"]["to"] == "01712345678"  # the LOCAL form
    assert call["data"]["msg"] == "hello"
    assert call["timeout"] > 0


def test_the_key_is_never_in_the_url_even_when_get_is_chosen(gateway, settings, caplog):
    """``SMS_HTTP_METHOD=GET`` puts the key in the query string, so the URL must never be logged."""
    settings.SMS_HTTP_METHOD = "GET"
    with caplog.at_level(logging.DEBUG):
        gateway.send("+8801712345678", "hello", "DSCC")
    assert API_KEY not in caplog.text
    call = gateway.calls[0]
    assert call["method"] == "GET"
    assert call["params"]["key"] == API_KEY


def test_the_key_never_appears_in_any_log(gateway, caplog):
    """The key is never written to a log, not even when the gateway refuses."""
    gateway.answer["reply"] = _error("Wrong username or API-Key")
    with caplog.at_level(logging.DEBUG):
        gateway.send("+8801712345678", "hello", "DSCC")
    assert API_KEY not in caplog.text
    assert "shibly" not in caplog.text


@pytest.mark.parametrize(
    "message,outcome",
    [
        ("Wrong username or API-Key", SmsOutcome.PROVIDER_FAULT),
        ("You do not have enough SMS credit", SmsOutcome.PROVIDER_FAULT),
        ("Incorrect phone number", SmsOutcome.PERMANENT),
        ("Message can not be blank", SmsOutcome.PERMANENT),
        ("Something else entirely", SmsOutcome.PERMANENT),
    ],
)
def test_every_provider_refusal_maps_to_the_right_outcome(gateway, message, outcome):
    gateway.answer["reply"] = _error(message)
    result = gateway.send("+8801712345678", "hello", "DSCC")
    assert result.outcome is outcome
    assert result.text == message


def test_a_timeout_is_retried_and_a_5xx_too(gateway):
    gateway.answer["reply"] = requests.Timeout("too slow")
    assert gateway.send("+8801712345678", "hello", "DSCC").outcome is SmsOutcome.RETRY
    gateway.answer["reply"] = _Answer("server exploded", status_code=503)
    assert gateway.send("+8801712345678", "hello", "DSCC").outcome is SmsOutcome.RETRY
    gateway.answer["reply"] = _Answer("not json at all")
    assert gateway.send("+8801712345678", "hello", "DSCC").outcome is SmsOutcome.RETRY


def test_the_phone_is_sent_in_the_form_the_settings_ask_for(gateway, settings):
    settings.SMS_PHONE_FORMAT = "E164"
    gateway.send("+8801712345678", "hello", "DSCC")
    assert gateway.calls[0]["data"]["to"] == "8801712345678"


def test_a_number_we_cannot_read_never_reaches_the_gateway(gateway):
    """A number that is not a Bangla mobile is permanent for that message, not a crash. X10.7
    (live check 6): it is refused before the provider is called, not sent as an empty field."""
    result = gateway.send("+1234567890", "hello", "DSCC")
    assert result.outcome is SmsOutcome.PERMANENT
    assert gateway.calls == []


def test_an_unconfigured_gateway_raises_and_never_leaves_the_process(settings):
    from integrations.sms import NotConfigured

    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = ""
    settings.SMS_API_USER = ""
    settings.SMS_API_KEY = ""
    with pytest.raises(NotConfigured):
        get_sender().send("+8801712345678", "hello", "DSCC")


def test_the_startup_check_refuses_a_half_configured_gateway(settings):
    from integrations.sms import validate_sms_mode

    validate_sms_mode("mock")  # the mock needs nothing
    settings.SMS_API_URL = ""
    settings.SMS_API_USER = ""
    settings.SMS_API_KEY = ""
    with pytest.raises(ValueError) as exc:
        validate_sms_mode("sendmysms")
    assert "SMS_API_KEY" in str(exc.value)


def test_the_text_is_cut_to_the_limit_as_a_last_guard(gateway, settings):
    # X10.3 audit (block A5): the last guard cuts at the **widest** limit — the caller has cut each
    # text to its own limit already, and a cut at the plain limit broke the set-password link
    settings.SMS_LINK_MAX_CHARS = 300
    gateway.send("+8801712345678", "x" * 400, "DSCC")
    assert len(gateway.calls[0]["data"]["msg"]) == 300


def test_the_last_guard_never_cuts_a_number_in_half(gateway):
    """The cut at the gateway is the safe one: a number stays whole (X8.2).

    The outbox already cuts the text, so this is the last line of defence — but a cut code is a
    code the citizen cannot type, so the guard cuts at a word boundary and keeps every run of
    digits whole.
    """
    gateway.send(
        "+8801712345678",
        "DSCC: your OTP is 482913 and it is valid for ten minutes",
        "DSCC",
    )
    msg = gateway.calls[0]["data"]["msg"]
    assert len(msg) <= 60
    assert "482913" in msg  # the code is whole


# ------------------------------------------------------------------ the outbox


def _row(**kwargs) -> SmsMessage:
    defaults = {
        "to_number": "+8801712345678",
        "sender": "DSCC",
        "text": "DSCC: hello",
        "status": SmsStatus.PENDING,
    }
    defaults.update(kwargs)
    return SmsMessage.objects.create(**defaults)


def test_a_queued_message_is_written_and_then_sent(settings, monkeypatch):
    settings.SMS_PROVIDER = "mock"
    row = sms_service.queue(to_number="+8801712345678", text="hello")
    assert row is not None
    row.refresh_from_db()
    assert row.status == SmsStatus.SENT  # the mock provider accepts it
    assert row.sent_at is not None
    assert row.attempts == 1
    assert row.to_number == "+8801712345678"


def test_sms_switched_off_writes_nothing(settings):
    from apps.core import settings_store

    settings_store.save_current("SMS_ENABLED", False, group="system")
    assert sms_service.enabled() is False
    assert sms_service.queue(to_number="+8801712345678", text="hello") is None
    assert not SmsMessage.objects.exists()


def test_one_event_can_be_switched_off_on_its_own(settings):
    from apps.core import settings_store

    settings_store.save_current("SMS_ENABLED_APPLICATION_APPROVED", False, group="system")
    assert sms_service.enabled("application.approved") is False
    assert sms_service.enabled("application.rejected") is True


def test_a_retry_waits_and_then_goes_out(settings, monkeypatch):
    """A temporary fault (here a timeout) is tried again with a back-off, and the second try
    succeeds."""
    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    settings.SMS_API_USER = "shibly"
    settings.SMS_API_KEY = API_KEY
    answers = [requests.Timeout("too slow"), _ok()]

    def _http(url, **kwargs):
        reply = answers.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(providers_module.requests, "post", _http)
    row = _row()
    assert sms_service.send(row.pk) == SmsStatus.PENDING  # failed, waiting for the next try
    row.refresh_from_db()
    assert row.attempts == 1
    assert row.status == SmsStatus.PENDING
    assert row.next_attempt_at > timezone.now()
    assert "Timeout" in row.provider_response

    # the sweep does not take it before its time
    assert str(row.pk) not in sms_service.due_ids()
    row.next_attempt_at = timezone.now() - timedelta(seconds=1)
    row.save(update_fields=["next_attempt_at"])
    assert str(row.pk) in sms_service.due_ids()

    assert sms_service.send(row.pk) == SmsStatus.SENT
    row.refresh_from_db()
    assert row.status == SmsStatus.SENT and row.attempts == 2


def test_a_message_is_never_sent_twice(settings, monkeypatch):
    """A row that is already sent is left alone, so the sweep and the immediate dispatch cannot
    both send it."""
    settings.SMS_PROVIDER = "mock"
    row = sms_service.queue(to_number="+8801712345678", text="hello")
    assert row is not None
    row.refresh_from_db()
    assert row.status == SmsStatus.SENT
    before = row.sent_at
    assert sms_service.send(row.pk) == SmsStatus.SENT
    row.refresh_from_db()
    assert row.sent_at == before
    assert row.attempts == 1  # no second attempt


def test_a_permanent_refusal_is_not_tried_again(settings, monkeypatch):
    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    settings.SMS_API_USER = "shibly"
    settings.SMS_API_KEY = API_KEY
    calls = []

    def _http(url, **kwargs):
        calls.append(kwargs.get("data") or {})
        return _error("Incorrect phone number")

    monkeypatch.setattr(providers_module.requests, "post", _http)
    row = _row()
    assert sms_service.send(row.pk) == SmsStatus.FAILED_PERMANENT
    row.refresh_from_db()
    assert row.status == SmsStatus.FAILED_PERMANENT
    assert row.error == "Incorrect phone number"
    # the sweep never takes it again
    assert str(row.pk) not in sms_service.due_ids()
    assert sms_service.send(row.pk) == SmsStatus.FAILED_PERMANENT
    assert len(calls) == 1


@pytest.mark.notifications
def test_a_wrong_key_stops_the_retrying_and_tells_the_administrator(
    settings, monkeypatch, django_capture_on_commit_callbacks
):
    """A wrong key cannot be fixed by trying again: the row stops and one alert goes out."""
    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    settings.SMS_API_USER = "shibly"
    settings.SMS_API_KEY = API_KEY
    settings.SMS_LOW_CREDIT_ALERT_EMAIL = "admin@dscc.local"

    def _http(url, **kwargs):
        return _error("Wrong username or API-Key")

    monkeypatch.setattr(providers_module.requests, "post", _http)
    row = _row()
    with django_capture_on_commit_callbacks(execute=True):
        assert sms_service.send(row.pk) == SmsStatus.FAILED_PROVIDER
    row.refresh_from_db()
    assert row.status == SmsStatus.FAILED_PROVIDER
    assert str(row.pk) not in sms_service.due_ids()

    # the administrator is told by e-mail and in the app
    assert any("admin@dscc.local" in m.to for m in mail.outbox)
    body = "".join(str(m.body) for m in mail.outbox)
    assert "Wrong username or API-Key" in body
    assert API_KEY not in body  # the key never leaves the environment


@pytest.mark.notifications
def test_the_provider_fault_alert_is_sent_at_most_once_an_hour(
    settings, monkeypatch, django_capture_on_commit_callbacks
):
    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    settings.SMS_API_USER = "shibly"
    settings.SMS_API_KEY = API_KEY
    settings.SMS_LOW_CREDIT_ALERT_EMAIL = "admin@dscc.local"

    def _http(url, **kwargs):
        return _error("You do not have enough SMS credit")

    monkeypatch.setattr(providers_module.requests, "post", _http)
    first = _row()
    with django_capture_on_commit_callbacks(execute=True):
        sms_service.send(first.pk)
    assert len(mail.outbox) == 1
    second = _row()
    with django_capture_on_commit_callbacks(execute=True):
        sms_service.send(second.pk)
    assert len(mail.outbox) == 1  # the second fault within the hour is not told again
    # but an hour after the last alert it is
    EventLog.objects.filter(code="sms.provider_fault").update(
        at=timezone.now() - timedelta(hours=2)
    )
    third = _row()
    with django_capture_on_commit_callbacks(execute=True):
        sms_service.send(third.pk)
    assert len(mail.outbox) == 2


@pytest.mark.notifications
def test_without_an_alert_address_nobody_is_mailed(
    settings, monkeypatch, django_capture_on_commit_callbacks
):
    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    settings.SMS_API_USER = "shibly"
    settings.SMS_API_KEY = API_KEY
    settings.SMS_LOW_CREDIT_ALERT_EMAIL = ""

    def _http(url, **kwargs):
        return _error("Wrong username or API-Key")

    monkeypatch.setattr(providers_module.requests, "post", _http)
    row = _row()
    with django_capture_on_commit_callbacks(execute=True):
        sms_service.send(row.pk)
    assert not mail.outbox
    row.refresh_from_db()
    assert row.status == SmsStatus.FAILED_PROVIDER  # the row still says what happened


def test_the_otp_row_is_marked_and_keeps_no_code_once_sent():
    """XR-4: the row is marked ``is_otp`` and, once sent, no longer holds the code at all (the
    retry case is in ``test_an_otp_row_keeps_its_text_while_a_retry_is_pending…``)."""
    from apps.iam import otp

    otp.issue(purpose="SIGNUP", channel="SMS", target="+8801712345678")
    row = SmsMessage.objects.get(is_otp=True)
    assert row.text == ""  # sent: nothing left to retry, so nothing is kept
    assert row.to_number == "+8801712345678"
    assert row.is_otp is True


def test_the_sweep_only_takes_the_rows_whose_time_has_come(settings):
    now = timezone.now()
    due = _row(next_attempt_at=now - timedelta(seconds=1))
    later = _row(next_attempt_at=now + timedelta(minutes=5))
    sent = _row(status=SmsStatus.SENT)
    ids = sms_service.due_ids()
    assert str(due.pk) in ids
    assert str(later.pk) not in ids
    assert str(sent.pk) not in ids


def test_the_event_message_and_the_outbox_row_never_disagree(admin, world, app, settings, seeded):
    """The event's delivery log mirrors the outbox row."""
    from apps.core import events
    from apps.notify import matrix, services
    from apps.notify.models import Message

    app.applicant_person.mobile = "01712344521"
    app.applicant_person.save()
    matrix.set_cell(
        actor=admin,
        event_code="application.approved",
        audience="APPLICANT",
        channels=["SMS"],
    )
    settings.SMS_PROVIDER = "mock"
    log = events.emit("application.approved", payload={"application_id": app.pk})
    services.handle_event(log.pk)
    message = Message.objects.get(event=log, channel="SMS")
    services.send(message.pk)
    message.refresh_from_db()
    row = sms_service.outbox_row_for(message)
    assert row is not None
    assert row.status == SmsStatus.SENT
    assert message.status == "SENT"
    assert message.sent_at is not None


# ------------------------------------------------------------------ XR-4: no code left in the log


def test_a_sent_otp_row_keeps_no_code_but_an_event_row_keeps_its_text(settings):
    """The one-time code (or a set-password link) is erased from the outbox once the row is final;
    an event text is kept (the log shows it). Fails if ``_scrub`` is removed."""
    settings.SMS_PROVIDER = "mock"
    otp = sms_service.queue(to_number="+8801712345678", text="Code 482913.", is_otp=True)
    event = sms_service.queue(to_number="+8801712345678", text="App approved.")
    assert otp is not None and event is not None
    otp.refresh_from_db()
    event.refresh_from_db()
    assert otp.status == SmsStatus.SENT and otp.is_otp
    assert otp.text == ""
    assert "482913" not in otp.text
    assert "approved" in event.text


def test_an_otp_row_keeps_its_text_while_a_retry_is_pending_and_loses_it_after(
    settings, monkeypatch
):
    settings.SMS_PROVIDER = "sendmysms"
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    settings.SMS_API_USER = "shibly"
    settings.SMS_API_KEY = API_KEY
    answers = [requests.Timeout("too slow"), _error("Incorrect phone number")]

    def _http(url, **kwargs):
        reply = answers.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(providers_module.requests, "post", _http)
    row = _row(text="DSCC: code 482913", is_otp=True)
    assert sms_service.send(row.pk) == SmsStatus.PENDING
    row.refresh_from_db()
    assert row.text == "DSCC: code 482913"  # the retry still needs it
    row.next_attempt_at = timezone.now() - timedelta(seconds=1)
    row.save(update_fields=["next_attempt_at"])
    assert sms_service.send(row.pk) == SmsStatus.FAILED_PERMANENT
    row.refresh_from_db()
    assert row.text == ""


def test_a_switched_off_sms_creates_no_message_that_says_sent(admin, world, app, settings, seeded):
    """XR-4: with ``SMS_ENABLED`` off, no SMS ``Message`` exists at all (before: it was marked
    SENT for a text that never went out)."""
    from apps.core import events, settings_store
    from apps.notify import matrix, services
    from apps.notify.models import Message

    app.applicant_person.mobile = "01712344521"
    app.applicant_person.save()
    matrix.set_cell(
        actor=admin, event_code="application.approved", audience="APPLICANT", channels=["SMS"]
    )
    settings.SMS_PROVIDER = "mock"
    settings_store.save_current("SMS_ENABLED", False, group="system")
    log = events.emit("application.approved", payload={"application_id": app.pk})
    services.handle_event(log.pk)
    assert not Message.objects.filter(event=log, channel="SMS").exists()
    assert not SmsMessage.objects.filter(event=log).exists()


def test_the_fault_alert_hour_is_counted_from_now_not_from_the_row(settings):
    """XR-4: an old row failing now is judged against the clock, so a fresh alert an hour and a
    half ago does not silence a new outage, and one ten minutes ago does."""
    old = _row(status=SmsStatus.PENDING)
    SmsMessage.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=3))
    old.refresh_from_db()

    def alerts() -> int:
        return EventLog.objects.filter(code=sms_service.FAULT_ALERT_EVENT).count()

    sms_service._alert_fault(old)
    assert alerts() == 1
    sms_service._alert_fault(old)  # inside the hour: silent, although the row is 3 days old
    assert alerts() == 1
    EventLog.objects.filter(code=sms_service.FAULT_ALERT_EVENT).update(
        at=timezone.now() - timedelta(minutes=90)
    )
    sms_service._alert_fault(old)
    assert alerts() == 2


def test_the_startup_check_refuses_an_unknown_provider_http_and_the_mock_in_production():
    from integrations.sms import validate_sms_mode

    with pytest.raises(ValueError):
        validate_sms_mode("sendmysm")
    with pytest.raises(ValueError):
        validate_sms_mode("mock", allow_mock=False)
    validate_sms_mode("mock", allow_mock=True)


def test_the_gateway_url_must_be_https(settings):
    from integrations.sms import validate_sms_mode

    settings.SMS_API_USER = "u"
    settings.SMS_API_KEY = "k"
    settings.SMS_API_URL = "http://sendmysms.net/api.php"
    with pytest.raises(ValueError, match="https"):
        validate_sms_mode("sendmysms")
    settings.SMS_API_URL = "https://sendmysms.net/api.php"
    validate_sms_mode("sendmysms")


def test_the_prefix_follows_the_city_code_unless_it_is_set(settings, monkeypatch):
    """X10.3 audit (X2.5): every message started "DSCC:" whatever the city was."""
    from types import SimpleNamespace

    from apps.core import city
    from integrations.sms import text

    monkeypatch.setattr(city, "get_city", lambda: SimpleNamespace(code="CCC"))
    settings.SMS_SENDER_PREFIX = None
    assert text.fit("Fee due") == "CCC: Fee due"
    settings.SMS_SENDER_PREFIX = "XYZ"
    assert text.fit("Fee due") == "XYZ: Fee due"
    settings.SMS_SENDER_PREFIX = ""
    assert text.fit("Fee due") == "Fee due"
