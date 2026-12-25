"""X10.3 audit, block A5 (X8.2): the SMS test command and the provider's last cut.

1. ``sms_test`` read the outbox row right after ``queue`` handed it to the worker, so outside the
   eager tests it reported PENDING as a refusal and exited non-zero.
2. The real adapter cut every text to ``SMS_MAX_CHARS`` again, so the set-password SMS (allowed
   up to ``SMS_LINK_MAX_CHARS``) lost its URL.
"""

import pytest
from django.core.management import call_command

from apps.notify import sms as sms_service
from apps.notify.enums import SmsStatus
from apps.notify.models import SmsMessage

pytestmark = pytest.mark.django_db


def test_the_command_sends_itself_when_no_worker_took_the_row(settings, capsys, monkeypatch):
    settings.SMS_PROVIDER = "mock"
    settings.SMS_TIMEOUT_SECONDS = 1
    # the broker is up but no worker picks the row: it stays PENDING after ``queue``
    monkeypatch.setattr(sms_service, "_dispatch", lambda row_id: None)
    from apps.notify.management.commands import sms_test

    ticks = iter(range(0, 1000, 10))  # every look at the clock is 10 s later: no real wait
    monkeypatch.setattr(sms_test.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(sms_test.time, "sleep", lambda s: None)
    call_command("sms_test", "01712345678", verbosity=0)
    row = SmsMessage.objects.get()
    assert row.status == SmsStatus.SENT
    assert "sent to +8801712345678" in capsys.readouterr().out


def test_the_provider_keeps_a_link_text_whole(settings):
    from integrations.sms.providers import CloudXinoSender

    settings.SMS_MAX_CHARS = 60
    settings.SMS_LINK_MAX_CHARS = 300
    link = "https://example.org/citizen/set-password/" + "a" * 40
    text = f"Set your password: {link}"
    assert len(text) > 60
    assert CloudXinoSender()._text(text) == text
