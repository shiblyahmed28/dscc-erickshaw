"""X3.1: the shared licence record — numbers, validity, actions, quota, jobs, QR, PDF, pages."""

import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from django.db import connections, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import numbering, settings_registry
from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog, EventLog
from apps.fleet import manufacturers
from apps.fleet.models import QrToken
from apps.iam.enums import ScopeType
from apps.licensing import documents, jobs, numbers, selectors, services
from apps.licensing.enums import LicenceEventType, LicenceKind, LicenceStatus
from apps.licensing.models import Licence, LicenceEvent

from .conftest import issue

pytestmark = pytest.mark.django_db
API = "/api/v1/licensing/licences/"
PERSON_KINDS = ("LEARNER", "DRIVING", "GARAGE", "CHARGING")


def _company(organisation_id) -> Licence:
    found = selectors.manufacturer_licence(organisation_id)
    assert found is not None
    return found


def client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def model_licence(officer, holder, company_licence, quota=2):
    return issue(
        officer,
        "MODEL",
        holder_person=holder,
        organisation=company_licence.organisation,
        parent=company_licence,
        quota_total=quota,
    )


# ------------------------------------------------------------------ numbers and validity


@pytest.mark.parametrize(
    ("kind", "pattern"),
    [
        ("LEARNER", r"DSCC-LRN-\d{4}-\d{6}"),
        ("DRIVING", r"DSCC-DL-\d{4}-\d{6}"),
        ("GARAGE", r"DSCC-GRL-\d{4}-\d{5}"),
        ("CHARGING", r"DSCC-CPL-\d{4}-\d{5}"),
    ],
)
def test_each_person_kind_gets_its_default_number_and_validity(officer, holder, kind, pattern):
    licence = issue(officer, kind, holder_person=holder)
    year = timezone.localdate().year
    assert re.fullmatch(pattern, licence.licence_no)
    assert licence.licence_no.endswith("1") and str(year) in licence.licence_no
    amount, unit = numbers.validity_of(kind, on=licence.valid_from)
    assert (amount, unit) == {"LEARNER": (90, "D"), "DRIVING": (60, "M")}.get(kind, (12, "M"))
    assert licence.valid_until == numbers.valid_until(kind, licence.valid_from)
    assert licence.status == LicenceStatus.ACTIVE and licence.issued_by == officer


def test_the_validity_ends_the_day_before(officer, holder):
    assert numbers.valid_until("GARAGE", date(2026, 1, 15)) == date(2027, 1, 14)
    assert numbers.valid_until("LEARNER", date(2026, 1, 1)) == date(2026, 3, 31)  # 90 days
    assert numbers.valid_until("DRIVING", date(2026, 2, 28)) == date(2031, 2, 27)


def test_the_manufacturer_and_model_kinds_have_their_patterns(officer, holder, company_licence):
    model = model_licence(officer, holder, company_licence)
    assert re.fullmatch(r"DSCC-MDL-\d{4}-\d{5}", model.licence_no)
    assert model.valid_until is None and model.parent == company_licence
    company = issue(officer, "MANUFACTURER", holder_person=holder, organisation=holder_org(officer))
    assert re.fullmatch(r"DSCC-MFL-\d{4}-\d{5}", company.licence_no)


def holder_org(actor):
    from apps.iam.services import organisations

    return organisations.create_manufacturer_organisation(
        actor=actor, code="NEWCO", name_bn="নতুন কোম্পানি", name_en="New Co"
    )


def test_a_changed_pattern_numbers_new_licences_only(officer, holder):
    first = issue(officer, "DRIVING", holder_person=holder)
    setting.change_setting(
        actor=officer, key="LICENCE_NUMBER_PATTERN_DRIVING", value="{CITY}/EDL/{SEQ:4}"
    )
    other = issue(officer, "DRIVING", holder_person=holder_two(officer))
    first.refresh_from_db()
    assert first.licence_no.startswith("DSCC-DL-")  # issued numbers never change
    assert other.licence_no == "DSCC/EDL/0001"  # no year: its own series, counting on for ever


def test_a_number_the_series_has_not_reached_is_stepped_over(officer, holder):
    """X9.1 (found by the garage e2e spec): a licence numbered outside the series — a demo
    licence adopted by a migration, one recorded from the administrator's data — holds the
    number the series would hand out next. The first real licence must not meet it (it used to
    fail with ``LICENCE_NUMBER_TAKEN``): the next free number is taken, and none is reused."""
    probe = issue(officer, "DRIVING", holder_person=holder)
    number = probe.licence_no
    series = f"LIC-DRIVING-{timezone.localdate().year}"
    # put the series back, as a series that lags behind the numbers already held
    from apps.core.models import NumberSequence

    NumberSequence.objects.filter(key=series).update(next_value=1)
    other = issue(officer, "DRIVING", holder_person=holder_two(officer))
    assert other.licence_no != number
    assert other.licence_no.endswith("000002")


def holder_two(actor):
    from apps.person.tests.factories import make_person

    return make_person(actor, name_bn="জাহিদ হাসান", name_en="ZAHID HASAN", mobile="01912345670")


def test_the_city_code_and_the_year_go_into_the_number(officer, holder):
    setting.change_setting(actor=officer, key="CITY_CODE", value="NCC")
    with transaction.atomic():
        number = numbering.pattern_number("LIC-T", "{CITY}-T-{YYYY}-{SEQ:3}", year=2031)
        again = numbering.pattern_number("LIC-T", "{CITY}-T-{YYYY}-{SEQ:3}", year=2032)
    assert number == "NCC-T-2031-001"
    assert again == "NCC-T-2032-001"  # a pattern with a year counts from 1 every year


