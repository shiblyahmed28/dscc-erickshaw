"""W2.1: citizen accounts by mobile or email, one-time codes, reset, second contact, counter
accounts and the officer relink."""

import re
import secrets
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.iam import contact, otp
from apps.iam.enums import OtpPurpose, UserType
from apps.iam.models import Otp, User
from apps.iam.services import citizen_accounts as accounts
from apps.person.tests.factories import make_person

pytestmark = pytest.mark.django_db

CODE = "/api/v1/public/citizen/code/"
SIGNUP = "/api/v1/public/citizen/signup/"
RESET = "/api/v1/public/citizen/password-reset/"
SETPW = "/api/v1/public/citizen/set-password/"
GOOD = f"Aa1-{secrets.token_hex(8)}"  # a fresh test password per run
OTHER = f"Bb2-{secrets.token_hex(8)}"


@pytest.fixture(autouse=True)
def _pepper(settings):
    settings.PII_HASH_PEPPER = "test-pepper"


def _code_in_mail(index: int = -1) -> str:
    found = re.search(r"\b(\d{6})\b", str(mail.outbox[index].body))
    assert found
    return found.group(1)


def _token_in_mail() -> str:
    found = re.search(r"token=([\w-]+)", str(mail.outbox[-1].body))
    assert found
    return found.group(1)


def _age_codes(seconds: int) -> None:
    Otp.objects.update(created_at=timezone.now() - timedelta(seconds=seconds))


def _signup(client, who: str, *, name: str = "রহিম উদ্দিন", password: str = GOOD):
    assert (
        client.post(CODE, {"contact": who, "purpose": "SIGNUP"}, format="json").status_code == 202
    )
    return client.post(
        SIGNUP,
        {"contact": who, "code": _code_in_mail(), "password": password, "full_name_bn": name},
        format="json",
    )


# ----------------------------------------------------------------------- validators


@pytest.mark.parametrize(
    "raw",
    ["01712345678", "+8801712345678", "8801712345678", "০১৭১২৩৪৫৬৭৮", "017-1234 5678"],
)
def test_every_way_of_writing_a_mobile_gives_the_international_form(raw):
    assert contact.normalise_mobile(raw) == "+8801712345678"


@pytest.mark.parametrize(
    "raw", ["01212345678", "0171234567", "+8801112345678", "abc", "1712345678"]
)
def test_a_wrong_mobile_is_refused(raw):
    with pytest.raises(contact.ContactError) as e:
        contact.normalise_mobile(raw)
    assert e.value.code == "CONTACT_INVALID"


def test_email_is_lowercased_and_disposable_domains_are_refused():
    assert contact.normalise_email(" Rahim@Example.COM ") == "rahim@example.com"
    for bad in ("a@mailinator.com", "a@x.mailinator.com"):
        with pytest.raises(contact.ContactError) as e:
            contact.normalise_email(bad)
        assert e.value.code == "EMAIL_DISPOSABLE"
    with pytest.raises(contact.ContactError):
        contact.normalise_email("not-an-email@")


def test_classify_and_the_placeholder_is_not_a_real_email():
    assert contact.classify("01712345678") == ("SMS", "+8801712345678")
    assert contact.classify("A@b.com") == ("EMAIL", "a@b.com")
    assert not hasattr(contact, "mask")  # no masking (ADR-X01)
    ph = contact.placeholder_email("+8801712345678")
    assert not contact.has_real_email(ph) and contact.has_real_email("a@b.com")


# ----------------------------------------------------------------------- one-time codes


def test_a_code_is_hashed_expires_and_is_used_once():
    row = otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    code = _code_in_mail()
    assert code not in (row.code_hash, row.target_hash, row.target_hint)
    assert row.target_hint == "a@b.com"  # the contact in full (ADR-X01); the code stays hidden
    # X8.2: the code lives ten minutes (OTP_TTL_MINUTES), not five
    assert abs((row.expires_at - row.created_at).total_seconds() - 600) < 2
    otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@b.com", code=code)
    with pytest.raises(BusinessRuleError) as e:  # used up
        otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@b.com", code=code)
    assert e.value.code == "OTP_INVALID"


