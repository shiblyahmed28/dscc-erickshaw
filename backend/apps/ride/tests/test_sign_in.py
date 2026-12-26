"""RD1.2: sign-in with a code, the app's own tokens, the rider's profile (ADR-RD-01)."""

import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.iam.models import Otp
from apps.notify.models import SmsMessage
from apps.ride import tokens
from apps.ride.account_models import RideAccount, RideRefreshToken

pytestmark = pytest.mark.django_db
A = "/api/v1/ride/"
MOBILE, PHONE = "01712000001", "phone-00000001"


@pytest.fixture(autouse=True)
def _on(ride_on, monkeypatch):
    """The module is on, and the texts go to a list: the outbox erases a sent code."""


@pytest.fixture
def texts(monkeypatch):
    sent = []
    from apps.notify import sms

    monkeypatch.setattr(sms, "queue", lambda **kw: sent.append(kw))
    return sent


def code_in(texts):
    found = re.search(r"\b(\d{6})\b", texts[-1]["text"])
    assert found
    return found.group(1)


def ask(mobile=MOBILE):
    return APIClient().post(f"{A}auth/otp/start/", {"mobile": mobile}, format="json")


def verify(code, mobile=MOBILE, device=PHONE):
    body = {"mobile": mobile, "code": code, "device_id": device, "platform": "ANDROID"}
    return APIClient().post(f"{A}auth/otp/verify/", body, format="json")


def sign_in(texts, mobile=MOBILE, device=PHONE):
    Otp.objects.update(created_at=timezone.now() - timedelta(hours=2))  # past the resend wait
    assert ask(mobile).status_code == 204
    done = verify(code_in(texts), mobile, device)
    assert done.status_code == 200, done.json()
    return done.json()


def client_of(session):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {session['access_token']}")
    return client


def refresh(token, device=PHONE):
    return APIClient().post(
        f"{A}auth/refresh/", {"refresh_token": token, "device_id": device}, format="json"
    )


def test_a_code_opens_an_account_and_a_second_sign_in_finds_it(texts):
    first = sign_in(texts)
    again = sign_in(texts, device="phone-00000002")
    assert first["account"]["id"] == again["account"]["id"]
    assert RideAccount.objects.get().mobile == "+8801712000001"
    assert client_of(again).get(f"{A}me/").json()["mobile"] == "+8801712000001"


def test_known_unknown_and_blocked_numbers_get_the_same_answer(texts):
    account = RideAccount.objects.create(mobile="+8801712000002", status="BLOCKED")
    answers = [ask(MOBILE), ask("01712000002")]
    assert [(a.status_code, a.content) for a in answers] == [(204, b""), (204, b"")]
    refused = verify(code_in(texts), "01712000002")
    assert (refused.status_code, refused.json()["code"]) == (403, "RIDE_ACCOUNT_BLOCKED")
    assert not RideRefreshToken.objects.filter(device__account=account).exists()


def test_a_code_dies_with_time_with_tries_and_with_use(texts, settings):
    ask()
    code = code_in(texts)
    Otp.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert verify(code).json()["code"] == "OTP_INVALID"
    Otp.objects.update(created_at=timezone.now() - timedelta(hours=2))
    ask()
    code = code_in(texts)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(settings.OTP_MAX_ATTEMPTS):
        assert verify(wrong).status_code == 422
    assert verify(code).json()["code"] == "OTP_INVALID"


def test_codes_are_limited_per_mobile(texts):
    assert ask().status_code == 204
    assert ask().json()["code"] == "OTP_TOO_SOON"


def test_the_token_opens_the_ride_api_only(texts):
    client = client_of(sign_in(texts))
    assert client.get(f"{A}me/").status_code == 200
    for path in ("iam/me/", "citizen/me/", "ride/admin/tariffs/", "ride/admin/drivers/"):
        assert client.get(f"/api/v1/{path}").status_code == 401, path


def test_a_portal_session_is_nobody_in_the_app(django_user_model):
    user = django_user_model.objects.create_user("a@b.example", "pw-12345-x", is_superuser=True)
    client = APIClient()
    client.force_login(user)
    assert client.get(f"{A}me/").status_code == 401


def test_a_refresh_token_works_once_and_only_on_its_device(texts):
    session = sign_in(texts)
    assert refresh(session["refresh_token"], "another-phone").status_code == 401
    new = refresh(session["refresh_token"])
    assert new.status_code == 200
    assert new.json()["refresh_token"] != session["refresh_token"]
    assert client_of(new.json()).get(f"{A}me/").status_code == 200


def test_an_old_refresh_token_used_again_ends_the_whole_session(texts):
    session = sign_in(texts)
    new = refresh(session["refresh_token"]).json()
    assert refresh(session["refresh_token"]).status_code == 401
    assert refresh(new["refresh_token"]).status_code == 401  # the thief and the owner alike
    assert client_of(new).get(f"{A}me/").status_code == 401


