"""X8.2: the one-time code of the registration — by SMS or by e-mail, the channel the citizen
chose, ten minutes, five tries, one code open at a time.

The rules are the ones the prompt fixes: 6 digits, 10 minutes, 5 wrong tries, a resend not
before 60 seconds, 5 codes an hour per contact and per address, and the old code is dead as
soon as a new one is asked for.
"""

import re
import secrets
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.iam import otp
from apps.iam.models import Otp

pytestmark = pytest.mark.django_db

CODE = "/api/v1/public/citizen/code/"
SIGNUP = "/api/v1/public/citizen/signup/"
RESET = "/api/v1/public/citizen/password-reset/"
GOOD = f"Aa1-{secrets.token_hex(8)}"
PHONE = "01712345678"
PHONE_E164 = "+8801712345678"


@pytest.fixture(autouse=True)
def _pepper(settings):
    settings.PII_HASH_PEPPER = "test-pepper"


def _code_in_mail(index: int = -1) -> str:
    found = re.search(r"\b(\d{6})\b", str(mail.outbox[index].body))
    assert found
    return found.group(1)


def _age_codes(seconds: int) -> None:
    Otp.objects.update(created_at=timezone.now() - timedelta(seconds=seconds))


# ----------------------------------------------------------------------- the SMS text


def test_the_sms_text_is_the_short_english_shape():
    """The prompt fixes the text: ``DSCC: OTP 482913. Valid 10 min. Do not share.``"""
    otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    body = str(mail.outbox[-1].body)
    assert body.startswith("DSCC: OTP ")
    assert re.search(r"\b\d{6}\b", body)
    assert "Valid 10 min" in body
    assert "Do not share" in body
    assert len(body) <= 60


def test_the_reset_code_by_sms_says_it_is_a_reset():
    otp.issue(purpose="RESET", channel="SMS", target=PHONE_E164)
    body = str(mail.outbox[-1].body)
    assert "Password reset OTP" in body
    assert len(body) <= 60


def test_the_code_is_never_cut_in_the_middle():
    """A cut code is a code the citizen cannot type: the numbers stay whole."""
    otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    body = str(mail.outbox[-1].body)
    codes = re.findall(r"\b\d{6}\b", body)
    assert len(codes) == 1  # exactly one six-digit run, not a half one


def test_the_email_code_still_goes_by_email_with_its_own_text():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")
    msg = mail.outbox[-1]
    assert msg.to == ["a@example.com"]
    assert "sign-up code" in msg.body or "নিবন্ধনের কোড" in msg.body


# ----------------------------------------------------------------------- the channel choice


def test_the_citizen_chooses_sms_and_the_code_goes_by_sms(api_client):
    resp = api_client.post(
        CODE, {"contact": PHONE, "purpose": "SIGNUP", "channel": "SMS"}, format="json"
    )
    assert resp.status_code == 202
    assert Otp.objects.get().channel == "SMS"
    assert mail.outbox[-1].subject.startswith("SMS to +8801712345678")


def test_the_citizen_chooses_email_and_the_code_goes_by_email(api_client):
    resp = api_client.post(
        CODE, {"contact": "a@example.com", "purpose": "SIGNUP", "channel": "EMAIL"}, format="json"
    )
    assert resp.status_code == 202
    assert Otp.objects.get().channel == "EMAIL"
    assert mail.outbox[-1].to == ["a@example.com"]


def test_an_email_typed_with_sms_chosen_is_refused(api_client):
    """The choice is honoured: a mobile number cannot be sent to by e-mail, and an e-mail
    address cannot be sent to by text."""
    resp = api_client.post(
        CODE, {"contact": "a@example.com", "purpose": "SIGNUP", "channel": "SMS"}, format="json"
    )
    assert resp.status_code == 422 and resp.json()["code"] == "CONTACT_INVALID"
    assert not Otp.objects.exists()


def test_a_mobile_typed_with_email_chosen_is_refused(api_client):
    resp = api_client.post(
        CODE, {"contact": PHONE, "purpose": "SIGNUP", "channel": "EMAIL"}, format="json"
    )
    assert resp.status_code == 422 and resp.json()["code"] == "CONTACT_INVALID"