def test_an_expired_code_is_refused():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    code = _code_in_mail()
    Otp.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    with pytest.raises(BusinessRuleError):
        otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@b.com", code=code)


def test_five_wrong_tries_kill_the_code_even_for_the_right_one():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    code = _code_in_mail()
    for _ in range(5):
        with pytest.raises(BusinessRuleError):
            otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@b.com", code="000000")
    assert Otp.objects.get().attempts == 5  # the tries were kept, not rolled back
    with pytest.raises(BusinessRuleError):
        otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@b.com", code=code)


def test_a_code_is_for_one_purpose_and_one_contact():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    code = _code_in_mail()
    for kwargs in (
        {"purpose": "RESET", "target": "a@b.com"},
        {"purpose": "SIGNUP", "target": "c@d.com"},
    ):
        with pytest.raises(BusinessRuleError):
            otp.verify(channel="EMAIL", code=code, **kwargs)


def test_resend_waits_sixty_seconds_then_five_an_hour_per_contact():
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    with pytest.raises(BusinessRuleError) as e:
        otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    assert e.value.code == "OTP_TOO_SOON" and e.value.status_code == 422
    for _ in range(4):
        _age_codes(61)
        otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    _age_codes(61)
    with pytest.raises(BusinessRuleError) as e:
        otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    assert e.value.code == "OTP_RATE_LIMIT"


def test_five_an_hour_per_address_across_contacts():
    for i in range(5):
        otp.issue(purpose="SIGNUP", channel="EMAIL", target=f"u{i}@b.com", ip="203.0.113.9")
    with pytest.raises(BusinessRuleError) as e:
        otp.issue(purpose="SIGNUP", channel="EMAIL", target="u9@b.com", ip="203.0.113.9")
    assert e.value.code == "OTP_RATE_LIMIT"
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="u9@b.com", ip="203.0.113.10")


def test_a_raised_address_limit_leaves_the_contact_limit_alone(settings):
    """D7: local development may raise the per-address limit only."""
    settings.OTP_MAX_PER_IP_PER_HOUR = 50
    ip = "203.0.113.9"
    for i in range(8):
        otp.issue(purpose="SIGNUP", channel="EMAIL", target=f"v{i}@b.com", ip=ip)
    for _ in range(4):
        _age_codes(61)
        otp.issue(purpose="SIGNUP", channel="EMAIL", target="v0@b.com", ip=ip)
    _age_codes(61)
    with pytest.raises(BusinessRuleError) as e:
        otp.issue(purpose="SIGNUP", channel="EMAIL", target="v0@b.com", ip=ip)
    assert e.value.code == "OTP_RATE_LIMIT"


def test_only_the_development_settings_read_the_address_limit_from_the_environment():
    from pathlib import Path

    folder = Path(__file__).resolve().parents[3] / "config" / "settings"
    reads = 'env.int("OTP_MAX_PER_IP_PER_HOUR"'
    assert [p.name for p in sorted(folder.glob("*.py")) if reads in p.read_text()] == ["dev.py"]


# ----------------------------------------------------------------------- sign-up


def test_signup_by_email_creates_keycloak_user_with_the_password_and_the_account(api_client, kc):
    resp = _signup(api_client, "New.Citizen@Example.com")
    assert resp.status_code == 201
    # the account id lets the page notice somebody else's session in this browser (X11)
    sub = str(User.objects.get(email="new.citizen@example.com").keycloak_sub)
    assert resp.json() == {"login": "new.citizen@example.com", "account": sub}
    user = User.objects.get(email="new.citizen@example.com")
    assert user.user_type == UserType.CITIZEN and user.keycloak_sub == "kc-1"
    assert not user.has_usable_password() and user.phone == ""
    _, _, kw = kc.call("create_user")
    assert kw["username"] == "new.citizen@example.com" and kw["password"] == GOOD
    assert kw["email_verified"] is True  # the code proved the mailbox