def test_a_refresh_token_ends_with_its_days(texts):
    session = sign_in(texts)
    RideRefreshToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert refresh(session["refresh_token"]).status_code == 401


def test_sign_out(texts):
    session = sign_in(texts)
    out = APIClient().post(
        f"{A}auth/logout/", {"refresh_token": session["refresh_token"]}, format="json"
    )
    assert out.status_code == 204
    assert refresh(session["refresh_token"]).status_code == 401
    assert client_of(session).get(f"{A}me/").status_code == 401


def test_tokens_are_kept_as_hashes_and_a_foreign_signature_is_refused(texts, settings):
    session = sign_in(texts)
    row = RideRefreshToken.objects.get()
    assert session["refresh_token"] not in (row.token_hash, str(row.family))
    settings.RIDE_JWT_SIGNING_KEY = "another-key-another-key-another-key-0123"
    with pytest.raises(tokens.TokenInvalid):
        tokens.account_of(session["access_token"])


def test_the_profile_and_the_contacts(texts):
    client = client_of(sign_in(texts))
    changed = client.patch(f"{A}me/", {"name": "রহিম", "language": "en"}, format="json").json()
    assert (changed["name"], changed["language"]) == ("রহিম", "en")
    url = f"{A}me/emergency-contacts/"
    before = len(texts)
    made = client.post(url, {"name": "মা", "mobile": "01712000009"}, format="json")
    assert made.status_code == 201
    same = client.post(url, {"name": "মা", "mobile": "০১৭১২০০০০০৯"}, format="json")
    assert (same.status_code, same.json()["code"]) == (409, "RIDE_CONTACT_TAKEN")
    own = client.post(url, {"name": "আমি", "mobile": MOBILE}, format="json")
    assert own.json()["code"] == "RIDE_CONTACT_OWN"
    for n in (10, 11):
        assert client.post(url, {"name": "x", "mobile": f"017120000{n}"}, format="json").json()
    full = client.post(url, {"name": "x", "mobile": "01712000012"}, format="json")
    assert full.json()["code"] == "RIDE_CONTACT_LIMIT"
    assert client.delete(f"{url}{made.json()['id']}/").status_code == 204
    assert client.delete(f"{url}{made.json()['id']}/").status_code == 404
    assert len(texts) >= before


def test_each_contact_gets_one_text_without_the_riders_links(
    texts, django_capture_on_commit_callbacks
):
    client = client_of(sign_in(texts))
    client.patch(f"{A}me/", {"name": "Karim http://x.example 99"}, format="json")
    texts.clear()
    with django_capture_on_commit_callbacks(execute=True):
        client.post(
            f"{A}me/emergency-contacts/", {"name": "Ma", "mobile": "01712000009"}, format="json"
        )
    assert [t["to_number"] for t in texts] == ["+8801712000009"]
    assert "Karim" in texts[0]["text"] and "://" not in texts[0]["text"]


def test_a_deleted_account_keeps_nothing_and_its_number_starts_again(texts):
    session = sign_in(texts)
    client = client_of(session)
    client.post(f"{A}me/emergency-contacts/", {"name": "x", "mobile": "01712000009"},
                format="json")  # fmt: skip
    assert client.delete(f"{A}me/").status_code == 204
    gone = RideAccount.objects.get()
    assert (gone.mobile, gone.name, gone.status) == (None, "", "DELETED")
    assert (gone.status_reason, gone.last_seen_at) == ("", None)
    assert not gone.contacts.exists() and not gone.devices.exists()
    assert client.get(f"{A}me/").status_code == 401
    assert sign_in(texts)["account"]["id"] != session["account"]["id"]


def test_an_officer_finds_blocks_and_reopens_a_rider(texts, staff):
    session = sign_in(texts)
    assert staff().post(f"{A}admin/riders/search/", {}, format="json").status_code == 403
    viewer, officer = staff("ride.view"), staff("ride.view", "ride.manage_riders")
    found = viewer.post(f"{A}admin/riders/search/", {"mobile": MOBILE}, format="json").json()
    assert [r["id"] for r in found["results"]] == [session["account"]["id"]]
    url = f"{A}admin/riders/{session['account']['id']}/"
    assert viewer.post(f"{url}block/", {"reason": "abuse"}, format="json").status_code == 403
    assert officer.post(f"{url}block/", {"reason": ""}, format="json").status_code == 400
    assert officer.post(f"{url}block/", {"reason": "abuse"}, format="json").status_code == 200
    assert client_of(session).get(f"{A}me/").status_code == 401  # at once
    assert refresh(session["refresh_token"]).status_code == 401
    twice = officer.post(f"{url}block/", {"reason": "abuse"}, format="json")
    assert twice.json()["code"] == "RIDE_ACCOUNT_STATE"
    opened = officer.post(f"{url}unblock/", {"reason": "talked"}, format="json").json()
    assert opened["status"] == "ACTIVE"
    session = sign_in(texts)
    ended = officer.post(f"{url}end-sessions/", {"reason": "lost phone"}, format="json")
    assert ended.status_code == 200
    assert client_of(session).get(f"{A}me/").status_code == 401