def test_the_sign_up_sends_the_channel_it_was_asked_for(api_client, kc):
    """The code asked for by SMS is the one that opens the account."""
    api_client.post(CODE, {"contact": PHONE, "purpose": "SIGNUP", "channel": "SMS"}, format="json")
    code = _code_in_mail()
    resp = api_client.post(
        SIGNUP,
        {
            "contact": PHONE,
            "channel": "SMS",
            "code": code,
            "password": GOOD,
            "full_name_bn": "ক",
        },
        format="json",
    )
    assert resp.status_code == 201 and resp.json()["login"] == PHONE


def test_the_channel_is_not_guessed_when_the_citizen_did_not_choose(api_client):
    """Without a choice the contact decides, as before (the old behaviour)."""
    api_client.post(CODE, {"contact": PHONE, "purpose": "SIGNUP"}, format="json")
    assert Otp.objects.get().channel == "SMS"
    api_client.post(CODE, {"contact": "b@example.com", "purpose": "SIGNUP"}, format="json")
    assert Otp.objects.filter(channel="EMAIL").exists()


# ----------------------------------------------------------------------- one code at a time


def test_a_new_code_kills_the_old_one():
    """The code the citizen already typed cannot be used after a resend."""
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")
    old = _code_in_mail()
    _age_codes(61)
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")
    new = _code_in_mail()
    assert old != new
    with pytest.raises(BusinessRuleError) as e:
        otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@example.com", code=old)
    assert e.value.code == "OTP_INVALID"
    otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@example.com", code=new)


def test_a_new_code_of_another_purpose_does_not_kill_this_one():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")
    code = _code_in_mail()
    _age_codes(61)
    otp.issue(purpose="RESET", channel="EMAIL", target="a@example.com")
    otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@example.com", code=code)


def test_a_new_code_of_another_contact_does_not_kill_this_one():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")
    code = _code_in_mail()
    _age_codes(61)
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="b@example.com")
    otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@example.com", code=code)


def test_a_handover_code_keeps_its_own_code():
    """A handover code belongs to its handover, so a second one does not kill it (X8.2).

    The rule "one open code per contact and purpose" covers the purposes where a resend *replaces*
    the older code (sign-up, reset, adding a contact). A handover is checked against its own row
    (``verify_id``), so two vehicles handed over to the same person keep two codes and each one
    is still usable.
    """
    first_row = otp.issue(purpose="HANDOVER", channel="SMS", target=PHONE_E164)
    first = _code_in_mail()
    _age_codes(61)
    second_row = otp.issue(purpose="HANDOVER", channel="SMS", target=PHONE_E164)
    second = _code_in_mail()
    assert first != second
    # both are still open: neither is consumed by the other
    assert Otp.objects.filter(purpose="HANDOVER", consumed_at__isnull=True).count() == 2
    # each handover is checked against its own row, so both codes work
    otp.verify_id(otp_id=first_row.pk, purpose="HANDOVER", code=first)
    otp.verify_id(otp_id=second_row.pk, purpose="HANDOVER", code=second)


# ----------------------------------------------------------------------- the limits


def test_the_code_lives_ten_minutes():
    row = otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    assert abs((row.expires_at - row.created_at).total_seconds() - 600) < 2


def test_a_code_of_eleven_minutes_is_refused():
    otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    code = _code_in_mail()
    Otp.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    with pytest.raises(BusinessRuleError) as e:
        otp.verify(purpose="SIGNUP", channel="SMS", target=PHONE_E164, code=code)
    assert e.value.code == "OTP_INVALID"


def test_five_wrong_tries_kill_the_code():
    otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    code = _code_in_mail()
    for _ in range(5):
        with pytest.raises(BusinessRuleError):
            otp.verify(purpose="SIGNUP", channel="SMS", target=PHONE_E164, code="000000")
    assert Otp.objects.get().attempts == 5
    with pytest.raises(BusinessRuleError):
        otp.verify(purpose="SIGNUP", channel="SMS", target=PHONE_E164, code=code)


def test_a_resend_inside_sixty_seconds_is_refused():
    otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    with pytest.raises(BusinessRuleError) as e:
        otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    assert e.value.code == "OTP_TOO_SOON"
    _age_codes(61)
    otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)  # now it is allowed


