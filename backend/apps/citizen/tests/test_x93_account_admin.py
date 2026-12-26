"""X9.3: the officer's pages for citizen accounts.

* who may read and who may change (each action is refused for a role without its permission);
* the list: staff never appear; search by mobile, e-mail, name, application number; the NID only
  in a POST body; the filters;
* the profile and its tabs;
* each action: Keycloak called with the right arguments, the database in step (a failure on either
  side leaves both as they were), an audit row with old → new, the events;
* the temporary password is shown once and nowhere else.
"""

import itertools
import logging
from typing import Any

import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from apps.core import audit
from apps.core.models import AuditLog, EventLog
from apps.iam import keycloak_admin
from apps.iam.keycloak_admin import KeycloakAdminError
from apps.iam.models import Otp, User
from apps.notify.models import SmsMessage
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db

BASE = "/api/v1/iam/citizen-accounts/"


@pytest.fixture(autouse=True)
def _pepper(settings):
    settings.PII_HASH_PEPPER = "test-pepper"


class FakeKeycloak:
    """An in-memory Keycloak: users by id, a call log, and ``fail`` to make a call raise."""

    def __init__(self) -> None:
        self.users: dict[str, dict[str, Any]] = {}
        self.calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []
        self.fail: set[str] = set()
        self.ignore_username = False

    def add(self, sub: str, username: str, email: str = "") -> None:
        self.users[sub] = {
            "id": sub,
            "username": username,
            "email": email,
            "emailVerified": False,
            "enabled": True,
        }

    def _do(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.calls.append((name, args, kwargs))
        if name in self.fail:
            raise KeycloakAdminError("boom", status=500)

    def names(self) -> list[str]:
        return [c[0] for c in self.calls]

    def last(self, name: str) -> tuple[tuple[Any, ...], dict[str, Any]]:
        return next((c[1], c[2]) for c in reversed(self.calls) if c[0] == name)


@pytest.fixture
def kc(monkeypatch):
    fake = FakeKeycloak()

    def get_user(sub):
        fake._do("get_user", sub)
        found = fake.users.get(sub)
        return dict(found) if found else None

    def update_login(sub, *, username=None, email=None, email_verified=None, first_name=None):
        fake._do(
            "update_login",
            sub,
            username=username,
            email=email,
            email_verified=email_verified,
        )
        row = fake.users[sub]
        if username is not None and not fake.ignore_username:
            row["username"] = username
        if email is not None:
            row["email"] = email
        if email_verified is not None:
            row["emailVerified"] = email_verified

    def update_user(sub, **kw):
        fake._do("update_user", sub, **kw)

    def find_user_by_username(username):
        fake._do("find_user_by_username", username)
        return next((dict(u) for u in fake.users.values() if u["username"] == username), None)

    def find_user_by_email(email):
        fake._do("find_user_by_email", email)
        return next((dict(u) for u in fake.users.values() if u["email"] == email), None)

    def set_enabled(sub, enabled):
        fake._do("set_enabled", sub, enabled)
        fake.users[sub]["enabled"] = enabled

    for name, fn in {
        "get_user": get_user,
        "update_login": update_login,
        "update_user": update_user,
        "find_user_by_username": find_user_by_username,
        "find_user_by_email": find_user_by_email,
        "set_enabled": set_enabled,
    }.items():
        monkeypatch.setattr(keycloak_admin, name, fn)
    for name in ("reset_password", "logout_user"):
        monkeypatch.setattr(keycloak_admin, name, lambda *a, _n=name, **k: fake._do(_n, *a, **k))
    return fake


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


ALL = (
    "page.applications",  # the applications tab reads through the viewer's scope
    "page.citizen_accounts",
    "citizen_account.edit_profile",
    "citizen_account.edit_login",
    "citizen_account.reset_password",
    "citizen_account.set_password",
    "citizen_account.lock",
    "citizen_account.logout",
    "citizen_account.relink",
)


_n = itertools.count(1)


@pytest.fixture
def make_citizen(django_user_model):
    """A citizen account; unlike the shared fixture it takes an ``email`` of its own."""

    def make(email: str | None = None, **over: Any):
        n = next(_n)
        over.setdefault("full_name_bn", "নাগরিক")
        over.setdefault("full_name_en", f"Citizen {n}")
        return django_user_model.objects.create_user(
            email or f"citizen-x93-{n}@example.com", None, user_type="CITIZEN", **over
        )

    return make


@pytest.fixture
def boss(staff_user):
    return staff_user(*ALL)


@pytest.fixture
def citizen(make_citizen, kc, boss):
    """A signed-up citizen with a mobile, a person with a NID, and a Keycloak user."""
    person = make_person(boss, mobile="+8801712344521")
    user = make_citizen(
        "m8801712344521@mobile.dscc.invalid",
        phone="+8801712344521",
        person=person,
        keycloak_sub="kc-1",
    )
    kc.add("kc-1", "01712344521")
    return user


def _audit_of(user, action: str):
    return AuditLog.objects.filter(
        entity="iam.user", entity_id=str(user.pk), after__action=action
    ).first()


# ------------------------------------------------------------------ who may do what


@pytest.mark.parametrize(
    ("method", "suffix", "needs"),
    [
        ("get", "", "page.citizen_accounts"),
        ("get", "{id}/", "page.citizen_accounts"),
        ("get", "{id}/applications/", "page.citizen_accounts"),
        ("get", "{id}/history/", "page.citizen_accounts"),
        ("post", "{id}/edit-profile/", "citizen_account.edit_profile"),
        ("post", "{id}/edit-login/", "citizen_account.edit_login"),
        ("post", "{id}/reset-link/", "citizen_account.reset_password"),
        ("post", "{id}/temporary-password/", "citizen_account.set_password"),
        ("post", "{id}/lock/", "citizen_account.lock"),
        ("post", "{id}/unlock/", "citizen_account.lock"),
        ("post", "{id}/logout/", "citizen_account.logout"),
        ("post", "{id}/relink/", "citizen_account.relink"),
    ],
)
def test_each_endpoint_needs_its_own_permission(staff_user, grant, citizen, method, suffix, needs):
    nobody = staff_user("page.dashboard")  # holds none of them
    url = BASE + suffix.format(id=citizen.pk)
    assert getattr(api(nobody), method)(url, {}, format="json").status_code == 403
    grant(nobody, needs)
    assert getattr(api(nobody), method)(url, {}, format="json").status_code != 403


def test_a_citizen_and_an_anonymous_caller_are_refused(citizen, make_citizen):
    assert APIClient().get(BASE).status_code in (401, 403)
    other = make_citizen()
    assert api(other).get(BASE).status_code == 403


def test_the_super_admin_holds_all_and_the_dscc_admin_all_but_the_temporary_password():
    from apps.iam.registry import DEFAULT_ROLES

    roles = {r.code: r.permissions for r in DEFAULT_ROLES}
    assert set(ALL) <= roles["super_admin"]
    assert set(ALL) - {"citizen_account.set_password"} <= roles["dscc_admin"]
    assert "citizen_account.set_password" not in roles["dscc_admin"]
    counter = roles["data_entry_operator"]
    assert {"page.citizen_accounts", "citizen_account.reset_password"} <= counter
    assert not {p for p in ALL if p.startswith("citizen_account.")} & counter - {
        "citizen_account.reset_password"
    }


# ------------------------------------------------------------------ the list and the search


def test_staff_accounts_never_appear_and_a_staff_id_is_a_404(boss, citizen, staff_user):
    other_staff = staff_user()
    body = api(boss).get(BASE).json()
    ids = {row["id"] for row in body["results"]}
    assert str(citizen.pk) in ids
    assert str(other_staff.pk) not in ids and str(boss.pk) not in ids
    assert api(boss).get(f"{BASE}{other_staff.pk}/").status_code == 404
    assert (
        api(boss).post(f"{BASE}{other_staff.pk}/lock/", {"reason": "x"}, format="json").status_code
        == 404
    )


def test_search_by_mobile_in_both_forms_by_email_and_by_name(boss, citizen, make_citizen):
    make_citizen(email="someone@example.com", full_name_en="Somebody Else")
    for term in ("01712344521", "+8801712344521", "8801712344521"):
        found = api(boss).get(BASE, {"q": term}).json()["results"]
        assert [r["id"] for r in found] == [str(citizen.pk)], term
    assert [r["id"] for r in api(boss).get(BASE, {"q": "someone@example"}).json()["results"]] != []
    assert [r["id"] for r in api(boss).get(BASE, {"q": "RAHIM"}).json()["results"]] == [
        str(citizen.pk)
    ]


def test_search_by_an_application_number_finds_the_applicant_and_the_creator(
    boss, citizen, make_citizen
):
    app = Application.objects.create(
        type="NEW", application_no="ERK-X93-0001", applicant_person=citizen.person
    )
    found = api(boss).get(BASE, {"q": "ERK-X93-0001"}).json()["results"]
    assert [r["id"] for r in found] == [str(citizen.pk)]
    app.delete()


def test_the_nid_is_searched_by_post_and_a_nid_in_the_url_is_refused(boss, citizen):
    nid = fake_nid()
    person = make_person(boss, nid=nid)
    other = User.objects.create_user(
        "nid-owner@example.com", None, user_type="CITIZEN", person=person
    )
    found = api(boss).post(BASE + "search/", {"nid": nid}, format="json")
    assert found.status_code == 200
    assert [r["id"] for r in found.json()["results"]] == [str(other.pk)]
    refused = api(boss).get(BASE, {"nid": nid})
    assert refused.status_code == 400
    assert refused.json()["code"] == "NID_IN_QUERY"
    assert nid not in str(refused.content)


def test_the_filters_status_source_and_dates(boss, citizen, make_citizen):
    locked = make_citizen(is_active=False)
    counter = make_citizen()
    AuditLog.objects.create(
        action="CREATE",
        actor_type="USER",
        entity="iam.user",
        entity_id=str(counter.pk),
        after={"action": "counter_account"},
    )

    def ids(**params):
        return {r["id"] for r in api(boss).get(BASE, params).json()["results"]}

    assert str(locked.pk) in ids(status="locked") and str(citizen.pk) not in ids(status="locked")
    assert str(citizen.pk) in ids(status="active") and str(locked.pk) not in ids(status="active")
    assert ids(source="COUNTER") == {str(counter.pk)}
    assert str(counter.pk) not in ids(source="SIGNUP")
    assert ids(created_from="2999-01-01") == set()


def test_the_export_is_a_csv_of_the_filtered_list_and_is_audited(boss, citizen):
    res = api(boss).get(BASE + "export/", {"q": "01712344521"})
    assert res.status_code == 200 and res["Content-Type"].startswith("text/csv")
    text = res.content.decode("utf-8-sig")
    assert str(citizen.pk) in text and "+8801712344521" in text
    assert AuditLog.objects.filter(after__action="citizen_accounts_export").exists()


# ------------------------------------------------------------------ the profile and its tabs


def test_the_identity_tab_shows_the_account_and_the_person_in_full(boss, citizen, kc):
    body = api(boss).get(f"{BASE}{citizen.pk}/").json()
    assert body["username"] == "01712344521"
    assert body["mobile"] == "+8801712344521" and body["email"] == ""
    assert body["source"] == "SIGNUP" and body["is_active"] is True
    assert body["person"]["nid"] and "*" not in body["person"]["nid"]  # no masking (ADR-X01)
    assert body["keycloak"]["linked"] is True


def test_the_applications_tab_lists_what_the_account_made_and_what_was_made_for_the_person(
    boss, citizen
):
    mine = Application.objects.create(
        type="NEW", application_no="ERK-A-1", state="UNDER_DSCC_VERIFICATION", created_by=citizen
    )
    at_the_counter = Application.objects.create(
        type="NEW",
        application_no="ERK-A-2",
        state="UNDER_DSCC_VERIFICATION",
        applicant_person=citizen.person,
        created_by=boss,
    )
    stranger = Application.objects.create(
        type="NEW", application_no="ERK-A-3", state="UNDER_DSCC_VERIFICATION"
    )
    rows = api(boss).get(f"{BASE}{citizen.pk}/applications/").json()["results"]
    by_no = {r["application_no"]: r for r in rows}
    assert by_no["ERK-A-1"]["created_by"] == "CITIZEN"
    assert by_no["ERK-A-2"]["created_by"] == "COUNTER"
    assert "ERK-A-3" not in by_no
    for app in (mine, at_the_counter, stranger):
        app.delete()


def test_the_sms_tab_never_shows_the_text_of_a_one_time_code(boss, citizen):
    SmsMessage.objects.create(
        recipient_user=citizen,
        to_number="+8801712344521",
        text="",
        is_otp=True,
        purpose="OTP_SIGNUP",
    )
    SmsMessage.objects.create(
        recipient_user=citizen, to_number="+8801712344521", text="Hello", event_code="x.y"
    )
    rows = api(boss).get(f"{BASE}{citizen.pk}/sms/").json()["results"]
    assert {(r["is_otp"], r["text"]) for r in rows} == {(True, ""), (False, "Hello")}


def test_the_history_tab_lists_the_changes_of_the_account(boss, citizen):
    api(boss).post(f"{BASE}{citizen.pk}/lock/", {"reason": "checked"}, format="json")
    rows = api(boss).get(f"{BASE}{citizen.pk}/history/").json()["results"]
    assert rows[0]["action"] == "citizen_lock" and rows[0]["after"]["reason"] == "checked"


def test_the_history_tab_opens_the_sealed_nid_like_the_audit_page(boss, citizen):
    """X11, I-62: staff see the NID in full; the stored row keeps it sealed (ADR-X01)."""
    audit.record(
        actor=boss,
        action="UPDATE",
        entity="iam.user",
        entity_id=citizen.pk,
        after={"nid": "9991234567"},
    )
    stored = AuditLog.objects.filter(entity_id=str(citizen.pk)).latest("pk").after
    assert "9991234567" not in str(stored)
    rows = api(boss).get(f"{BASE}{citizen.pk}/history/").json()["results"]
    assert rows[0]["after"] == {"nid": "9991234567"}


def test_messages_carry_the_event_name_in_both_languages(boss, citizen):
    from apps.notify.event_names import NAMES
    from apps.notify.models import Message

    code, (bn, en) = next(iter(NAMES.items()))
    Message.objects.create(
        event=EventLog.objects.create(code=code, payload={}),
        recipient_user=citizen,
        event_code=code,
        channel="IN_APP",
    )
    row = api(boss).get(f"{BASE}{citizen.pk}/messages/").json()["results"][0]
    assert (row["event_code"], row["event_bn"], row["event_en"]) == (code, bn, en)


# ------------------------------------------------------------------ change the sign-in contact


def _login(boss, citizen, **body):
    return api(boss).post(f"{BASE}{citizen.pk}/edit-login/", body, format="json")


def test_a_new_mobile_moves_keycloak_the_database_and_the_person_together(boss, citizen, kc):
    res = _login(boss, citizen, mobile="01812345678", reason="lost the old SIM")
    assert res.status_code == 200, res.content
    citizen.refresh_from_db()
    assert citizen.phone == "+8801812345678"
    assert kc.users["kc-1"]["username"] == "01812345678"  # the citizen can type the new one at once
    assert kc.last("update_login")[1]["username"] == "01812345678"
    citizen.person.refresh_from_db()
    assert citizen.person.mobile == "+8801812345678"
    row = _audit_of(citizen, "citizen_change_login")
    assert row.before["phone"] == "+8801712344521" and row.after["phone"] == "+8801812345678"
    assert row.after["reason"] == "lost the old SIM" and row.after["verified_by_officer"]
    assert EventLog.objects.filter(code="citizen_account.contact_changed").exists()
    assert res.json()["mobile_verified"] is True


def test_an_email_account_that_gets_a_mobile_signs_in_with_either(boss, make_citizen, kc):
    """B-148: the sign-in page takes "mobile or e-mail", but the added mobile was refused."""
    user = make_citizen(email="only.mail@example.com", keycloak_sub="kc-mail")
    kc.add("kc-mail", "only.mail@example.com", "only.mail@example.com")
    res = _login(boss, user, mobile="01812345679", reason="asked for it")
    assert res.status_code == 200, res.content
    assert kc.users["kc-mail"]["username"] == "01812345679"
    assert kc.users["kc-mail"]["email"] == "only.mail@example.com"  # still a way in


def test_the_message_names_what_changed_in_the_readers_language():
    """B-142: a Bangla message said "mobile, email" in English."""
    from apps.notify.catalogue import _changed_text

    assert _changed_text("mobile, email") == {"bn": "মোবাইল, ইমেইল", "en": "mobile, e-mail"}
    assert _changed_text("") == {"bn": "", "en": ""}


def test_a_new_email_is_marked_verified_by_the_officer_in_keycloak(boss, citizen, kc):
    res = _login(boss, citizen, email="New.Name@Example.com", reason="typo at sign-up")
    assert res.status_code == 200, res.content
    citizen.refresh_from_db()
    assert citizen.email == "new.name@example.com"
    assert kc.users["kc-1"]["email"] == "new.name@example.com"
    assert kc.users["kc-1"]["emailVerified"] is True


def test_a_contact_that_belongs_to_another_account_is_refused_and_nothing_changes(
    boss, citizen, make_citizen, kc
):
    make_citizen(phone="+8801812345678", email="other@example.com")
    for body in ({"mobile": "01812345678"}, {"email": "other@example.com"}):
        res = _login(boss, citizen, reason="x", **body)
        assert res.status_code == 409
        assert res.json()["code"] == "CITIZEN_ACCOUNT_CONTACT_TAKEN"
    assert "update_login" not in kc.names()
    citizen.refresh_from_db()
    assert citizen.phone == "+8801712344521"


def test_a_username_that_keycloak_gives_to_someone_else_is_refused(boss, citizen, kc):
    kc.add("kc-9", "taken-name")
    res = _login(boss, citizen, username="taken-name", reason="x")
    assert res.status_code == 409
    assert res.json()["code"] == "CITIZEN_ACCOUNT_USERNAME_TAKEN"
    assert "update_login" not in kc.names()


def test_a_reason_is_needed_and_nothing_to_change_is_refused(boss, citizen):
    assert _login(boss, citizen, mobile="01812345678", reason=" ").status_code == 422
    assert _login(boss, citizen, mobile="01712344521", reason="x").status_code == 422


def test_when_keycloak_refuses_the_database_is_left_as_it_was(boss, citizen, kc):
    kc.fail.add("update_login")
    res = _login(boss, citizen, mobile="01812345678", reason="x")
    assert res.status_code == 503
    citizen.refresh_from_db()
    assert citizen.phone == "+8801712344521"
    assert not AuditLog.objects.filter(after__action="citizen_change_login").exists()
    assert not EventLog.objects.filter(code="citizen_account.contact_changed").exists()


def test_when_the_database_fails_keycloak_is_put_back(boss, citizen, kc, monkeypatch):
    real = audit.record

    def boom(*args, **kwargs):
        if kwargs.get("after", {}).get("action") == "citizen_change_login":
            raise IntegrityError("the database refused")
        return real(*args, **kwargs)

    monkeypatch.setattr("apps.citizen.account_admin.audit.record", boom)
    res = api(boss).post(
        f"{BASE}{citizen.pk}/edit-login/",
        {"mobile": "01812345678", "reason": "x"},
        format="json",
    )
    assert res.status_code == 409
    citizen.refresh_from_db()
    assert citizen.phone == "+8801712344521"
    assert kc.users["kc-1"]["username"] == "01712344521"  # put back
    undo = [c for c in kc.calls if c[0] == "update_login"][-1]
    assert undo[2]["username"] == "01712344521"


def test_a_username_keycloak_ignores_is_undone_and_reported(boss, citizen, kc):
    kc.ignore_username = True
    res = _login(boss, citizen, username="new-name", reason="x")
    assert res.status_code == 503
    citizen.refresh_from_db()
    assert citizen.phone == "+8801712344521"


def test_the_old_contact_is_told_after_the_change(
    boss, citizen, monkeypatch, django_capture_on_commit_callbacks
):
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr("apps.notify.sms.queue", lambda **kw: sent.append(kw))
    with django_capture_on_commit_callbacks(execute=True):
        _login(boss, citizen, mobile="01812345678", reason="x")
    old = [s for s in sent if s["to_number"] == "+8801712344521"]
    assert (
        old and "লগইন মোবাইল বদলেছে" in old[0]["text"]
    )  # the notice follows the citizen language (review M5)
    assert "01812345678" not in old[0]["text"]  # the notice carries no contact


# ------------------------------------------------------------------ personal details


def test_the_name_and_address_change_and_keycloak_follows(boss, citizen, kc):
    res = api(boss).post(
        f"{BASE}{citizen.pk}/edit-profile/",
        {"name_bn": "করিম", "name_en": "KARIM", "present_address": "ধানমন্ডি ৩"},
        format="json",
    )
    assert res.status_code == 200, res.content
    citizen.refresh_from_db()
    assert (citizen.full_name_bn, citizen.full_name_en) == ("করিম", "KARIM")
    assert citizen.person.present_address == "ধানমন্ডি ৩" and citizen.person.name_bn == "করিম"
    assert kc.last("update_user")[1]["first_name"] == "KARIM"
    assert _audit_of(citizen, "citizen_edit_profile").after["full_name_en"] == "KARIM"


def test_a_date_of_birth_from_the_nid_check_cannot_be_changed(boss, citizen):
    citizen.person.nid_verify_status = "API_VERIFIED"
    citizen.person.save()
    res = api(boss).post(
        f"{BASE}{citizen.pk}/edit-profile/", {"date_of_birth": "1980-01-01"}, format="json"
    )
    assert res.status_code == 422
    assert res.json()["code"] == "CITIZEN_ACCOUNT_DOB_FROM_NID"


def test_keycloak_refusing_a_name_change_leaves_the_name(boss, citizen, kc):
    kc.fail.add("update_user")
    res = api(boss).post(
        f"{BASE}{citizen.pk}/edit-profile/", {"name_en": "NEW NAME"}, format="json"
    )
    assert res.status_code == 503
    citizen.refresh_from_db()
    assert citizen.full_name_en != "NEW NAME"


# ------------------------------------------------------------------ password


def test_a_reset_link_goes_by_sms_or_by_email_and_only_where_there_is_an_address(
    boss, citizen, make_citizen
):
    res = api(boss).post(f"{BASE}{citizen.pk}/reset-link/", {"channel": "SMS"}, format="json")
    assert res.status_code == 200, res.content
    assert Otp.objects.filter(user=citizen, purpose="SET_PASSWORD", channel="SMS").exists()
    assert _audit_of(citizen, "citizen_reset_link").after["channel"] == "SMS"
    assert EventLog.objects.filter(code="citizen_account.password_reset_by_officer").exists()
    # a mobile-only account has no e-mail to send to
    no_mail = api(boss).post(f"{BASE}{citizen.pk}/reset-link/", {"channel": "EMAIL"}, format="json")
    assert no_mail.status_code == 422
    assert no_mail.json()["code"] == "CITIZEN_ACCOUNT_NO_CHANNEL"
    with_mail = make_citizen(email="has.mail@example.com", keycloak_sub="kc-2")
    ok = api(boss).post(f"{BASE}{with_mail.pk}/reset-link/", {"channel": "EMAIL"}, format="json")
    assert ok.status_code == 200, ok.content
    assert Otp.objects.filter(user=with_mail, channel="EMAIL").exists()


def test_the_temporary_password_is_set_once_forces_a_change_and_is_nowhere_else(
    boss, citizen, kc, caplog
):
    caplog.set_level(logging.DEBUG)
    res = api(boss).post(f"{BASE}{citizen.pk}/temporary-password/", {}, format="json")
    assert res.status_code == 200
    assert res["Cache-Control"] == "no-store"
    password = res.json()["temporary_password"]
    assert (
        len(password) >= 12 and password != password.lower() and any(c.isdigit() for c in password)
    )
    args, kwargs = kc.last("reset_password")
    assert args == ("kc-1", password) and kwargs == {"temporary": True}  # a forced change
    assert "logout_user" in kc.names()  # every open session ends
    # the value is in the answer only
    assert password not in caplog.text
    for row in AuditLog.objects.all():
        assert password not in str(row.before) + str(row.after)
    for event in EventLog.objects.all():
        assert password not in str(event.payload)
    assert password not in api(boss).get(f"{BASE}{citizen.pk}/history/").content.decode()
    assert _audit_of(citizen, "citizen_temporary_password") is not None
    again = api(boss).post(f"{BASE}{citizen.pk}/temporary-password/", {}, format="json")
    assert again.json()["temporary_password"] != password


def test_only_a_role_with_the_permission_may_set_a_temporary_password(staff_user, citizen):
    admin = staff_user(*[p for p in ALL if p != "citizen_account.set_password"])
    res = api(admin).post(f"{BASE}{citizen.pk}/temporary-password/", {}, format="json")
    assert res.status_code == 403


# ------------------------------------------------------------------ lock, logout, relink


def test_lock_blocks_the_account_and_ends_its_sessions_and_unlock_restores_it(boss, citizen, kc):
    assert (
        api(boss).post(f"{BASE}{citizen.pk}/lock/", {"reason": ""}, format="json").status_code
        == 422
    )
    res = api(boss).post(f"{BASE}{citizen.pk}/lock/", {"reason": "fraud report"}, format="json")
    assert res.status_code == 200, res.content
    citizen.refresh_from_db()
    assert citizen.is_active is False and kc.users["kc-1"]["enabled"] is False
    assert "logout_user" in kc.names()
    assert EventLog.objects.filter(code="citizen_account.locked").exists()
    # locking twice changes nothing
    assert (
        api(boss).post(f"{BASE}{citizen.pk}/lock/", {"reason": "again"}, format="json").status_code
        == 422
    )
    res = api(boss).post(f"{BASE}{citizen.pk}/unlock/", {"reason": "cleared"}, format="json")
    assert res.status_code == 200
    citizen.refresh_from_db()
    assert citizen.is_active is True and kc.users["kc-1"]["enabled"] is True
    assert EventLog.objects.filter(code="citizen_account.unlocked").exists()


def test_when_keycloak_cannot_lock_the_database_stays_active(boss, citizen, kc):
    kc.fail.add("set_enabled")
    res = api(boss).post(f"{BASE}{citizen.pk}/lock/", {"reason": "x"}, format="json")
    assert res.status_code == 503
    citizen.refresh_from_db()
    assert citizen.is_active is True


def test_when_the_logout_fails_after_the_disable_the_account_is_enabled_again(boss, citizen, kc):
    kc.fail.add("logout_user")
    res = api(boss).post(f"{BASE}{citizen.pk}/lock/", {"reason": "x"}, format="json")
    assert res.status_code == 503
    citizen.refresh_from_db()
    assert citizen.is_active is True and kc.users["kc-1"]["enabled"] is True


def test_logout_everywhere_calls_keycloak_and_is_audited(boss, citizen, kc):
    assert api(boss).post(f"{BASE}{citizen.pk}/logout/", {}, format="json").status_code == 200
    assert kc.last("logout_user")[0] == ("kc-1",)
    assert _audit_of(citizen, "citizen_logout_all") is not None


def test_relink_moves_the_account_and_refuses_a_person_who_has_an_account(
    boss, citizen, make_citizen
):
    target = make_person(boss, nid=fake_nid(), name_en="OTHER PERSON")
    res = api(boss).post(
        f"{BASE}{citizen.pk}/relink/",
        {"person_id": str(target.pk), "reason": "wrong NID at set-up"},
        format="json",
    )
    assert res.status_code == 200, res.content
    citizen.refresh_from_db()
    assert citizen.person_id == target.pk
    taken = make_citizen(person=make_person(boss, nid=fake_nid()), email="t@example.com")
    again = api(boss).post(
        f"{BASE}{citizen.pk}/relink/",
        {"person_id": str(taken.person_id), "reason": "x"},
        format="json",
    )
    assert again.status_code == 422
    assert again.json()["code"] == "RELINK_TARGET_TAKEN"


# ------------------------------------------------------------------ the hourly limit


def test_an_officer_may_make_only_so_many_changes_an_hour(boss, citizen):
    from datetime import date

    from apps.core.models import Setting
    from apps.core.settings_registry import get_def

    definition = get_def("CITIZEN_ACCOUNT_CHANGES_PER_HOUR")
    assert definition is not None and definition.default == 60
    Setting.objects.create(
        code="CITIZEN_ACCOUNT_CHANGES_PER_HOUR",
        group="citizen",
        value=2,
        effective_from=date(2000, 1, 1),
    )
    for _ in range(2):
        assert api(boss).post(f"{BASE}{citizen.pk}/logout/", {}, format="json").status_code == 200
    res = api(boss).post(f"{BASE}{citizen.pk}/logout/", {}, format="json")
    assert res.status_code == 429
    assert res.json()["code"] == "CITIZEN_ACCOUNT_RATE_LIMIT"


def test_a_refused_form_does_not_use_up_the_hourly_limit(boss, citizen):
    """X11 I-07: only a change that is really tried counts."""
    from datetime import date

    from apps.core.models import Setting

    Setting.objects.create(
        code="CITIZEN_ACCOUNT_CHANGES_PER_HOUR",
        group="citizen",
        value=1,
        effective_from=date(2000, 1, 1),
    )
    for path, body in (
        ("edit-profile", {}),
        ("reset-link", {"channel": "EMAIL"}),  # the account has no real e-mail
        ("unlock", {"reason": "already open"}),
    ):
        res = api(boss).post(f"{BASE}{citizen.pk}/{path}/", body, format="json")
        assert 400 <= res.status_code < 429, (path, res.content)
    assert api(boss).post(f"{BASE}{citizen.pk}/logout/", {}, format="json").status_code == 200


@pytest.mark.parametrize("path", ["temporary-password", "logout"])
def test_no_login_change_without_its_audit_record(boss, citizen, kc, monkeypatch, path):
    """X11 I-07: when the record cannot be written, Keycloak is not touched."""
    from apps.citizen import account_admin

    def broken(**kwargs):
        raise RuntimeError("audit store down")

    monkeypatch.setattr(account_admin.audit, "record", broken)
    act = (
        account_admin.set_temporary_password
        if path == "temporary-password"
        else account_admin.logout_all
    )
    with pytest.raises(RuntimeError):
        act(actor=boss, user=citizen)
    assert not {"reset_password", "logout_user"} & set(kc.names())


def test_a_nid_typed_into_the_free_text_search_is_refused_on_get(boss, citizen):
    for path in (BASE, BASE + "export/"):
        for nid in ("1234567890", "1234567890123", "12345678901234567"):
            res = api(boss).get(path, {"q": nid})
            assert res.status_code == 400, (path, nid)
            assert res.json()["code"] == "NID_IN_QUERY"
    assert api(boss).get(BASE, {"q": "0171234"}).status_code == 200  # a short number is no NID


@pytest.mark.parametrize(
    "name", ["ab", "01712344999", "+8801712344999", "a@b.com", "bad name", "x" * 65]
)
def test_a_username_that_looks_like_a_contact_or_is_malformed_is_refused(boss, citizen, kc, name):
    res = api(boss).post(
        f"{BASE}{citizen.pk}/edit-login/", {"username": name, "reason": "test"}, format="json"
    )
    assert res.status_code == 400
    assert res.json()["code"] == "CITIZEN_ACCOUNT_USERNAME_INVALID"
    assert "update_login" not in kc.names()


def test_a_failed_logout_does_not_hide_the_temporary_password(boss, citizen, kc):
    kc.fail.add("logout_user")
    res = api(boss).post(f"{BASE}{citizen.pk}/temporary-password/", {}, format="json")
    assert res.status_code == 200
    assert res.json()["temporary_password"]
    assert _audit_of(citizen, "citizen_temporary_password") is not None


def test_a_failed_undo_leaves_an_audit_row_for_the_administrator(boss, citizen, kc, monkeypatch):
    real = audit.record

    def boom(*args, **kwargs):
        if kwargs.get("after", {}).get("action") == "citizen_change_login":
            kc.fail.add("update_login")  # the undo will fail too
            raise IntegrityError("the database refused")
        return real(*args, **kwargs)

    monkeypatch.setattr("apps.citizen.account_admin.audit.record", boom)
    res = api(boss).post(
        f"{BASE}{citizen.pk}/edit-login/", {"mobile": "01812345678", "reason": "x"}, format="json"
    )
    assert res.status_code == 409
    row = AuditLog.objects.filter(entity="iam.user", entity_id=str(citizen.pk)).filter(
        after__action="citizen_account_undo_failed"
    )
    assert row.count() == 1


@pytest.mark.parametrize(
    ("path", "payload", "kc_call"),
    [
        ("edit-login/", {"mobile": "01812345678", "reason": "x"}, "update_login"),
        ("edit-profile/", {"name_en": "Rahim Uddin New"}, "update_user"),
        ("lock/", {"reason": "x"}, "set_enabled"),
    ],
)
def test_every_keycloak_changing_action_holds_the_row_lock_first(
    boss, citizen, kc, monkeypatch, path, payload, kc_call
):
    """The row is locked (``FOR UPDATE``) before the first Keycloak call, so removing
    ``select_for_update`` makes this fail (independent review M1/M2)."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    real = getattr(keycloak_admin, kc_call)
    at_call: list[bool] = []
    ctx = CaptureQueriesContext(connection)

    def spy(*args, **kwargs):
        at_call.append(any("FOR UPDATE" in q["sql"] for q in ctx.captured_queries))
        return real(*args, **kwargs)

    monkeypatch.setattr(keycloak_admin, kc_call, spy)
    with ctx:
        res = api(boss).post(f"{BASE}{citizen.pk}/{path}", payload, format="json")
    assert res.status_code == 200, res.content
    assert at_call and all(at_call)


def test_the_csv_export_neutralises_formula_cells(boss, citizen):
    citizen.full_name_en = "=HYPERLINK(1)"
    citizen.save(update_fields=["full_name_en"])
    res = api(boss).get(BASE + "export/")
    assert res.status_code == 200
    body = res.content.decode()
    assert "'=HYPERLINK(1)" in body