@pytest.mark.parametrize(
    "bad",
    ["{CITY}-MFL", "{CITY}-{NAME}-{SEQ:5}", "X-{SEQ:5}{SEQ:4}", "x-{SEQ:5}", "A-{SEQ:2}"],
)
def test_a_bad_pattern_is_refused_by_the_setting_and_the_numbering(officer, bad):
    with pytest.raises(BusinessRuleError) as exc:
        setting.change_setting(actor=officer, key="LICENCE_NUMBER_PATTERN_GARAGE", value=bad)
    assert exc.value.code == "SETTING_INVALID"
    with pytest.raises(BusinessRuleError) as exc2, transaction.atomic():
        numbering.pattern_number("LIC-X", bad, year=2026)
    assert exc2.value.code == "NUMBER_PATTERN_INVALID"


def test_the_registry_and_the_numbering_accept_the_same_patterns():
    for kind in LicenceKind.values:
        definition = settings_registry.get_def(f"LICENCE_NUMBER_PATTERN_{kind}")
        assert definition is not None and definition.pattern == numbering.PATTERN_RE
        assert re.fullmatch(numbering.PATTERN_RE, definition.default)


def test_a_bad_validity_is_refused(officer, holder):
    with pytest.raises(BusinessRuleError):
        setting.change_setting(actor=officer, key="LICENCE_VALIDITY_GARAGE", value="12Y")
    setting.change_setting(actor=officer, key="LICENCE_VALIDITY_GARAGE", value="30D")
    licence = issue(officer, "GARAGE", holder_person=holder)
    assert licence.valid_until == licence.valid_from + timedelta(days=29)
    with pytest.raises(BusinessRuleError) as exc:
        numbers.validity_of("MODEL", on=timezone.localdate())
    assert exc.value.code == "LICENCE_KIND_INVALID"


@pytest.mark.django_db(transaction=True)
def test_parallel_issues_get_unique_consecutive_numbers(django_user_model):
    from apps.person.tests.factories import make_person

    actor = django_user_model.objects.create_user(
        "parallel@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    people = [
        make_person(actor, name_bn="রাশেদ", name_en=f"RASHED {i}", mobile=f"0171100{i:04d}")
        for i in range(12)
    ]
    start = threading.Barrier(12)

    def worker(person) -> str:
        try:
            start.wait()
            return services.issue(actor=actor, kind="DRIVING", holder_person=person).licence_no
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(worker, people))
    year = timezone.localdate().year
    assert sorted(results) == [f"DSCC-DL-{year}-{n:06d}" for n in range(1, 13)]


# ------------------------------------------------------------------ issue rules


def test_a_person_always_holds_a_licence_and_the_company_too_for_its_kinds(
    officer, holder, company_licence
):
    with pytest.raises(BusinessRuleError) as exc:
        issue(officer, "DRIVING")
    assert exc.value.code == "LICENCE_HOLDER_REQUIRED"
    with pytest.raises(BusinessRuleError):
        issue(officer, "MODEL", holder_person=holder, parent=company_licence, quota_total=1)
    with pytest.raises(BusinessRuleError) as no_quota:
        model_licence(officer, holder, company_licence, quota=0)
    assert no_quota.value.code == "VALIDATION"
    with pytest.raises(BusinessRuleError) as quota_elsewhere:
        issue(officer, "GARAGE", holder_person=holder, quota_total=5)
    assert quota_elsewhere.value.code == "LICENCE_KIND_INVALID"


def test_one_live_licence_per_subject(officer, holder):
    from apps.fleet.tests.factories import make_garage, make_ward, make_zone

    garage = make_garage(make_ward(71, make_zone("Z91")), licensed=False)
    first = issue(officer, "GARAGE", holder_person=holder, subject=garage, ward=garage.ward)
    with pytest.raises(ConflictError) as exc:
        issue(officer, "GARAGE", holder_person=holder, subject=garage)
    assert exc.value.code == "LICENCE_ALREADY_HELD"
    services.cancel(actor=officer, licence=first, reason="premises closed")
    again = issue(officer, "GARAGE", holder_person=holder, subject=garage)
    assert again.subject == garage and selectors.subject_label(again)["en"] == garage.name_en


def test_issuing_writes_an_event_an_audit_row_and_a_qr(officer, holder):
    licence = issue(officer, "DRIVING", holder_person=holder)
    assert list(licence.events.values_list("type", flat=True)) == [LicenceEventType.ISSUED]
    assert AuditLog.objects.filter(entity="licensing.licence", entity_id=str(licence.pk)).exists()
    token = QrToken.objects.get(target_type="LICENCE", target_id=licence.pk)
    assert token.revoked_at is None and len(token.token) >= 20


# ------------------------------------------------------------------ actions


def test_the_holder_is_told_why_and_sees_the_reason(officer, holder, django_user_model):
    licence = issue(officer, "DRIVING", holder_person=holder)
    me = django_user_model.objects.create_user(
        "salma@example.com", None, user_type="CITIZEN", person=holder
    )

    def mine():
        return client(me).get("/api/v1/citizen/licences/").json()[0]["status_reason"]

    services.suspend(actor=officer, licence=licence, reason="medical check due")
    assert mine() == "medical check due"
    services.reinstate(actor=officer, licence=licence, reason="certificate shown")
    assert mine() == ""  # an active licence carries no reason
    services.cancel(actor=officer, licence=licence, reason="false documents")
    assert mine() == "false documents"
    for code, why in (
        ("licence.suspended", "medical check due"),
        ("licence.reinstated", "certificate shown"),
        ("licence.cancelled", "false documents"),
    ):
        sent = EventLog.objects.get(code=code)
        assert sent.payload == {"licence": str(licence.pk), "reason": why}