def test_signup_by_mobile_keeps_the_mobile_as_username_and_a_placeholder_email(api_client, kc):
    resp = _signup(api_client, "01712345678")
    assert resp.status_code == 201
    # the account id lets the page notice somebody else's session in this browser (X11)
    sub = str(User.objects.get(phone="+8801712345678").keycloak_sub)
    assert resp.json() == {"login": "01712345678", "account": sub}
    user = User.objects.get(phone="+8801712345678")
    assert not contact.has_real_email(user.email)
    _, _, kw = kc.call("create_user")
    assert kw["username"] == "01712345678" and kw["email"] == ""
    # the code went through the (mock) SMS sender
    assert mail.outbox[0].subject.startswith("SMS to +8801712345678")


def test_the_sign_up_code_text_is_in_the_chosen_language(api_client, kc):
    api_client.post(
        CODE, {"contact": "01712345678", "purpose": "SIGNUP", "lang": "en"}, format="json"
    )
    # X8.2: a code sent by SMS carries the prompt's short English shape (the language choice does
    # not apply to it); the e-mail code keeps the chosen language
    assert "OTP" in mail.outbox[0].body and "sign-up code" not in mail.outbox[0].body
    api_client.post(
        CODE, {"contact": "a@example.com", "purpose": "SIGNUP", "lang": "en"}, format="json"
    )
    assert "sign-up code" in mail.outbox[-1].body


def test_the_answer_is_the_same_whether_or_not_the_account_exists_and_nothing_is_sent(
    api_client, kc
):
    _signup(api_client, "01712345678")
    sent = len(mail.outbox)
    _age_codes(120)
    again = api_client.post(CODE, {"contact": "01712345678", "purpose": "SIGNUP"}, format="json")
    fresh = api_client.post(CODE, {"contact": "01812345678", "purpose": "SIGNUP"}, format="json")
    assert again.status_code == fresh.status_code == 202
    assert set(again.json()) == set(fresh.json()) == {"contact_hint"}
    assert len(mail.outbox) == sent + 1  # only the unknown number got a code


def test_a_second_signup_for_a_contact_with_an_account_is_refused(api_client, kc):
    _signup(api_client, "a@example.com")
    # someone holding a valid code for the same contact (the owner) is told to sign in instead
    _age_codes(120)
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com", send=True)
    resp = api_client.post(
        SIGNUP,
        {
            "contact": "a@example.com",
            "code": _code_in_mail(),
            "password": GOOD,
            "full_name_bn": "ক",
        },
        format="json",
    )
    assert resp.status_code == 409 and resp.json()["code"] == "ACCOUNT_EXISTS"
    assert User.objects.filter(email="a@example.com").count() == 1


def test_a_weak_password_and_a_wrong_code_create_nothing(api_client, kc):
    api_client.post(CODE, {"contact": "a@example.com", "purpose": "SIGNUP"}, format="json")
    code = _code_in_mail()
    base = {"contact": "a@example.com", "full_name_bn": "ক"}
    weak = api_client.post(SIGNUP, {**base, "code": code, "password": "short"}, format="json")
    assert weak.status_code == 422 and weak.json()["code"] == "PASSWORD_POLICY"
    wrong = api_client.post(SIGNUP, {**base, "code": "000000", "password": GOOD}, format="json")
    assert wrong.status_code == 422 and wrong.json()["code"] == "OTP_INVALID"
    assert (
        not User.objects.filter(email="a@example.com").exists() and "create_user" not in kc.names()
    )


def test_disposable_and_malformed_contacts_are_refused_up_front(api_client):
    for who, code in (("x@mailinator.com", "EMAIL_DISPOSABLE"), ("12345", "CONTACT_INVALID")):
        resp = api_client.post(CODE, {"contact": who, "purpose": "SIGNUP"}, format="json")
        assert resp.status_code == 422 and resp.json()["code"] == code
    assert mail.outbox == []