def test_a_zone_officer_sees_no_riders(texts, staff, zone):
    sign_in(texts)
    limited = staff("ride.view", scope_type="OP_ZONE", scope_ids=[str(zone.pk)])
    assert limited.post(f"{A}admin/riders/search/", {}, format="json").json()["count"] == 0


def test_nobody_signs_in_while_the_module_is_off(texts, setting):
    setting("RIDE_ENABLED", False)
    assert ask().json()["code"] == "RIDE_OFF"
    assert not texts and not SmsMessage.objects.exists()


def test_no_number_code_or_token_is_logged(texts, caplog):
    caplog.set_level("DEBUG")
    session = sign_in(texts)
    refresh(session["refresh_token"])
    for secret in (
        "1712000001", code_in(texts), session["refresh_token"], session["access_token"]
    ):  # fmt: skip
        assert secret not in caplog.text


@pytest.mark.parametrize("key", ["", "too-short"])
def test_production_does_not_start_without_a_signing_key(key, settings):
    env = {
        **os.environ,
        "PII_ENCRYPTION_KEY": "test-only",
        "PII_HASH_PEPPER": "test-only",
        "RIDE_JWT_SIGNING_KEY": key,
    }
    result = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=settings.BASE_DIR, env=env, capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert result.returncode != 0
    assert "ImproperlyConfigured: RIDE_JWT_SIGNING_KEY" in result.stderr


def test_adding_a_contact_again_and_again_texts_a_stranger_once(
    texts, settings, django_capture_on_commit_callbacks
):
    client = client_of(sign_in(texts))
    texts.clear()
    url = f"{A}me/emergency-contacts/"
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(settings.RIDE_STEP_TRIES):
            made = client.post(url, {"name": "x", "mobile": "01712000009"}, format="json")
            assert made.status_code == 201
            client.delete(f"{url}{made.json()['id']}/")
        more = client.post(url, {"name": "x", "mobile": "01712000008"}, format="json")
    assert more.json()["code"] == "RIDE_STEP_LOCKED"
    assert [t["to_number"] for t in texts] == ["+8801712000009"]


def test_many_phones_behind_one_address_sign_in_and_leave_the_portals_count_alone(texts, settings):
    settings.RIDE_OTP_MAX_PER_IP_PER_HOUR = 8
    asked = [ask(f"017120001{n:02d}").status_code for n in range(9)]
    assert asked == [204] * 8 + [422]
    from apps.iam import otp

    ip = Otp.objects.latest("created_at").ip
    otp.issue(purpose="SIGNUP", channel="SMS", target="+8801712000099", ip=ip, send=False)


def test_the_officers_actions_are_in_the_audit_log_and_the_rider_gets_the_hotline(
    texts, staff, setting, django_capture_on_commit_callbacks
):
    from apps.core.models import AuditLog

    setting("CITY_HOTLINE", "০৯৬০২২২২৩৩৩")
    session = sign_in(texts)
    officer = staff("ride.view", "ride.manage_riders")
    texts.clear()
    url = f"{A}admin/riders/{session['account']['id']}/"
    with django_capture_on_commit_callbacks(execute=True):
        for what in ("end-sessions", "block", "unblock"):
            assert officer.post(f"{url}{what}/", {"reason": what}, format="json").status_code == 200
    assert ["blocked. Help: 09602222333" in t["text"] for t in texts] == [True, False]
    rows = AuditLog.objects.filter(entity="ride.account", actor_user=officer.user)
    assert rows.count() == 3
    own = AuditLog.objects.filter(entity="ride.account", entity_id=session["account"]["id"])
    assert own.filter(action="LOGIN").exists()


@pytest.mark.django_db(transaction=True)
def test_a_refresh_on_its_way_does_not_outlive_the_end_of_all_sessions(texts):
    """The refresh waits for the officer's action; then its token is worth nothing."""
    session = sign_in(texts)
    account = RideAccount.objects.get()
    with ThreadPoolExecutor(max_workers=1) as pool:

        def late():
            try:
                return refresh(session["refresh_token"]).status_code
            finally:
                connections.close_all()

        with transaction.atomic():
            RideAccount.objects.select_for_update().get(pk=account.pk)
            answer = pool.submit(late)
            time.sleep(0.5)
            assert not answer.done()  # it waits for the account and not for the token
            tokens.revoke_account(account)
        assert answer.result(timeout=10) == 401
    assert not RideRefreshToken.objects.filter(revoked_at__isnull=True).exists()