def test_five_codes_an_hour_to_one_phone():
    """A phone has its own cap: every text message costs the operator money."""
    for _ in range(5):
        _age_codes(61)
        otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    _age_codes(61)
    with pytest.raises(BusinessRuleError) as e:
        otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    assert e.value.code == "OTP_RATE_LIMIT"


def test_the_phone_cap_does_not_stop_the_email_codes():
    for _ in range(5):
        _age_codes(61)
        otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    _age_codes(61)
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")  # fine


def test_five_codes_an_hour_from_one_address():
    for i in range(5):
        otp.issue(purpose="SIGNUP", channel="EMAIL", target=f"u{i}@example.com", ip="203.0.113.9")
    with pytest.raises(BusinessRuleError) as e:
        otp.issue(purpose="SIGNUP", channel="EMAIL", target="u9@example.com", ip="203.0.113.9")
    assert e.value.code == "OTP_RATE_LIMIT"


# ----------------------------------------------------------------------- what is stored


def test_the_code_is_stored_hashed_and_never_in_full():
    row = otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    code = _code_in_mail()
    assert code not in row.code_hash
    assert row.code_hash and len(row.code_hash) == 64
    assert row.target_hash != PHONE_E164  # the contact is hashed too


def test_the_contact_is_kept_in_full_for_the_officer_to_see():
    """ADR-X01: no masking. The code stays hidden, the contact does not."""
    row = otp.issue(purpose="SIGNUP", channel="SMS", target=PHONE_E164)
    assert row.target_hint == PHONE_E164


# ----------------------------------------------------------------------- the neutral answer


def test_the_answer_is_the_same_whether_or_not_the_account_exists(api_client, kc):
    """A contact with an account is told to sign in; an unknown one gets a code. The **answer**
    is the same either way, so an attacker cannot learn which numbers are registered."""
    from apps.iam.models import User

    api_client.post(CODE, {"contact": PHONE, "purpose": "SIGNUP", "channel": "SMS"}, format="json")
    created = api_client.post(
        SIGNUP,
        {
            "contact": PHONE,
            "channel": "SMS",
            "code": _code_in_mail(),
            "password": GOOD,
            "full_name_bn": "ক",
        },
        format="json",
    )
    assert created.status_code == 201
    sent = len(mail.outbox)
    _age_codes(120)
    known = api_client.post(
        CODE, {"contact": PHONE, "purpose": "SIGNUP", "channel": "SMS"}, format="json"
    )
    unknown = api_client.post(
        CODE, {"contact": "01812345678", "purpose": "SIGNUP", "channel": "SMS"}, format="json"
    )
    assert known.status_code == unknown.status_code == 202
    assert set(known.json()) == set(unknown.json()) == {"contact_hint"}
    assert len(mail.outbox) == sent + 1  # only the unknown number got a code
    assert User.objects.filter(phone=PHONE_E164).count() == 1


# --------------------------------------------------------------- the rules, for the app (M3.1)


def test_the_rules_of_a_code_come_from_the_settings(client, settings):
    settings.OTP_RESEND_SECONDS = 45
    settings.OTP_TTL_MINUTES = 7
    body = client.get(CODE).json()
    assert body["code_length"] == settings.OTP_LENGTH
    assert (body["resend_seconds"], body["valid_minutes"]) == (45, 7)
    assert body["password_rule_bn"] and "12" in body["password_rule_en"]
    assert not Otp.objects.exists()  # reading them sends nothing


def test_reading_the_rules_does_not_use_up_the_code_requests(client, monkeypatch):
    from apps.iam.throttles import SignupIPThrottle

    def used(*args, **kwargs):
        raise AssertionError("the sign-up limit was counted")

    monkeypatch.setattr(SignupIPThrottle, "allow_request", used)
    assert client.get(CODE).status_code == 200


def test_the_bangla_text_writes_the_minutes_in_bangla_digits():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")
    body = str(mail.outbox[-1].body)
    assert "১০ মিনিট" in body and "10 মিনিট" not in body
    assert _code_in_mail()  # the code itself stays as it is typed