def test_a_keycloak_failure_leaves_no_django_account(api_client, kc):
    api_client.post(CODE, {"contact": "a@example.com", "purpose": "SIGNUP"}, format="json")
    kc.fail.add("create_user")
    resp = api_client.post(
        SIGNUP,
        {
            "contact": "a@example.com",
            "code": _code_in_mail(),
            "password": GOOD,
            "full_name_bn": "ক",
        },
        format="json",
    )
    assert resp.status_code == 503
    assert not User.objects.filter(email="a@example.com").exists()


def test_one_citizen_account_per_mobile_in_the_database(user_factory):
    user_factory(user_type="CITIZEN", phone="+8801712345678")
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        user_factory(user_type="CITIZEN", phone="+8801712345678")


# ----------------------------------------------------------------------- reset by code


def test_reset_by_code_sets_a_permanent_password_and_ends_sessions(api_client, kc):
    _signup(api_client, "a@example.com")
    kc.calls.clear()
    _age_codes(120)
    api_client.post(CODE, {"contact": "a@example.com", "purpose": "RESET"}, format="json")
    resp = api_client.post(
        RESET,
        {"contact": "a@example.com", "code": _code_in_mail(), "password": OTHER},
        format="json",
    )
    assert resp.status_code == 200
    _, args, kw = kc.call("reset_password")
    assert args == ("kc-1", OTHER) and kw == {"temporary": False}
    assert "logout_user" in kc.names()


def test_reset_for_an_unknown_contact_looks_the_same_and_sends_nothing(api_client, kc):
    resp = api_client.post(
        CODE, {"contact": "nobody@example.com", "purpose": "RESET"}, format="json"
    )
    assert resp.status_code == 202 and mail.outbox == []
    wrong = api_client.post(
        RESET,
        {"contact": "nobody@example.com", "code": "123456", "password": GOOD},
        format="json",
    )
    assert wrong.status_code == 422 and wrong.json()["code"] == "OTP_INVALID"


def test_a_sign_up_code_cannot_reset_a_password(api_client, kc):
    _signup(api_client, "a@example.com")
    _age_codes(120)
    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@example.com")
    resp = api_client.post(
        RESET,
        {"contact": "a@example.com", "code": _code_in_mail(), "password": GOOD},
        format="json",
    )
    assert resp.status_code == 422


# ----------------------------------------------------------------------- second contact


def _citizen(api_client, who: str):
    _signup(api_client, who)
    user = User.objects.get(Q_for(who))
    api_client.force_authenticate(user)
    _age_codes(120)
    return user


def Q_for(who):
    from django.db.models import Q

    return Q(email=who) if "@" in who else Q(phone=contact.normalise_mobile(who))


def test_an_email_account_adds_a_mobile_and_a_mobile_account_adds_an_email(api_client, kc):
    user = _citizen(api_client, "a@example.com")
    r = api_client.post("/api/v1/iam/me/contact/code/", {"contact": "01712345678"}, format="json")
    assert r.status_code == 202
    ok = api_client.post(
        "/api/v1/iam/me/contact/confirm/",
        {"contact": "01712345678", "code": _code_in_mail()},
        format="json",
    )
    assert ok.status_code == 200
    user.refresh_from_db()
    assert user.phone == "+8801712345678" and user.email == "a@example.com"

    other = _citizen(api_client, "01812345678")
    api_client.post("/api/v1/iam/me/contact/code/", {"contact": "me@example.com"}, format="json")
    api_client.post(
        "/api/v1/iam/me/contact/confirm/",
        {"contact": "me@example.com", "code": _code_in_mail()},
        format="json",
    )
    other.refresh_from_db()
    assert other.email == "me@example.com" and other.phone == "+8801812345678"
    assert kc.call("set_email")[1] == (other.keycloak_sub, "me@example.com")


def test_a_second_contact_of_the_same_kind_is_refused(api_client, kc):
    _citizen(api_client, "a@example.com")
    r = api_client.post("/api/v1/iam/me/contact/code/", {"contact": "b@example.com"}, format="json")
    assert r.status_code == 422 and r.json()["code"] == "CONTACT_ALREADY_SET"