def test_suspend_reinstate_cancel_move_the_status_with_a_reason_and_an_event(officer, holder):
    licence = issue(officer, "DRIVING", holder_person=holder)
    with pytest.raises(BusinessRuleError) as no_reason:
        services.suspend(actor=officer, licence=licence, reason="  ")
    assert no_reason.value.code == "LICENCE_REASON_REQUIRED"
    licence = services.suspend(actor=officer, licence=licence, reason="medical check due")
    assert licence.status == LicenceStatus.SUSPENDED and not selectors.is_valid(licence)
    with pytest.raises(BusinessRuleError) as twice:
        services.suspend(actor=officer, licence=licence, reason="again")
    assert twice.value.code == "LICENCE_STATUS_INVALID"
    licence = services.reinstate(actor=officer, licence=licence, reason="certificate shown")
    assert licence.status == LicenceStatus.ACTIVE and selectors.is_valid(licence)
    licence = services.cancel(actor=officer, licence=licence, reason="false documents")
    assert licence.status == LicenceStatus.CANCELLED
    with pytest.raises(BusinessRuleError):
        services.reinstate(actor=officer, licence=licence, reason="no")
    types = list(licence.events.order_by("at").values_list("type", "reason"))
    assert types[1:] == [
        ("SUSPENDED", "medical check due"),
        ("REINSTATED", "certificate shown"),
        ("CANCELLED", "false documents"),
    ]
    actions = set(
        AuditLog.objects.filter(entity="licensing.licence", entity_id=str(licence.pk)).values_list(
            "action", flat=True
        )
    )
    assert {"SUSPEND", "REINSTATE", "CANCEL"} <= actions


def test_an_expired_licence_cannot_be_reinstated(officer, holder):
    licence = issue(officer, "DRIVING", holder_person=holder)
    services.suspend(actor=officer, licence=licence, reason="check")
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=timezone.localdate() - timedelta(days=10),
        valid_until=timezone.localdate() - timedelta(days=1),
    )
    with pytest.raises(BusinessRuleError) as exc:
        services.reinstate(actor=officer, licence=licence, reason="back")
    assert exc.value.code == "LICENCE_NOT_VALID"


def test_the_actions_need_their_own_permission(officer, holder, grant, django_user_model):
    licence = issue(officer, "DRIVING", holder_person=holder)
    viewer = django_user_model.objects.create_user("viewer@dscc.local", "pw", user_type="STAFF")
    grant(viewer, "page.licences")
    for action in ("suspend", "reinstate", "cancel"):
        resp = client(viewer).post(f"{API}{licence.pk}/{action}/", {"reason": "x"}, format="json")
        assert resp.status_code == 403, action
    suspender = django_user_model.objects.create_user("susp@dscc.local", "pw", user_type="STAFF")
    grant(suspender, "page.licences", "licence.suspend")
    resp = client(suspender).post(f"{API}{licence.pk}/suspend/", {"reason": "x"}, format="json")
    assert resp.status_code == 200 and resp.json()["status"] == "SUSPENDED"
    assert (
        client(suspender)
        .post(f"{API}{licence.pk}/cancel/", {"reason": "x"}, format="json")
        .status_code
        == 403
    )
    reinstater = django_user_model.objects.create_user("rein@dscc.local", "pw", user_type="STAFF")
    grant(reinstater, "page.licences", "licence.reinstate")
    resp = client(reinstater).post(f"{API}{licence.pk}/reinstate/", {"reason": ""}, format="json")
    assert resp.status_code == 422 and resp.json()["code"] == "LICENCE_REASON_REQUIRED"


def test_a_status_change_remakes_the_pdf_after_commit(
    officer, holder, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        licence = issue(officer, "DRIVING", holder_person=holder)
    licence.refresh_from_db()
    first = licence.pdf_file_id
    assert first is not None
    with django_capture_on_commit_callbacks(execute=True):
        services.suspend(actor=officer, licence=licence, reason="check")
    licence.refresh_from_db()
    assert licence.pdf_file_id not in (None, first)
    html = documents.context(licence)
    assert html["status_bn"] == "স্থগিত" and not html["is_active"]


# ------------------------------------------------------------------ quota


def test_the_model_quota_is_used_under_a_lock_and_closes_the_licence(
    officer, holder, company_licence
):
    model = model_licence(officer, holder, company_licence, quota=3)
    model = services.use_quota(actor=officer, licence=model, count=2)
    assert model.quota_used == 2 and model.status == LicenceStatus.ACTIVE
    with pytest.raises(BusinessRuleError) as over:
        services.use_quota(actor=officer, licence=model, count=2)
    assert over.value.code == "LICENCE_QUOTA_FULL"
    model = services.use_quota(actor=officer, licence=model)
    assert model.quota_used == 3 and model.status == LicenceStatus.CLOSED
    assert set(model.events.values_list("type", flat=True)) >= {"QUOTA_USED", "CLOSED"}
    with pytest.raises(BusinessRuleError) as closed:
        services.use_quota(actor=officer, licence=model)
    assert closed.value.code == "LICENCE_NOT_VALID"


def test_a_model_follows_its_company_licence(officer, holder, company_licence):
    model = model_licence(officer, holder, company_licence)
    assert selectors.is_valid(model)
    services.suspend(actor=officer, licence=company_licence, reason="factory closed")
    model.refresh_from_db()
    assert not selectors.is_valid(model)
    with pytest.raises(BusinessRuleError) as exc:
        services.use_quota(actor=officer, licence=model)
    assert exc.value.code == "LICENCE_NOT_VALID"
    with pytest.raises(BusinessRuleError):
        model_licence(officer, holder, company_licence)  # no new model under a suspended company


def test_only_a_model_has_a_quota(officer, holder):
    licence = issue(officer, "GARAGE", holder_person=holder)
    with pytest.raises(BusinessRuleError) as exc:
        services.use_quota(actor=officer, licence=licence)
    assert exc.value.code == "LICENCE_KIND_INVALID"


@pytest.mark.django_db(transaction=True)
def test_parallel_quota_use_never_goes_over(django_user_model):
    from apps.fleet import services as fleet_services
    from apps.person.tests.factories import make_person

    actor = django_user_model.objects.create_user(
        "quota@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    maker = fleet_services.create_manufacturer(
        actor=actor,
        code="QTA",
        name_bn="কোটা",
        name_en="Quota Motors",
        licence_no="MFL-QTA",
        licence_valid_to=timezone.localdate() + timedelta(days=100),
    )
    company = _company(maker.organisation_id)
    model = services.issue(
        actor=actor,
        kind="MODEL",
        holder_person=make_person(actor),
        organisation=maker.organisation,
        parent=company,
        quota_total=5,
    )
    start = threading.Barrier(10)

    def worker(_: int) -> bool:
        try:
            start.wait()
            services.use_quota(actor=actor, licence=model)
            return True
        except BusinessRuleError:
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(worker, range(10)))
    model.refresh_from_db()
    assert results.count(True) == 5 and model.quota_used == 5
    assert model.status == LicenceStatus.CLOSED


