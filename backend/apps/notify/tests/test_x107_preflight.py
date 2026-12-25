"""X10.7: the SMS preflight (it never shows the key) and the sweep's heartbeat."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.core import health, settings_store
from apps.core.demo_data.numbers import demo_mobile
from apps.notify import preflight
from apps.notify import sms as sms_service
from apps.notify.enums import SmsStatus
from apps.notify.models import SmsMessage
from apps.notify.tasks import dispatch_due_sms

pytestmark = pytest.mark.django_db

API_KEY = "super-secret-key-do-not-print"
API_SECRET = "even-more-secret-do-not-print"


@pytest.fixture
def ready(settings, monkeypatch):
    """A complete setup: the gateway reachable, the worker answering, a fresh sweep."""
    settings.SMS_PROVIDER = "cloudxino"
    settings.SMS_API_URL = "https://sms.cloudxino.com/api/v1/sms/send"
    settings.SMS_API_KEY = API_KEY
    settings.SMS_API_SECRET = API_SECRET
    settings.SMS_LOW_CREDIT_ALERT_EMAIL = "ops@dscc.local"
    settings.SMS_ONLY_TO = ""
    monkeypatch.setattr(preflight, "reach", lambda host, port: "")
    monkeypatch.setattr(health, "check_celery", lambda: None)
    cache.delete(sms_service.SWEEP_KEY)
    sms_service.mark_sweep()
    yield settings
    cache.delete(sms_service.SWEEP_KEY)


def _run() -> tuple[str, str, bool]:
    out, err = StringIO(), StringIO()
    try:
        call_command("sms_preflight", stdout=out, stderr=err)
    except CommandError:
        return out.getvalue(), err.getvalue(), False
    return out.getvalue(), err.getvalue(), True


def test_a_complete_setup_is_ready_and_the_key_is_not_printed(ready):
    out, err, ok = _run()
    assert ok, err
    assert "ready for the live checks" in out
    assert "set (not shown)" in out
    assert API_KEY not in out + err and API_SECRET not in out + err


def test_the_key_is_hidden_in_a_url_and_in_an_answer_of_the_gateway(ready):
    ready.SMS_API_URL = f"https://user:{API_KEY}@sms.cloudxino.com/api/v1/sms/send?key={API_KEY}"
    SmsMessage.objects.create(
        to_number="+8801712345678",
        text="hello",
        status=SmsStatus.FAILED_PROVIDER,
        error=f"unauthorized: {API_KEY} {API_SECRET}",
    )
    out, err, _ok = _run()
    assert API_KEY not in out + err and API_SECRET not in out + err
    assert "https://sms.cloudxino.com/api/v1/sms/send" in out
    assert "unauthorized: [key] [secret]" in out
    assert "1712345678" not in out  # statuses only, no phone numbers


def test_each_missing_piece_is_named(ready, monkeypatch):
    ready.SMS_PROVIDER = "mock"
    ready.SMS_API_KEY = ready.SMS_API_SECRET = ""
    settings_store.save_current("SMS_ENABLED", False, group="system")
    monkeypatch.setattr(preflight, "reach", lambda host, port: "TimeoutError")

    def _no_worker() -> None:
        raise RuntimeError("no celery worker answered")

    monkeypatch.setattr(health, "check_celery", _no_worker)
    cache.delete(sms_service.SWEEP_KEY)
    _out, err, ok = _run()
    assert not ok
    for words in (
        "SMS_PROVIDER is 'mock'",
        "SMS_API_KEY is empty",
        "SMS_API_SECRET is empty",
        "SMS_ENABLED is off",
        "Cannot reach sms.cloudxino.com:443",
        "No Celery worker answered",
        "sweep has not run",
    ):
        assert words in err


def test_an_old_sweep_and_a_worker_on_another_provider_are_problems(ready):
    cache.set(
        sms_service.SWEEP_KEY,
        {"at": timezone.now() - timedelta(minutes=5), "provider": "cloudxino"},
    )
    assert any("sweep has not run" in p for p in preflight.run().problems)
    cache.set(sms_service.SWEEP_KEY, {"at": timezone.now(), "provider": "mock"})
    assert any("The worker runs with" in p for p in preflight.run().problems)


def test_the_sweep_leaves_its_mark(settings):
    cache.delete(sms_service.SWEEP_KEY)
    dispatch_due_sms()
    seen = sms_service.last_sweep()
    assert seen is not None
    assert seen["provider"] == settings.SMS_PROVIDER


def test_only_to_keeps_every_other_number_from_the_real_gateway(settings, monkeypatch):
    monkeypatch.setattr("apps.notify.tasks.send_sms.delay", lambda row_id: None)
    settings.SMS_PROVIDER = "cloudxino"
    settings.SMS_ONLY_TO = "01712345678"
    assert sms_service.queue(to_number="+8801812345678", text="hello") is None
    assert sms_service.queue(to_number="+8801712345678", text="hello") is not None
    assert SmsMessage.objects.count() == 1


def test_a_list_with_no_readable_number_allows_nobody_and_the_mock_ignores_it(settings):
    settings.SMS_ONLY_TO = "12345"
    settings.SMS_PROVIDER = "cloudxino"
    assert not sms_service.allowed("+8801712345678")
    settings.SMS_PROVIDER = "mock"
    assert sms_service.allowed("+8801712345678")


def test_the_preflight_names_the_listed_numbers_by_their_last_digits(ready):
    ready.SMS_ONLY_TO = "01712345678, 12345"
    report = preflight.run()
    assert ("SMS_ONLY_TO", "…678") in report.lines
    assert any("no mobile number" in p for p in report.problems)


def test_the_test_suite_can_never_reach_the_real_gateway(settings):
    """Whatever the developer's .env says, tests run on the mock and without the key."""
    assert settings.SMS_PROVIDER == "mock"
    assert settings.SMS_API_KEY == ""
    assert settings.SMS_API_SECRET == ""


def test_a_development_install_never_texts_an_invented_demo_number(settings):
    """Demo data seeded on a development build, then a real gateway: still no text to it."""
    settings.SMS_PROVIDER = "cloudxino"
    settings.SMS_ONLY_TO = ""
    settings.ALLOW_DEMO_SEED = False
    settings.DEBUG = True
    assert not sms_service.allowed(demo_mobile(7))
