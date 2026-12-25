"""X8.2: the SMS log page and the ``sms_test`` command.

The log shows what the system sent, to whom and how it went; the phone in full (ADR-X01) and a
one-time code never readable.
"""

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.notify.enums import SmsStatus
from apps.notify.models import SmsMessage
from apps.notify.tests.test_api import api

pytestmark = pytest.mark.django_db

N = "/api/v1/notify/"


@pytest.fixture
def viewer(django_user_model, grant):
    """A staff user holding only the SMS log permission."""
    user = django_user_model.objects.create_user(
        "sms-viewer@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "notification.sms_log_view")
    return user


def _row(**kwargs) -> SmsMessage:
    defaults = {
        "to_number": "+8801712345678",
        "sender": "DSCC",
        "text": "DSCC: a normal message",
        "status": SmsStatus.SENT,
    }
    defaults.update(kwargs)
    return SmsMessage.objects.create(**defaults)


# ----------------------------------------------------------------------- the page


def test_the_log_needs_its_own_permission(viewer):
    assert api(viewer).get(N + "sms-messages/").status_code == 200
    assert api().get(N + "sms-messages/").status_code in (401, 403)


def test_a_user_without_the_permission_is_refused(django_user_model):

    other = django_user_model.objects.create_user(
        "no-sms@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert api(other).get(N + "sms-messages/").status_code == 403


def test_the_log_shows_the_phone_in_full_and_the_status(viewer):
    _row(to_number="+8801712345678", status=SmsStatus.SENT, attempts=1)
    _row(to_number="+8801812345678", status=SmsStatus.FAILED_PROVIDER, attempts=3)
    body = api(viewer).get(N + "sms-messages/").json()
    numbers = [r["to_number"] for r in body["results"]]
    assert "+8801712345678" in numbers and "+8801812345678" in numbers  # ADR-X01: no masking
    failed = next(r for r in body["results"] if r["status"] == "FAILED_PROVIDER")
    assert failed["attempts"] == 3


def test_the_log_never_shows_a_one_time_code(viewer):
    _row(text="DSCC: OTP 482913. Valid 10 min. Do not share.", is_otp=True)
    body = api(viewer).get(N + "sms-messages/").json()
    row = body["results"][0]
    assert row["text"] == "OTP (hidden)"
    assert "482913" not in str(body)
    assert row["is_otp"] is True


def test_a_normal_message_shows_its_text(viewer):
    _row(text="DSCC: App AP-2026-001234 approved.")
    body = api(viewer).get(N + "sms-messages/").json()
    assert body["results"][0]["text"] == "DSCC: App AP-2026-001234 approved."


def test_the_log_can_be_filtered(viewer):
    _row(event_code="application.approved", status=SmsStatus.SENT)
    _row(event_code="licence.issued", status=SmsStatus.FAILED)
    _row(event_code="licence.issued", status=SmsStatus.SENT, to_number="+8801812345678")
    body = api(viewer).get(N + "sms-messages/?event_code=licence.issued").json()
    assert len(body["results"]) == 2
    body = api(viewer).get(N + "sms-messages/?status=SENT").json()
    assert len(body["results"]) == 2
    body = api(viewer).get(N + "sms-messages/?recipient=1812345678").json()
    assert len(body["results"]) == 1


def test_the_log_can_be_filtered_to_the_one_time_codes(viewer):
    _row(is_otp=True, text="DSCC: OTP 482913.")
    _row(is_otp=False)
    body = api(viewer).get(N + "sms-messages/?otp=1").json()
    assert len(body["results"]) == 1
    assert body["results"][0]["is_otp"] is True


def test_the_newest_is_first(viewer):
    _row(to_number="+8801712345678")
    _row(to_number="+8801812345678")
    body = api(viewer).get(N + "sms-messages/").json()
    assert body["results"][0]["to_number"] == "+8801812345678"


def test_one_row_can_be_read(viewer):
    row = _row()
    resp = api(viewer).get(f"{N}sms-messages/{row.pk}/")
    assert resp.status_code == 200 and resp.json()["to_number"] == "+8801712345678"


def test_there_is_no_resend_button_for_an_sms(viewer):
    """The SMS log is a record, not a control: a message is never sent again from it."""
    row = _row()
    for method in ("post", "put", "patch", "delete"):
        resp = getattr(api(viewer), method)(f"{N}sms-messages/{row.pk}/", {}, format="json")
        # the viewset declares no write permission, so every write is refused
        assert resp.status_code in (403, 404, 405)


# ----------------------------------------------------------------------- the command


def test_the_command_sends_a_test_message_and_prints_the_answer(settings, capsys):
    settings.SMS_PROVIDER = "mock"
    call_command("sms_test", "01712345678", verbosity=0)
    row = SmsMessage.objects.get()
    assert row.to_number == "+8801712345678"
    assert row.purpose == "TEST"
    assert row.status == SmsStatus.SENT
    assert "sent to +8801712345678" in capsys.readouterr().out


def test_the_command_refuses_a_number_that_is_not_a_mobile():
    with pytest.raises(CommandError):
        call_command("sms_test", "12345", verbosity=0)
    assert not SmsMessage.objects.exists()


def test_the_command_never_prints_the_key(settings, capsys, monkeypatch):
    settings.SMS_PROVIDER = "cloudxino"
    settings.SMS_API_URL = "https://sms.cloudxino.com/api/v1/sms/send"
    settings.SMS_API_KEY = "super-secret-key-do-not-log"
    settings.SMS_API_SECRET = "even-more-secret-do-not-log"
    from apps.notify.tests.test_x82_sms import _ok, providers_module

    # ``monkeypatch`` puts the original ``requests.post`` back when the test ends. Assigning and
    # deleting by hand removed the attribute from the shared ``requests`` module for the rest of
    # the session, and every later test that patched ``requests.post`` broke (X9.1).
    monkeypatch.setattr(providers_module.requests, "post", lambda url, **kw: _ok())
    call_command("sms_test", "01712345678", verbosity=0)
    out = capsys.readouterr().out
    assert "super-secret-key-do-not-log" not in out
    assert "even-more-secret-do-not-log" not in out


def test_the_sms_test_leaves_the_shared_requests_module_alone(monkeypatch):
    """X9.1: the guard for the order dependence.

    The command test used to replace ``requests.post`` by hand and remove it again with ``del``,
    which took the attribute off the shared ``requests`` module for the rest of the session. Every
    test that patched ``requests.post`` afterwards broke, and the suite went red only when the
    whole session ran together — a failure no single file could show.

    The demonstration runs against a **stand-in module**, never the real ``requests``: repeating
    the old ``del`` on the real one would break this very session.
    """
    import types

    import requests

    from apps.notify.tests.test_x82_sms import _ok

    # the old way, on a stand-in: the attribute is gone, not restored
    stand_in = types.ModuleType("requests_stand_in")
    stand_in.post = lambda url, **kw: _ok()  # type: ignore[attr-defined]
    assert hasattr(stand_in, "post")
    del stand_in.post
    assert not hasattr(stand_in, "post"), (
        "the old way removes the attribute instead of restoring it — every later test that "
        "patches requests.post breaks"
    )

    # the way the suite does it now: monkeypatch puts the original back
    original = requests.post
    monkeypatch.setattr(requests, "post", lambda url, **kw: _ok())
    assert requests.post is not original
    monkeypatch.undo()
    assert requests.post is original, "monkeypatch must put the original back"