# ------------------------------------------------------------------ jobs


def test_the_expiry_job_expires_active_and_suspended_licences_once(officer, holder):
    today = timezone.localdate()
    past, suspended, current = (
        issue(officer, "LEARNER", holder_person=holder),
        issue(officer, "DRIVING", holder_person=holder_two(officer)),
        issue(officer, "GARAGE", holder_person=holder),
    )
    services.suspend(actor=officer, licence=suspended, reason="check")
    Licence.objects.filter(pk__in=[past.pk, suspended.pk]).update(
        valid_from=today - timedelta(days=100), valid_until=today - timedelta(days=1)
    )
    assert jobs.expire_due(today) == 2
    assert jobs.expire_due(today) == 0  # a repeat run does nothing
    statuses = dict(Licence.objects.values_list("pk", "status"))
    assert statuses[past.pk] == statuses[suspended.pk] == LicenceStatus.EXPIRED
    assert statuses[current.pk] == LicenceStatus.ACTIVE
    assert EventLog.objects.filter(code="licence.expired").count() == 2
    assert LicenceEvent.objects.filter(type="EXPIRED").count() == 2


def test_one_failed_expiry_does_not_stop_the_others(officer, holder, monkeypatch):
    today = timezone.localdate()
    a = issue(officer, "LEARNER", holder_person=holder)
    b = issue(officer, "LEARNER", holder_person=holder_two(officer))
    Licence.objects.update(valid_from=today - timedelta(days=100), valid_until=today)
    real = jobs._expire_one

    def flaky(pk, day):
        if pk == a.pk:
            raise RuntimeError("boom")
        return real(pk, day)

    monkeypatch.setattr(jobs, "_expire_one", flaky)
    assert jobs.expire_due(today + timedelta(days=1)) == 1
    assert Licence.objects.get(pk=b.pk).status == LicenceStatus.EXPIRED


def test_reminders_go_at_each_setting_day_once(officer, holder):
    today = timezone.localdate()
    licence = issue(officer, "GARAGE", holder_person=holder)
    for days in (30, 7, 1):
        Licence.objects.filter(pk=licence.pk).update(valid_until=today + timedelta(days=days))
        assert jobs.remind_expiring(today) == 1
        assert jobs.remind_expiring(today) == 0
    sent = EventLog.objects.filter(code="licence.expiring")
    assert sorted(e.payload["days_left"] for e in sent) == [1, 7, 30]
    setting.change_setting(actor=officer, key="LICENCE_REMINDER_DAYS", value=[14])
    Licence.objects.filter(pk=licence.pk).update(valid_until=today + timedelta(days=14))
    assert jobs.reminder_days(today) == [14]
    assert jobs.remind_expiring(today) == 1


def test_the_daily_task_runs_both_jobs(officer, holder):
    from apps.licensing import tasks

    assert tasks.daily(str(timezone.localdate())) == {"expired": 0, "reminded": 0}


def test_the_licence_events_reach_the_holder_and_the_company(officer, holder, company_licence):
    from apps.notify import audiences, catalogue

    licence = issue(officer, "DRIVING", holder_person=holder)
    ctx = catalogue.build("licence.expiring", {"licence": str(licence.pk), "days_left": 7})
    assert ctx is not None and ctx.applicant == holder
    assert ctx.values["licence_no"] == licence.licence_no and ctx.values["days_left"] == "7"
    assert ctx.officer_path == f"/officer/licences/{licence.pk}"
    company = catalogue.build("licence.expired", {"licence": str(company_licence.pk)})
    assert company is not None
    assert company.values["organisation_code"] == company_licence.organisation.code
    assert audiences.resolve("APPLICANT", ctx)[0].person == holder
    assert catalogue.build("licence.expired", {"licence": None}) is None


# ------------------------------------------------------------------ done when (1): every kind