def test_a_contact_of_another_account_gets_no_code_and_cannot_be_confirmed(api_client, kc):
    _signup(api_client, "01712345678")
    _age_codes(120)
    mine = _citizen(api_client, "a@example.com")
    sent = len(mail.outbox)
    r = api_client.post("/api/v1/iam/me/contact/code/", {"contact": "01712345678"}, format="json")
    assert r.status_code == 202 and len(mail.outbox) == sent  # same answer, nothing sent
    bad = api_client.post(
        "/api/v1/iam/me/contact/confirm/",
        {"contact": "01712345678", "code": "123456"},
        format="json",
    )
    assert bad.status_code == 422
    mine.refresh_from_db()
    assert mine.phone == ""


def test_staff_cannot_use_the_citizen_contact_endpoints(api_client, user_factory):
    api_client.force_authenticate(user_factory(user_type="STAFF"))
    r = api_client.post("/api/v1/iam/me/contact/code/", {"contact": "01712345678"}, format="json")
    assert r.status_code == 403


# ----------------------------------------------------------------------- counter accounts


def test_a_counter_account_is_made_from_the_person_and_gets_a_one_time_link(
    kc, rbac, make_actor, settings
):
    actor = make_actor("data_entry_operator")
    person = make_person(actor, mobile="01712345678", email="")
    user = accounts.ensure_counter_account(actor=actor, person=person)
    assert user is not None and user.person_id == person.pk
    assert not user.person_link_verified  # the contact was typed at the counter, not proven
    assert user.phone == "+8801712345678" and user.user_type == UserType.CITIZEN
    _, _, kw = kc.call("create_user")
    assert kw["username"] == "01712345678" and "password" not in kw
    msg = mail.outbox[-1]
    assert msg.subject.startswith("SMS to +8801712345678")
    token = _token_in_mail()
    assert "/citizen/set-password" in msg.body
    row = Otp.objects.get(purpose=OtpPurpose.SET_PASSWORD)
    assert abs((row.expires_at - row.created_at).total_seconds() - 24 * 3600) < 2
    assert token not in (row.code_hash, row.target_hash)


def test_the_set_password_link_works_once_and_expires(api_client, kc, rbac, make_actor):
    actor = make_actor("data_entry_operator")
    person = make_person(actor, mobile="", email="owner@example.com")
    accounts.ensure_counter_account(actor=actor, person=person)
    token = _token_in_mail()
    ok = api_client.post(SETPW, {"token": token, "password": GOOD}, format="json")
    assert ok.status_code == 200
    assert kc.call("reset_password")[2] == {"temporary": False}
    again = api_client.post(SETPW, {"token": token, "password": GOOD}, format="json")
    assert again.status_code == 422 and again.json()["code"] == "SET_PASSWORD_LINK_INVALID"
    # an expired link
    accounts.ensure_counter_account(actor=actor, person=make_person(actor, mobile="01912345678"))
    token2 = _token_in_mail()
    Otp.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    late = api_client.post(SETPW, {"token": token2, "password": GOOD}, format="json")
    assert late.status_code == 422


def test_a_counter_account_is_not_made_twice_or_over_someone_elses_contact(
    kc, rbac, make_actor, user_factory
):
    actor = make_actor("data_entry_operator")
    person = make_person(actor, mobile="01712345678", email="")
    assert accounts.ensure_counter_account(actor=actor, person=person) is not None
    assert accounts.ensure_counter_account(actor=actor, person=person) is None  # already has one
    user_factory(user_type="CITIZEN", phone="+8801812345678")
    taken = make_person(actor, mobile="01812345678", email="")
    assert accounts.ensure_counter_account(actor=actor, person=taken) is None
    assert not User.objects.filter(person=taken).exists()
    nothing = make_person(actor, mobile="", email="")
    assert accounts.ensure_counter_account(actor=actor, person=nothing) is None


# ----------------------------------------------------------------------- officer relink