@pytest.mark.parametrize("kind", [k for k in LicenceKind.values if k != "MANUFACTURER"])
def test_every_kind_is_made_numbered_printed_and_expired(officer, holder, company_licence, kind):
    from apps.core import pdf

    if kind == "MODEL":
        licence = model_licence(officer, holder, company_licence)
        # a model ends with its company licence
        Licence.objects.filter(pk=company_licence.pk).update(
            valid_from=timezone.localdate() - timedelta(days=30),
            valid_until=timezone.localdate() - timedelta(days=1),
        )
        assert jobs.expire_due() == 1
        assert not selectors.is_valid(Licence.objects.get(pk=licence.pk))
    else:
        licence = issue(officer, kind, holder_person=holder)
        Licence.objects.filter(pk=licence.pk).update(valid_until=licence.valid_from)
        assert jobs.expire_due(licence.valid_from + timedelta(days=1)) == 1
        licence.refresh_from_db()
        assert licence.status == LicenceStatus.EXPIRED
    context = documents.context(licence)
    assert context["licence_no"] == licence.licence_no and context["qr"].startswith("data:")
    body = pdf.render_bytes(documents.TEMPLATE, context)
    assert body.startswith(b"%PDF") and len(body) > 10_000


def test_the_pdf_says_what_revision_x_requires():
    from django.template.loader import render_to_string

    def html(kind):
        return render_to_string(
            documents.TEMPLATE,
            {
                "city": {"name_bn": "শহর", "name_en": "City"},
                "title_bn": documents.TITLES[kind][0],
                "note_bn": documents.NOTES.get(kind, ("", ""))[0],
                "holder": {"bn": "ক", "en": "K"},
                "subject": {"bn": "", "en": ""},
                "issued_on": {"bn": "", "en": ""},
                "valid_from": {"bn": "", "en": ""},
                "valid_until": {"bn": "", "en": ""},
                "signatory": {},
                "is_active": True,
            },
        )

    assert "বিআরটিএ" not in html("DRIVING") and "BRTA" not in html("DRIVING")  # ADR-X89
    # X6.1 (ADR-X52): the learner permit's note is the prompt's exact text
    assert "শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না" in html("LEARNER")
    assert "লাইসেন্স নম্বর" in html("GARAGE")


# ------------------------------------------------------------------ QR


def test_the_licence_qr_opens_the_profile_for_staff_and_nothing_for_citizens(
    officer, holder, grant, django_user_model
):
    licence = issue(officer, "DRIVING", holder_person=holder)
    token = QrToken.objects.get(target_type="LICENCE", target_id=licence.pk).token
    url = f"/api/v1/qr/{token}/resolve/"
    staff = django_user_model.objects.create_user("scan@dscc.local", "pw", user_type="STAFF")
    grant(staff, "profile.view_via_qr")
    body = client(staff).get(url).json()
    assert body == {
        "result": "OK",
        "target_type": "LICENCE",
        "target_id": str(licence.pk),
        "path": f"/licences/{licence.pk}",
    }
    citizen = django_user_model.objects.create_user(
        "c-scan@example.com", None, user_type="CITIZEN", person=holder
    )
    answer = client(citizen).get(url)
    assert answer.status_code == 200 and answer.json() == {"result": "CITIZEN"}
    plain = django_user_model.objects.create_user("plain@dscc.local", "pw", user_type="STAFF")
    assert client(plain).get(url).status_code == 403


# ------------------------------------------------------------------ officer pages


def test_the_list_filters_by_kind_status_ward_and_expiring(officer, holder, grant):
    from apps.fleet.tests.factories import make_ward, make_zone

    ward = make_ward(72, make_zone("Z92"))
    garage = issue(officer, "GARAGE", holder_person=holder, ward=ward)
    driving = issue(officer, "DRIVING", holder_person=holder_two(officer))
    Licence.objects.filter(pk=driving.pk).update(valid_until=timezone.localdate() + timedelta(5))
    grant(officer, "page.licences")
    c = client(officer)

    def numbers_of(query):
        resp = c.get(API + query)
        assert resp.status_code == 200, resp.content
        return {r["licence_no"] for r in resp.json()["results"]}

    assert numbers_of("?kind=GARAGE") == {garage.licence_no}
    assert numbers_of(f"?ward={ward.pk}") == {garage.licence_no}
    assert numbers_of("?expiring=30") == {driving.licence_no}
    assert numbers_of("?status=SUSPENDED") == set()
    assert numbers_of("?kind=NOPE") == set()
    assert numbers_of("?q=SALMA") == {garage.licence_no}
    assert c.get(API + "?ward=not-a-uuid").status_code == 400
    assert numbers_of("?expiring=abc") == set()


def test_a_ward_scoped_officer_sees_only_licences_of_their_wards(
    officer, holder, grant, django_user_model
):
    from apps.fleet.tests.factories import make_ward, make_zone

    zone = make_zone("Z93")
    mine, other = make_ward(73, zone), make_ward(74, zone, x=90.5)
    in_ward = issue(officer, "GARAGE", holder_person=holder, ward=mine)
    elsewhere = issue(officer, "GARAGE", holder_person=holder_two(officer), ward=other)
    no_ward = issue(officer, "DRIVING", holder_person=holder)
    scoped = django_user_model.objects.create_user("ward@dscc.local", "pw", user_type="STAFF")
    grant(scoped, "page.licences", scope_type=ScopeType.WARD, scope_ids=[mine.pk])
    rows = client(scoped).get(API).json()["results"]
    assert {r["id"] for r in rows} == {str(in_ward.pk)}
    assert client(scoped).get(f"{API}{elsewhere.pk}/").status_code == 404
    assert client(scoped).get(f"{API}{no_ward.pk}/").status_code == 404  # unmapped fails closed


def test_a_manufacturer_user_sees_only_its_own_licences(
    officer, holder, maker, grant, django_user_model
):
    other = issue(officer, "DRIVING", holder_person=holder)
    from apps.iam.models import Permission, Role, RolePermission, UserRole

    user = django_user_model.objects.create_user(
        "mfr.lic@mfr.local", "pw", user_type="STAFF", organisation=maker.organisation
    )
    role = Role.objects.create(
        code="mfr_licences", name_bn="প", name_en="P", organisation_kind="MANUFACTURER"
    )
    perm, _ = Permission.objects.get_or_create(
        code="page.licences",
        defaults={"module": "licensing", "kind": "PAGE", "name_bn": "ল", "name_en": "L"},
    )
    RolePermission.objects.create(role=role, permission=perm)
    UserRole.objects.create(user=user, role=role)
    ids = {r["id"] for r in client(user).get(API).json()["results"]}
    assert ids == {str(_company(maker.organisation_id).pk)}
    assert client(user).get(f"{API}{other.pk}/").status_code == 404


def test_the_profile_shows_the_holder_in_full_history_and_qr(officer, holder, grant):
    from apps.core import pii

    licence = issue(officer, "DRIVING", holder_person=holder)
    services.suspend(actor=officer, licence=licence, reason="check")
    grant(officer, "page.licences")
    body = client(officer).get(f"{API}{licence.pk}/").json()
    assert body["person"]["nid"] == pii.plain_nid(holder) and len(body["person"]["nid"]) >= 10
    assert body["person"]["mobile"] == "01812345678"  # no masking for staff (ADR-X01)
    assert [e["type"] for e in body["events"]][:2] == ["SUSPENDED", "ISSUED"]
    assert body["qr"].startswith("data:image/svg+xml")
    assert body["kind_label"]["bn"] == "ই-রিকশা ড্রাইভিং লাইসেন্স" and body["valid_now"] is False


def test_the_pdf_link_is_made_on_demand_and_audited(officer, holder, grant, monkeypatch):
    from apps.core import storage

    monkeypatch.setattr(
        storage, "presign_get", lambda key, name, **kw: ("https://files/x", timezone.now())
    )
    licence = issue(officer, "GARAGE", holder_person=holder)
    grant(officer, "page.licences")
    resp = client(officer).get(f"{API}{licence.pk}/pdf/")
    assert resp.status_code == 200 and resp.json()["url"] == "https://files/x"
    licence.refresh_from_db()
    assert licence.pdf_file_id is not None
    assert AuditLog.objects.filter(
        entity="licensing.licence", entity_id=str(licence.pk), action="EXPORT"
    ).exists()


# ------------------------------------------------------------------ citizens


def test_a_citizen_sees_only_their_own_licences(officer, holder, django_user_model, monkeypatch):
    from apps.core import storage

    monkeypatch.setattr(
        storage, "presign_get", lambda key, name, **kw: ("https://files/mine", timezone.now())
    )
    mine = issue(officer, "DRIVING", holder_person=holder)
    theirs = issue(officer, "DRIVING", holder_person=holder_two(officer))
    me = django_user_model.objects.create_user(
        "salma@example.com", None, user_type="CITIZEN", person=holder
    )
    c = client(me)
    rows = c.get("/api/v1/citizen/licences/").json()
    assert [r["licence_no"] for r in rows] == [mine.licence_no]
    assert "person" not in rows[0] and "events" not in rows[0]
    assert c.get(f"/api/v1/citizen/licences/{mine.pk}/pdf/").status_code == 200
    # another's licence and one that does not exist get the same neutral 404
    gone = c.get(f"/api/v1/citizen/licences/{theirs.pk}/pdf/")
    missing = c.get("/api/v1/citizen/licences/00000000-0000-0000-0000-000000000000/pdf/")
    assert gone.status_code == missing.status_code == 404
    same = {k: v for k, v in gone.json().items() if k != "request_id"}
    assert same == {k: v for k, v in missing.json().items() if k != "request_id"}
    assert c.get("/api/v1/citizen/licences/abc/pdf/").status_code == 404
    # a citizen never reaches the officer API
    assert c.get(API).status_code == 403


def test_a_citizen_without_a_linked_person_sees_nothing(django_user_model, officer, holder):
    issue(officer, "DRIVING", holder_person=holder)
    alone = django_user_model.objects.create_user("alone@example.com", None, user_type="CITIZEN")
    assert client(alone).get("/api/v1/citizen/licences/").json() == []


# ------------------------------------------------------------------ manufacturer (done when 2)


def test_a_suspended_company_licence_stops_the_chassis_flow(officer, maker, company_licence):
    from apps.fleet import submissions

    assert manufacturers.licence_valid(maker)
    services.suspend(actor=officer, licence=company_licence, reason="inspection")
    maker.refresh_from_db()
    assert not manufacturers.licence_valid(maker)
    with pytest.raises(BusinessRuleError) as exc:
        submissions.add_chassis(
            actor=officer, maker=maker, chassis_no="CH-77", motor_no="MT-77", model="Any"
        )
    assert exc.value.code == "MANUFACTURER_LICENCE_INVALID"
    services.reinstate(actor=officer, licence=company_licence, reason="cleared")
    assert manufacturers.licence_valid(maker)


def test_the_typed_licence_is_kept_in_step_with_the_record(officer, maker, company_licence):
    from apps.fleet import services as fleet_services

    assert company_licence.licence_no == maker.licence_no
    assert LicenceEventType.ADOPTED in company_licence.events.values_list("type", flat=True)
    later = timezone.localdate() + timedelta(days=500)
    fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_valid_to=later)
    company_licence.refresh_from_db()
    assert company_licence.valid_until == later and company_licence.status == "ACTIVE"
    fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_no="MFL-NEW-2")
    company_licence.refresh_from_db()
    assert company_licence.status == LicenceStatus.CLOSED
    fresh = _company(maker.organisation_id)
    assert fresh.licence_no == "MFL-NEW-2" and fresh.status == LicenceStatus.ACTIVE