def test_an_officer_relinks_an_account_with_a_reason_and_it_is_audited(
    rbac, make_actor, user_factory
):
    from apps.core.models import AuditLog

    actor = make_actor("data_entry_operator")
    citizen = user_factory(user_type="CITIZEN")
    p1, p2 = make_person(actor), make_person(actor)
    citizen.person, citizen.person_link_verified = p1, False
    citizen.save()
    with pytest.raises(BusinessRuleError) as e:
        accounts.relink_person(actor=actor, user=citizen, person=p2, reason="  ")
    assert e.value.code == "RELINK_REASON_REQUIRED"
    done = accounts.relink_person(actor=actor, user=citizen, person=p2, reason="wrong NID typed")
    assert done.person_id == p2.pk and done.person_link_verified
    row = AuditLog.objects.filter(entity="iam.user", entity_id=str(citizen.pk)).latest("at")
    assert row.before and row.after
    assert row.before["person_id"] == str(p1.pk) and "wrong NID" in row.after["relink_reason"]


def test_relink_refuses_a_person_that_belongs_to_another_account(rbac, make_actor, user_factory):
    actor = make_actor("data_entry_operator")
    a, b = user_factory(user_type="CITIZEN"), user_factory(user_type="CITIZEN")
    person = make_person(actor)
    b.person = person
    b.save()
    with pytest.raises(BusinessRuleError) as e:
        accounts.relink_person(actor=actor, user=a, person=person, reason="x")
    assert e.value.code == "RELINK_TARGET_TAKEN"


def test_the_counter_account_task_makes_it_once_and_is_safe_to_repeat(kc, rbac, make_actor):
    from apps.iam import tasks

    actor = make_actor("data_entry_operator")
    person = make_person(actor, mobile="01712345678", email="")
    first = tasks.create_counter_account.apply(args=[str(person.pk), str(actor.pk)]).get()
    second = tasks.create_counter_account.apply(args=[str(person.pk), str(actor.pk)]).get()
    assert first is not None and second is None
    assert User.objects.filter(person=person).count() == 1


def test_the_relink_endpoint_needs_the_nid_check_permission_and_a_reason(
    api_client, rbac, make_actor, user_factory
):
    officer = make_actor("officer")
    clerk = make_actor("data_entry_operator")
    citizen = user_factory(user_type="CITIZEN")
    person = make_person(officer)
    url = f"/api/v1/person/persons/{person.pk}/relink-account/"
    body = {"user_id": str(citizen.pk), "reason": "wrong NID typed"}
    api_client.force_authenticate(clerk)
    assert api_client.post(url, body, format="json").status_code == 403
    api_client.force_authenticate(officer)
    assert api_client.post(url, {**body, "reason": " "}, format="json").status_code == 400
    assert api_client.post(url, body, format="json").status_code == 200
    citizen.refresh_from_db()
    assert citizen.person_id == person.pk


# ----------------------------------------------------------------------- review fixes (W2.1)


def test_the_try_counter_never_passes_five_and_the_lockout_is_audited():
    from apps.core.models import AuditLog

    otp.issue(purpose="SIGNUP", channel="EMAIL", target="a@b.com")
    for _ in range(7):
        with pytest.raises(BusinessRuleError):
            otp.verify(purpose="SIGNUP", channel="EMAIL", target="a@b.com", code="000000")
    assert Otp.objects.get().attempts == 5
    assert AuditLog.objects.filter(entity="iam.otp", after__action="otp_locked").count() == 1


def test_the_placeholder_address_cannot_be_used_to_sign_up():
    with pytest.raises(contact.ContactError):
        contact.normalise_email("m8801712345678@mobile.dscc.invalid")


def test_a_keycloak_conflict_on_signup_says_the_account_exists(api_client, kc):
    api_client.post(CODE, {"contact": "a@example.com", "purpose": "SIGNUP"}, format="json")
    from apps.iam.keycloak_admin import KeycloakAdminError

    original = kc._do

    def conflict(name, *args, **kw):
        original(name, *args, **kw)
        if name == "create_user":
            raise KeycloakAdminError("exists", status=409)

    kc._do = conflict
    resp = api_client.post(
        SIGNUP,
        {
            "contact": "a@example.com",
            "code": _code_in_mail(),
            "password": GOOD,
            "full_name_bn": "ক",
        },
        format="json",
    )
    assert resp.status_code == 409 and resp.json()["code"] == "ACCOUNT_EXISTS"


def test_a_keycloak_failure_while_adding_a_contact_changes_nothing_and_can_be_retried(
    api_client, kc
):
    user = _citizen(api_client, "01712345678")
    api_client.post("/api/v1/iam/me/contact/code/", {"contact": "me@example.com"}, format="json")
    code = _code_in_mail()
    kc.fail.add("set_email")
    body = {"contact": "me@example.com", "code": code}
    assert (
        api_client.post("/api/v1/iam/me/contact/confirm/", body, format="json").status_code == 503
    )
    user.refresh_from_db()
    assert not contact.has_real_email(user.email)
    kc.fail.clear()
    _age_codes(120)
    api_client.post("/api/v1/iam/me/contact/code/", {"contact": "me@example.com"}, format="json")
    ok = api_client.post(
        "/api/v1/iam/me/contact/confirm/",
        {"contact": "me@example.com", "code": _code_in_mail()},
        format="json",
    )
    assert ok.status_code == 200


def test_a_counter_account_with_only_an_email_is_made_and_signs_in_by_the_email(
    kc, rbac, make_actor
):
    actor = make_actor("data_entry_operator")
    person = make_person(actor, mobile="", email="Owner@Example.com")
    user = accounts.ensure_counter_account(actor=actor, person=person)
    assert user is not None and user.email == "owner@example.com" and user.phone == ""
    assert kc.call("create_user")[2]["username"] == "owner@example.com"
    assert mail.outbox[-1].to == ["owner@example.com"]


def test_a_lost_link_is_sent_again_on_the_retry_and_not_twice(kc, rbac, make_actor, monkeypatch):
    actor = make_actor("data_entry_operator")
    person = make_person(actor, mobile="01712345678", email="")
    real = accounts._send_link
    calls = {"n": 0}

    def flaky(user):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("sms down")
        real(user)

    monkeypatch.setattr(accounts, "_send_link", flaky)
    with pytest.raises(RuntimeError):
        accounts.ensure_counter_account(actor=actor, person=person)
    assert User.objects.filter(person=person).count() == 1  # the account stays
    assert accounts.ensure_counter_account(actor=actor, person=person) is None
    assert Otp.objects.filter(purpose=OtpPurpose.SET_PASSWORD).count() == 1
    assert accounts.ensure_counter_account(actor=actor, person=person) is None
    assert Otp.objects.filter(purpose=OtpPurpose.SET_PASSWORD).count() == 1  # not sent twice


def test_a_keycloak_user_left_behind_is_adopted_but_a_real_account_is_not(
    kc, rbac, make_actor, monkeypatch, user_factory
):
    from apps.iam import keycloak_admin as ka
    from apps.iam.keycloak_admin import KeycloakAdminError

    actor = make_actor("data_entry_operator")

    def conflict(**kw):
        raise KeycloakAdminError("exists", status=409)

    monkeypatch.setattr(ka, "create_user", conflict)
    monkeypatch.setattr(ka, "find_user_by_username", lambda name: {"id": "kc-orphan"})
    person = make_person(actor, mobile="01712345678", email="")
    adopted = accounts.ensure_counter_account(actor=actor, person=person)
    assert adopted is not None and adopted.keycloak_sub == "kc-orphan"
    user_factory(user_type="CITIZEN", keycloak_sub="kc-real")
    monkeypatch.setattr(ka, "find_user_by_username", lambda name: {"id": "kc-real"})
    other = make_person(actor, mobile="01812345678", email="")
    assert accounts.ensure_counter_account(actor=actor, person=other) is None