def test_an_expired_typed_licence_comes_back_with_a_new_date(officer, maker, company_licence):
    from apps.fleet import services as fleet_services

    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=company_licence.pk).update(
        valid_from=yesterday - timedelta(days=10), valid_until=yesterday
    )
    jobs.expire_due()
    fleet_services.update_manufacturer(
        actor=officer, manufacturer=maker, licence_valid_to=timezone.localdate() + timedelta(30)
    )
    company_licence.refresh_from_db()
    assert company_licence.status == LicenceStatus.ACTIVE
    assert manufacturers.licence_valid(maker)


def test_the_data_migration_records_each_licensed_manufacturer_once(officer, maker):
    from django.apps import apps

    from apps.fleet.models import Manufacturer
    from apps.licensing.adoption import adopt_manufacturers, forget_adopted

    LicenceEvent.objects.filter(licence__organisation=maker.organisation).delete()
    QrToken.objects.filter(target_type="LICENCE").delete()
    Licence.objects.filter(organisation=maker.organisation).delete()
    unlicensed = Manufacturer.objects.create(name_bn="নাম", name_en="No Licence")
    assert adopt_manufacturers(apps) == 1
    assert adopt_manufacturers(apps) == 0  # idempotent
    adopted = _company(maker.organisation_id)
    assert adopted.licence_no == maker.licence_no and adopted.valid_until == maker.licence_valid_to
    assert QrToken.objects.filter(target_type="LICENCE", target_id=adopted.pk).exists()
    assert not Licence.objects.filter(subject_id=unlicensed.pk).exists()
    forget_adopted(apps)
    assert not Licence.objects.filter(organisation=maker.organisation).exists()


def test_the_purge_records_the_kept_manufacturers_licences_again(officer, holder, maker, settings):
    from django.core.management import call_command

    settings.DEBUG = True
    settings.ALLOW_PURGE = True
    issue(officer, "DRIVING", holder_person=holder)
    call_command("purge_demo_data", "--yes", verbosity=0)
    assert not Licence.objects.filter(kind="DRIVING").exists()
    again = _company(maker.organisation_id)
    assert again is not None and again.licence_no == maker.licence_no
    assert manufacturers.licence_valid(maker)


# ------------------------------------------------------------------ review fixes (X3.1 ★)


def test_the_manufacturer_page_never_lifts_a_suspension_or_a_cancellation(
    officer, maker, company_licence
):
    from apps.fleet import services as fleet_services

    services.suspend(actor=officer, licence=company_licence, reason="inspection")
    with pytest.raises(BusinessRuleError) as exc:
        fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_no="NEW-1")
    assert exc.value.code == "LICENCE_STATUS_INVALID"
    # a new date keeps it suspended; other edits go on
    fleet_services.update_manufacturer(
        actor=officer, manufacturer=maker, licence_valid_to=timezone.localdate() + timedelta(400)
    )
    company_licence.refresh_from_db()
    assert company_licence.status == LicenceStatus.SUSPENDED
    services.cancel(actor=officer, licence=company_licence, reason="fraud")
    fleet_services.update_manufacturer(actor=officer, manufacturer=maker, name_en="Renamed Co")
    fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_no="NEW-2")
    assert _company(maker.organisation_id).status == LicenceStatus.CANCELLED
    assert not Licence.objects.filter(licence_no="NEW-2").exists()
    maker.refresh_from_db()
    assert not manufacturers.licence_valid(maker)


def test_a_licence_suspended_before_it_expired_stays_suspended_after_a_new_date(
    officer, maker, company_licence
):
    from apps.fleet import services as fleet_services

    services.suspend(actor=officer, licence=company_licence, reason="inspection")
    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=company_licence.pk).update(
        valid_from=yesterday - timedelta(days=10), valid_until=yesterday
    )
    assert jobs.expire_due() == 1
    fleet_services.update_manufacturer(
        actor=officer, manufacturer=maker, licence_valid_to=timezone.localdate() + timedelta(30)
    )
    company_licence.refresh_from_db()
    assert company_licence.status == LicenceStatus.SUSPENDED


def test_a_cleared_or_past_date_on_the_manufacturer(officer, maker, company_licence):
    from apps.fleet import services as fleet_services

    with pytest.raises(BusinessRuleError):  # a licence is never blanked (W4.1)
        fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_no="")
    past = timezone.localdate() - timedelta(days=3)
    fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_valid_to=past)
    company_licence.refresh_from_db()
    assert company_licence.valid_until == past and company_licence.valid_from <= past
    maker.refresh_from_db()
    assert not manufacturers.licence_valid(maker)
    assert jobs.expire_due() == 1


def test_the_seed_gives_the_sample_manufacturers_a_valid_licence_record(db):
    from django.core.management import call_command

    from apps.fleet.models import Manufacturer

    call_command("seed_fleet_masters", verbosity=0)
    makers = list(Manufacturer.objects.filter(is_sample=True))
    assert makers
    for maker in makers:
        assert manufacturers.licence_valid(maker), maker.name_en


# ------------------------------------------------------------------ independent review (X3.1 ★)


def test_a_suspension_that_has_expired_is_not_lifted_by_a_new_number(
    officer, maker, company_licence
):
    from apps.fleet import services as fleet_services

    services.suspend(actor=officer, licence=company_licence, reason="inspection")
    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=company_licence.pk).update(
        valid_from=yesterday - timedelta(days=10), valid_until=yesterday
    )
    assert jobs.expire_due() == 1
    with pytest.raises(BusinessRuleError) as exc:
        fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_no="NEW-9")
    assert exc.value.code == "LICENCE_STATUS_INVALID"
    assert not Licence.objects.filter(licence_no="NEW-9").exists()