def test_the_set_password_link_is_refused_for_a_deactivated_account(
    api_client, kc, rbac, make_actor
):
    actor = make_actor("data_entry_operator")
    user = accounts.ensure_counter_account(
        actor=actor, person=make_person(actor, mobile="01712345678", email="")
    )
    assert user is not None
    User.objects.filter(pk=user.pk).update(is_active=False)
    resp = api_client.post(SETPW, {"token": _token_in_mail(), "password": GOOD}, format="json")
    assert resp.status_code == 422 and resp.json()["code"] == "SET_PASSWORD_LINK_INVALID"


def test_reset_and_the_link_answer_with_what_to_type_at_the_sign_in_page(api_client, kc):
    _signup(api_client, "01712345678")
    _age_codes(120)
    api_client.post(CODE, {"contact": "01712345678", "purpose": "RESET"}, format="json")
    resp = api_client.post(
        RESET,
        {"contact": "+8801712345678", "code": _code_in_mail(), "password": GOOD},
        format="json",
    )
    assert resp.status_code == 200 and resp.json()["login"] == "01712345678"


def test_relinking_ends_the_old_sessions(rbac, make_actor, user_factory, kc):
    actor = make_actor("data_entry_operator")
    citizen = user_factory(user_type="CITIZEN", keycloak_sub="kc-9")
    accounts.relink_person(actor=actor, user=citizen, person=make_person(actor), reason="fix")
    assert kc.call("logout_user")[1] == ("kc-9",)


def test_the_duplicate_phone_check_is_read_only_and_says_so_when_there_are_none(capsys):
    from django.core.management import call_command

    call_command("check_duplicate_phones")
    assert "no duplicate citizen mobile numbers" in capsys.readouterr().out


# ----------------------------------------------------------------------- ADR-W-033: no TOTP


def test_sign_up_marks_the_login_as_a_citizen(api_client, kc):
    assert _signup(api_client, "mark@example.com").status_code == 201
    assert kc.call("mark_citizen")[1] == ("kc-1",)


def test_a_sign_up_that_cannot_be_marked_leaves_no_account(api_client, kc):
    kc.fail.add("mark_citizen")
    assert _signup(api_client, "unmarked@example.com").status_code == 503
    assert not User.objects.filter(email="unmarked@example.com").exists()
    assert kc.call("delete_user")[1] == ("kc-1",)


def test_a_counter_account_is_marked_as_a_citizen(kc, rbac, make_actor):
    actor = make_actor("data_entry_operator")
    accounts.ensure_counter_account(actor=actor, person=make_person(actor, mobile="01712345678"))
    assert kc.call("mark_citizen")[1] == ("kc-1",)


def test_a_leftover_staff_login_is_never_adopted_or_marked(kc, rbac, make_actor, monkeypatch):
    from apps.iam import keycloak_admin as ka
    from apps.iam.keycloak_admin import KeycloakAdminError

    actor = make_actor("data_entry_operator")

    def conflict(**kw):
        raise KeycloakAdminError("exists", status=409)

    monkeypatch.setattr(ka, "create_user", conflict)
    monkeypatch.setattr(ka, "find_user_by_username", lambda name: {"id": "kc-staff"})
    kc.staff_logins.add("kc-staff")
    person = make_person(actor, mobile="01712345678", email="")
    assert accounts.ensure_counter_account(actor=actor, person=person) is None
    assert "mark_citizen" not in kc.names()
    assert not User.objects.filter(keycloak_sub="kc-staff").exists()


def test_the_backfill_marks_citizens_only_and_skips_staff_looking_logins(kc, user_factory):
    from django.core.management import call_command

    user_factory(user_type="CITIZEN", keycloak_sub="cit-1")
    user_factory(user_type="CITIZEN", keycloak_sub="cit-staff-like")
    user_factory(user_type="STAFF", keycloak_sub="staff-1")
    kc.staff_logins.add("cit-staff-like")
    call_command("mark_citizen_logins")
    assert [args for name, args, _ in kc.calls if name == "mark_citizen"] == [("cit-1",)]