def test_an_old_number_typed_again_is_refused_before_anything_closes(
    officer, maker, company_licence
):
    from apps.fleet import services as fleet_services

    old = company_licence.licence_no
    fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_no="MFL-B")
    with pytest.raises(ConflictError) as exc:
        fleet_services.update_manufacturer(actor=officer, manufacturer=maker, licence_no=old)
    assert exc.value.code == "LICENCE_NUMBER_TAKEN"
    assert _company(maker.organisation_id).licence_no == "MFL-B"


def test_the_expiry_job_and_quota_use_remake_the_pdf(
    officer, holder, company_licence, django_capture_on_commit_callbacks, monkeypatch
):
    made: list[str] = []
    monkeypatch.setattr(
        "apps.licensing.tasks.make_licence_pdf.delay", lambda pk: made.append(str(pk))
    )
    licence = issue(officer, "LEARNER", holder_person=holder)
    Licence.objects.filter(pk=licence.pk).update(valid_until=licence.valid_from)
    made.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert jobs.expire_due(licence.valid_from + timedelta(days=1)) == 1
    assert made == [str(licence.pk)]
    model = model_licence(officer, holder, company_licence, quota=5)
    made.clear()
    with django_capture_on_commit_callbacks(execute=True):
        services.use_quota(actor=officer, licence=model)
    assert made == [str(model.pk)]  # the PDF prints the number used


def test_a_reminder_missed_on_a_skipped_night_goes_the_next_night(officer, holder):
    today = timezone.localdate()
    licence = issue(officer, "GARAGE", holder_person=holder)
    Licence.objects.filter(pk=licence.pk).update(valid_until=today + timedelta(days=6))
    assert jobs.remind_expiring(today) == 1  # the 7-day reminder, a day late
    sent = EventLog.objects.get(code="licence.expiring")
    assert sent.payload["days_left"] == 6
    assert jobs.remind_expiring(today) == 0


# ------------------------------------------------------------------ audit Phase X3


def test_every_role_that_opens_licences_may_scan_their_qr():
    from apps.iam.registry import DEFAULT_ROLES

    for role in DEFAULT_ROLES:
        if "page.licences" in role.permissions and role.code != "auditor":
            assert "profile.view_via_qr" in role.permissions, role.code


def test_the_licence_signatory_of_the_settings_signs_the_pdf(officer, holder, django_user_model):
    from apps.core import settings_store

    licence = issue(officer, "DRIVING", holder_person=holder)
    Licence.objects.filter(pk=licence.pk).update(issued_by=None)  # issued after a paid fee
    licence.refresh_from_db()
    assert documents.context(licence)["signatory"]["name_en"] == ""
    signer = django_user_model.objects.create_user(
        "signer@dscc.local", "pw", user_type="STAFF", full_name_en="Nusrat Jahan"
    )
    settings_store.save_current(
        "LICENCE_SIGNATORY_USER",
        {"v": str(signer.pk)},
        group="signatory",
        actor=officer,
        reason="test",
    )
    assert documents.context(licence)["signatory"]["name_en"] == "Nusrat Jahan"


@pytest.mark.parametrize("days", ["²", "abc", "-1"])
def test_a_malformed_ending_within_filter_is_an_empty_list_not_an_error(officer, holder, days):
    issue(officer, "DRIVING", holder_person=holder)
    assert not selectors.filter_licences(Licence.objects.all(), {"expiring": days}).exists()


def test_a_licensing_role_reads_the_wards_of_the_list_filter(grant, django_user_model):
    staff = django_user_model.objects.create_user("lic-ward@dscc.local", "pw", user_type="STAFF")
    grant(staff, "page.licences")
    assert client(staff).get("/api/v1/geo/wards/").status_code == 200
    assert client(staff).get("/api/v1/geo/op-zones/").status_code == 403


def test_the_profile_lists_the_documents_of_the_application(
    officer, holder, grant, django_user_model
):
    from apps.core.models import File
    from apps.workflow.models import Application, ApplicationDocument

    app = Application.objects.create(
        application_no="DLA-AUDIT-1",
        type="DRIVING_LICENCE",
        kind="DRIVING_LICENCE",
        state="ISSUED",
        applicant_person=holder,
    )
    file = File.objects.create(
        object_key="t/med.pdf",
        original_name="med.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        sha256="3" * 64,
        purpose="APPLICATION_DOC",
        uploaded_by=officer,
    )
    ApplicationDocument.objects.create(application=app, doc_type="MEDICAL_CERT", file=file)
    licence = issue(officer, "DRIVING", holder_person=holder, source_application=app)
    reader = django_user_model.objects.create_user("reader@dscc.local", "pw", user_type="STAFF")
    grant(reader, "page.licences")
    body = client(reader).get(f"{API}{licence.pk}/").json()
    assert [(d["file_name"], d["application_no"]) for d in body["documents"]] == [
        ("med.pdf", "DLA-AUDIT-1")
    ]


def test_a_dashboard_holder_reads_the_zones_and_wards_of_its_filters(grant, django_user_model):
    """ADR-X86: the dashboard filter and map answered 403 for most staff roles."""
    staff = django_user_model.objects.create_user("dash-zone@dscc.local", "pw", user_type="STAFF")
    grant(staff, "page.dashboard")
    for path in ("op-zones/", "op-zones/geojson/", "wards/"):
        assert client(staff).get(f"/api/v1/geo/{path}").status_code == 200, path
