# ruff: noqa: F811
"""X4.1: who pays a case, filing several offences, the citizen's own cases, paying a fine, the
case notices and reminders, and the unpaid-fine block (ADR-X37)."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.enforcement import blocks, jobs, services
from apps.enforcement.enums import CaseStatus, PayerRole, SubjectType
from apps.enforcement.models import EnfCase
from apps.enforcement.tests.test_enforcement import officer
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Payment
from apps.finance.tests.test_payments import through_checkout
from apps.fleet.tests.factories import make_driver, make_person, make_row_vehicle
from apps.iam.enums import ScopeType
from apps.licensing import services as licensing
from apps.licensing.enums import LicenceKind
from apps.notify import audiences, catalogue
from apps.notify.models import EventRule
from apps.police.models import PoliceDivision
from apps.workflow import licence_apps, requests, service_requests
from apps.workflow.enums import ApplicationType, Channel
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w81 import fees, issued  # noqa: F401

pytestmark = pytest.mark.django_db

FILE_URL = "/api/v1/enforcement/cases/file/"
PREVIEW_URL = "/api/v1/enforcement/cases/preview/"
SEARCH_URL = "/api/v1/enforcement/cases/search/"
OPTIONS_URL = "/api/v1/enforcement/cases/options/"
MINE_URL = "/api/v1/citizen/cases/"
SPEED = "R19-OVERSPEED"  # 1000
SIGNAL = "R19-SIGNAL"  # 500


@pytest.fixture(autouse=True)
def seeds(db, masters):
    for command in ("seed_rules", "seed_fees", "seed_police", "seed_settings", "seed_offences"):
        call_command(command, verbosity=0)
    call_command("seed_templates", verbosity=0)


@pytest.fixture
def division(db):
    return PoliceDivision.objects.get(code="WARI")


@pytest.fixture
def case_officer(django_user_model, division):
    return officer(django_user_model, "case_officer", division)


@pytest.fixture
def clerk(django_user_model):
    return django_user_model.objects.create_user(
        "x41-clerk@dscc.local", "pw-12345-test", user_type="STAFF"
    )


def setting(code, value):
    settings_store.save_current(code, value, group="enforcement")


def file(officer_user, division, subject_type, subject_id, codes=(SPEED,), **over):
    return services.file_cases(
        actor=officer_user,
        offence_codes=list(codes),
        subject_type=subject_type,
        subject_id=subject_id,
        police_division_id=division.pk,
        **over,
    )


def api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def citizen(django_user_model):
    def make(who):
        return django_user_model.objects.create_user(
            f"x41-{who.pk}@example.com", None, user_type="CITIZEN", person=who
        )

    return make


@pytest.fixture
def driver(clerk):
    return make_driver(clerk, name_bn="চালক করিম", name_en="KARIM")


def licence_of(clerk, holder):
    return licensing.issue(actor=clerk, kind=LicenceKind.DRIVING, holder_person=holder)


# ---------------------------------------------------------------------------- payer rules


def test_a_vehicle_case_bills_the_owner_even_with_a_driver_identified(
    issued, case_officer, division, driver
):
    [case] = file(
        case_officer,
        division,
        SubjectType.VEHICLE,
        issued["reg"].vehicle_id,
        driver_profile_id=driver.driver_profile.pk,
    )
    assert case.owner_person == issued["owner"] and case.payer_role == PayerRole.OWNER
    assert case.fine_invoice.payer_person == issued["owner"]
    assert case.driver_profile == driver.driver_profile
    assert case.vehicle_owner_person == issued["owner"]


def test_the_identified_driver_pays_when_the_setting_is_on(issued, case_officer, division, driver):
    setting("ENF_DRIVER_PAYS_WHEN_IDENTIFIED", True)
    vehicle = issued["reg"].vehicle_id
    [named] = file(
        case_officer,
        division,
        SubjectType.VEHICLE,
        vehicle,
        driver_profile_id=driver.driver_profile.pk,
    )
    assert named.payer_role == PayerRole.DRIVER and named.owner_person == driver
    assert named.fine_invoice.payer_person == driver
    assert named.vehicle_owner_person == issued["owner"]
    # nobody identified: still the owner
    [unnamed] = file(case_officer, division, SubjectType.VEHICLE, vehicle, codes=[SIGNAL])
    assert unnamed.owner_person == issued["owner"] and unnamed.payer_role == PayerRole.OWNER


def test_a_licence_case_bills_the_licence_holder(case_officer, division, clerk, driver):
    licence = licence_of(clerk, driver)
    [case] = file(case_officer, division, SubjectType.DRIVING_LICENCE, licence.pk)
    assert (case.subject_id, case.licence_no) == (licence.pk, licence.licence_no)
    assert case.payer_role == PayerRole.DRIVER
    assert case.owner_person == driver and case.fine_invoice.payer_person == driver
    assert case.driver_profile == driver.driver_profile and case.registration is None


def test_only_a_driving_licence_and_only_a_vehicle_case_takes_a_driver(
    case_officer, division, clerk, driver
):
    learner = licensing.issue(actor=clerk, kind=LicenceKind.LEARNER, holder_person=driver)
    with pytest.raises(BusinessRuleError) as exc:
        file(case_officer, division, SubjectType.DRIVING_LICENCE, learner.pk)
    assert exc.value.code == "DRIVING_LICENCE_NOT_FOUND"
    with pytest.raises(BusinessRuleError) as exc:
        file(
            case_officer,
            division,
            SubjectType.DRIVER,
            driver.driver_profile.pk,
            driver_profile_id=driver.driver_profile.pk,
        )
    assert exc.value.code == "IDENTIFIED_DRIVER_VEHICLE_ONLY"


def test_a_transfer_after_filing_does_not_move_the_fine(
    issued, case_officer, division, clerk, citizen
):
    from apps.fleet import services as fleet_services

    [case] = file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    buyer = make_person(clerk, name_bn="নতুন মালিক", name_en="BUYER")
    fleet_services.transfer_ownership(
        actor=clerk,
        vehicle=issued["reg"].vehicle,
        new_owner_id=buyer.pk,
        on=timezone.localdate() + timedelta(days=1),
    )
    case.refresh_from_db()
    assert case.owner_person == issued["owner"]
    assert case.fine_invoice.payer_person == issued["owner"]
    assert api(citizen(buyer)).get(MINE_URL).json() == []
    assert len(api(citizen(issued["owner"])).get(MINE_URL).json()) == 1


# ---------------------------------------------------------------------------- filing


def test_several_offences_are_one_case_each_with_place_time_and_due_date(
    case_officer, division, clerk, driver
):
    setting("ENF_FINE_DUE_DAYS", 10)
    when = timezone.now() - timedelta(hours=2)
    ward = issued_ward()
    cases = file(
        case_officer,
        division,
        SubjectType.DRIVER,
        driver.driver_profile.pk,
        codes=[SPEED, SIGNAL, SPEED],
        place="  গুলিস্তান মোড় ",
        occurred_at=when,
        ward_id=ward.pk,
        notes="দ্রুত গতি",
    )
    assert [c.offence_type.offence_code for c in cases] == [SPEED, SIGNAL]
    assert len({c.case_no for c in cases}) == 2 and len({c.fine_invoice_id for c in cases}) == 2
    for case in cases:
        assert (case.place, case.ward, case.notes) == ("গুলিস্তান মোড়", ward, "দ্রুত গতি")
        assert case.occurred_at == when
        assert case.fine_invoice.due_date == timezone.localdate() + timedelta(days=10)


def issued_ward():
    from apps.fleet.tests.factories import make_ward, make_zone

    return make_ward(71, make_zone("Z8", "জ", "JA"))


def test_a_bad_offence_or_a_future_time_files_nothing(case_officer, division, driver):
    subject = driver.driver_profile.pk
    for kwargs, code in (
        ({"codes": [SPEED, "NOPE"]}, "OFFENCE_NOT_FOUND"),
        ({"codes": []}, "CASE_OFFENCE_REQUIRED"),
        ({"occurred_at": timezone.now() + timedelta(hours=1)}, "CASE_TIME_IN_FUTURE"),
    ):
        with pytest.raises(BusinessRuleError) as exc:
            file(case_officer, division, SubjectType.DRIVER, subject, **kwargs)
        assert exc.value.code == code
    assert not EnfCase.objects.exists()


def body(division, vehicle_id, codes=(SPEED, SIGNAL)):
    return {
        "subject_type": "VEHICLE",
        "subject_id": str(vehicle_id),
        "police_division_id": str(division.pk),
        "offence_codes": list(codes),
        "place": "Gulistan",
    }


def test_the_filing_api_files_once_per_key(issued, case_officer, division):
    c = api(case_officer)
    payload = body(division, issued["reg"].vehicle_id)
    first = c.post(FILE_URL, payload, format="json", HTTP_IDEMPOTENCY_KEY="x41-1")
    again = c.post(FILE_URL, payload, format="json", HTTP_IDEMPOTENCY_KEY="x41-1")
    assert (first.status_code, again.status_code) == (201, 200), first.content
    assert [x["id"] for x in again.json()["cases"]] == [x["id"] for x in first.json()["cases"]]
    assert EnfCase.objects.count() == 2
    shown = first.json()["cases"][0]
    assert shown["payer"]["name_en"] == issued["owner"].name_en and shown["payer"]["nid"]
    assert shown["subject_label"]["en"] == issued["reg"].plate_no_en


def test_the_preview_shows_who_pays_and_how_much(issued, case_officer, driver):
    setting("ENF_DRIVER_PAYS_WHEN_IDENTIFIED", True)
    out = api(case_officer).post(
        PREVIEW_URL,
        {
            "subject_type": "VEHICLE",
            "subject_id": str(issued["reg"].vehicle_id),
            "driver_profile_id": str(driver.driver_profile.pk),
            "offence_codes": [SPEED, SIGNAL],
        },
        format="json",
    )
    assert out.status_code == 200, out.content
    data = out.json()
    assert data["payer"]["name_en"] == "KARIM" and data["payer_role"] == "DRIVER"
    assert data["informed_owner"]["name_en"] == issued["owner"].name_en
    assert data["total"] == "1500.00" and [f["amount"] for f in data["fines"]] == [
        "1000.00",
        "500.00",
    ]
    assert not EnfCase.objects.exists()


def test_a_zone_officer_previews_only_vehicles_of_their_zone(issued, django_user_model, world):
    from apps.iam.models import Role, UserRole
    from apps.iam.testing import user_kwargs_for_role

    def zone_officer(zone, name):
        user = django_user_model.objects.create_user(
            f"{name}@police.local",
            "pw-12345-test",
            user_type="STAFF",
            **user_kwargs_for_role("police_inspector"),
        )
        UserRole.objects.create(
            user=user,
            role=Role.objects.get(code="police_inspector"),
            scope_type=ScopeType.OP_ZONE,
            scope_ids=[zone.pk],
        )
        return user

    from apps.fleet.tests.factories import make_zone

    elsewhere = zone_officer(make_zone("Z8", "জ", "JA"), "outside")
    mine = zone_officer(issued["reg"].op_zone, "inside")
    payload = {"subject_type": "VEHICLE", "subject_id": str(issued["reg"].vehicle_id)}
    assert api(elsewhere).post(PREVIEW_URL, payload, format="json").status_code == 403
    assert api(mine).post(PREVIEW_URL, payload, format="json").status_code == 200
    # and their search does not offer the other zone's vehicle
    term = {"q": issued["reg"].vehicle.chassis_no}
    assert api(elsewhere).post(SEARCH_URL, term, format="json").json()["results"] == []
    assert api(mine).post(SEARCH_URL, term, format="json").json()["results"]


def test_the_police_inspector_reads_cases_and_changes_none(db):
    """ADR-X88: the inspector files cases, so they read them; managing stays the case officer's."""
    from apps.iam.models import Role

    codes = set(
        Role.objects.get(code="police_inspector").permissions.values_list("code", flat=True)
    )
    assert {"violation.record", "case.view"} <= codes
    assert "case.manage" not in codes


def test_filing_screens_need_violation_record(issued, django_user_model, grant):
    reader = django_user_model.objects.create_user(
        "x41-reader@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(reader, "case.view", "page.enforcement")
    c = api(reader)
    assert c.get(OPTIONS_URL).status_code == 403
    for url in (SEARCH_URL, PREVIEW_URL, FILE_URL):
        assert c.post(url, {}, format="json").status_code == 403


def test_search_finds_vehicle_licence_and_by_nid_in_the_body(issued, case_officer, clerk, driver):
    licence = licence_of(clerk, driver)
    c = api(case_officer)

    def found(q, by_nid=False):
        out = c.post(SEARCH_URL, {"q": q, "by_nid": by_nid}, format="json")
        assert out.status_code == 200, out.content
        return {(r["subject_type"], r["subject_id"]) for r in out.json()["results"]}

    vehicle = ("VEHICLE", str(issued["reg"].vehicle_id))
    assert vehicle in found(issued["reg"].plate_no_en)
    assert ("DRIVING_LICENCE", str(licence.pk)) in found(licence.licence_no)
    from apps.core import pii

    hits = found(pii.plain_nid(driver), by_nid=True)
    assert ("DRIVING_LICENCE", str(licence.pk)) in hits
    assert ("DRIVER", str(driver.driver_profile.pk)) in hits
    assert c.get(SEARCH_URL).status_code in (403, 405)  # no GET: a term is never in a URL


def test_a_case_officer_opens_a_driving_licence_but_not_the_list(case_officer, clerk, driver):
    licence = licence_of(clerk, driver)
    other = licensing.issue(actor=clerk, kind=LicenceKind.LEARNER, holder_person=driver)
    c = api(case_officer)
    assert c.get(f"/api/v1/licensing/licences/{licence.pk}/").status_code == 200
    assert c.get(f"/api/v1/licensing/licences/{other.pk}/").status_code == 404
    assert c.get("/api/v1/licensing/licences/").status_code == 403


# ---------------------------------------------------------------------------- the citizen


def test_a_citizen_sees_only_their_own_cases(
    issued, case_officer, division, clerk, driver, citizen
):
    setting("ENF_DRIVER_PAYS_WHEN_IDENTIFIED", True)
    stranger = make_person(clerk, name_bn="অন্য", name_en="OTHER")
    [case] = file(
        case_officer,
        division,
        SubjectType.VEHICLE,
        issued["reg"].vehicle_id,
        driver_profile_id=driver.driver_profile.pk,
        notes="officer only",
    )
    [paid_by_driver] = api(citizen(driver)).get(MINE_URL).json()
    [told_owner] = api(citizen(issued["owner"])).get(MINE_URL).json()
    assert paid_by_driver["case_no"] == told_owner["case_no"] == case.case_no
    # the payer gets the invoice; the owner is only told who pays
    assert paid_by_driver["i_pay"] and paid_by_driver["invoice"]["can_pay"]
    assert paid_by_driver["payer_name_en"] == ""
    assert not told_owner["i_pay"] and told_owner["invoice"] is None
    assert told_owner["payer_name_en"] == "KARIM"
    assert "notes" not in told_owner and "officer only" not in str(told_owner)
    assert api(citizen(stranger)).get(MINE_URL).json() == []
    assert api(case_officer).get(MINE_URL).status_code == 403


def test_the_citizen_pays_the_fine_and_the_case_settles(
    issued, case_officer, division, citizen, settings, monkeypatch
):
    settings.PAYMENT_MODE = "mock"
    settings.PUBLIC_BASE_URL = "http://testserver"
    monkeypatch.setattr("django.db.transaction.on_commit", lambda fn, *a, **k: fn())
    [case] = file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    c = api(citizen(issued["owner"]))
    invoice_id = c.get(MINE_URL).json()[0]["invoice"]["id"]
    started = c.post(
        f"/api/v1/citizen/invoices/{invoice_id}/pay/", {"channel": "BKASH"}, format="json"
    )
    assert started.status_code == 201, started.content
    through_checkout(Payment.objects.get(payment_no=started.json()["payment_no"]))
    case.refresh_from_db()
    assert case.status == CaseStatus.SETTLED
    [row] = c.get(MINE_URL).json()
    assert row["status"] == "SETTLED" and row["invoice"]["status"] == InvoiceStatus.PAID
    assert not row["invoice"]["can_pay"] and row["invoice"]["balance"] == "0.00"
    assert [r["payment_no"] for r in row["receipts"]] == [started.json()["payment_no"]]


def test_the_apps_home_asks_for_the_fine_by_its_case_number(
    issued, case_officer, division, citizen
):
    """M3.1: a fine has no application, so the to-do list shows the bill itself."""
    [case] = file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    todo = api(citizen(issued["owner"])).get("/api/v1/citizen/home/").json()["todo"]
    [fine] = [item for item in todo if item["reference"] == case.case_no]
    assert (fine["title_bn"], fine["title_en"]) == ("জরিমানা", "Fine")
    assert fine["amount"] == str(case.fine_invoice.total)
    assert fine["button"]["target"] == f"/dues/{case.fine_invoice_id}/pay"


# ---------------------------------------------------------------------------- notices


def sent_to(code, case):
    """{person: channels} the active rules of ``code`` would send."""
    ctx = catalogue.build(code, {"case_id": case.pk, "case_no": case.case_no})
    assert ctx is not None
    out: dict = {}
    for rule in EventRule.objects.filter(event_code=code, is_active=True):
        for rec in audiences.resolve(rule.audience, ctx):
            out.setdefault(rec.person, set()).update(rule.channels)
    return out


EVENTS = (
    "enforcement.case_filed",
    "enforcement.case_settled",
    "enforcement.case_reopened",
    "enforcement.case_forwarded",
    "enforcement.case_withdrawn",
    "fine.due_reminder",
)
# X8.2: every event that sends an e-mail sends the short text too, so the payer hears it by
# text whatever the event is. The vehicle owner is told for information only (X4.1), so that
# one is left out of the text messages.
SMS_EVENTS = set(EVENTS)


@pytest.mark.parametrize("code", EVENTS)
def test_the_payer_is_told_and_the_owner_only_when_somebody_else_pays(
    code, issued, case_officer, division, driver
):
    vehicle = issued["reg"].vehicle_id
    [own] = file(case_officer, division, SubjectType.VEHICLE, vehicle)
    assert set(sent_to(code, own)) == {issued["owner"]}
    setting("ENF_DRIVER_PAYS_WHEN_IDENTIFIED", True)
    [theirs] = file(
        case_officer,
        division,
        SubjectType.VEHICLE,
        vehicle,
        codes=[SIGNAL],
        driver_profile_id=driver.driver_profile.pk,
    )
    got = sent_to(code, theirs)
    assert set(got) == {driver, issued["owner"]}
    assert {"EMAIL", "IN_APP", "PUSH"} <= got[driver]
    assert ("SMS" in got[driver]) == (code in SMS_EVENTS)
    assert "SMS" not in got[issued["owner"]]  # information only


def test_a_licence_case_notifies_the_driver_and_no_sms_has_a_link(
    case_officer, division, clerk, driver
):
    from apps.notify import rendering
    from apps.notify.models import Template

    [case] = file(case_officer, division, SubjectType.DRIVING_LICENCE, licence_of(clerk, driver).pk)
    assert set(sent_to("enforcement.case_filed", case)) == {driver}
    ctx = catalogue.build("enforcement.case_filed", {"case_id": case.pk})
    assert ctx is not None and ctx.citizen_path == "/citizen/cases"
    for template in Template.objects.filter(channel="SMS", event_code__in=SMS_EVENTS):
        assert "link" not in template.body_bn and "http" not in template.body_bn
        # X8.2: a text message is written in English (the gateway carries ASCII only for now),
        # so it is rendered in English and the values it reads are the English ones.
        text = rendering.render(template.body_en, ctx.values, "en")
        assert len(text) <= rendering.SMS_MAX


# ---------------------------------------------------------------------------- reminders


def reminders():
    return EventLog.objects.filter(code="fine.due_reminder").count()


def test_the_payer_is_reminded_on_the_configured_days_once(
    case_officer, division, driver, django_capture_on_commit_callbacks
):
    setting("ENF_FINE_REMINDER_DAYS", [2])
    setting("ENF_FINE_OVERDUE_REMINDER_DAYS", [5])
    [case] = file(case_officer, division, SubjectType.DRIVER, driver.driver_profile.pk)
    due = case.fine_invoice.due_date

    def run(day):
        with django_capture_on_commit_callbacks(execute=True):
            return jobs.remind_fines(day)

    assert run(due - timedelta(days=3)) == 0
    assert run(due - timedelta(days=2)) == 1
    assert run(due - timedelta(days=2)) == 0  # the same night again
    assert run(due + timedelta(days=5)) == 1
    assert reminders() == 2


def test_no_reminder_once_the_fine_is_paid(case_officer, division, driver, clerk):
    from apps.finance import payments
    from apps.finance.enums import PayChannel
    from apps.iam.testing import give_counter_rights

    [case] = file(case_officer, division, SubjectType.DRIVER, driver.driver_profile.pk)
    payments.record_success_direct(
        actor=give_counter_rights(clerk),
        invoice_id=case.fine_invoice_id,
        channel=PayChannel.COUNTER,
    )
    assert jobs.remind_fines(case.fine_invoice.due_date) == 0


# ---------------------------------------------------------------------------- the block


def change_battery(issued, actor, channel=Channel.COUNTER):
    return service_requests.create_service_request(
        actor=actor,
        type=ApplicationType.VEHICLE_CHANGE,
        registration=issued["reg"],
        data={"battery_type": "LEAD_ACID", "battery_count": "4"},
        channel=channel,
    )


def test_the_block_is_off_by_default(issued, case_officer, division, clerk):
    file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    assert change_battery(issued, clerk).pk


def test_an_unpaid_fine_blocks_the_vehicles_services(
    issued, case_officer, division, clerk, citizen
):
    setting("ENF_UNPAID_FINE_BLOCKS_SERVICES", True)
    [case] = file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    with pytest.raises(BusinessRuleError) as exc:
        change_battery(issued, clerk)
    assert exc.value.code == "FINE_UNPAID_BLOCKS" and case.case_no in exc.value.message_en
    with pytest.raises(BusinessRuleError) as exc:
        requests.create_request(
            actor=clerk,
            type=ApplicationType.DUPLICATE_PLATE,
            registration=issued["reg"],
            data={"reason": "LOST", "gd_number": "GD-1"},
        )
    assert exc.value.code == "FINE_UNPAID_BLOCKS"
    # the owner gets the neutral text: no case, no reason
    with pytest.raises(BusinessRuleError) as exc:
        change_battery(issued, citizen(issued["owner"]), Channel.ONLINE)
    assert exc.value.code == "CITIZEN_NEUTRAL_REFUSAL"
    assert case.case_no not in exc.value.message_en + exc.value.message_bn
    # settled: nothing blocks any more
    services.withdraw_case(case=case, actor=case_officer)
    assert change_battery(issued, clerk).pk


def test_an_unpaid_fine_blocks_the_driving_licence_renewal(case_officer, division, clerk, driver):
    setting("ENF_UNPAID_FINE_BLOCKS_SERVICES", True)
    licence = licence_of(clerk, driver)
    [case] = file(case_officer, division, SubjectType.DRIVING_LICENCE, licence.pk)
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.create(
            actor=clerk,
            type=ApplicationType.LICENCE_RENEWAL,
            applicant=driver,
            channel=Channel.COUNTER,
            renews=licence.pk,
        )
    assert exc.value.code == "FINE_UNPAID_BLOCKS"
    assert list(blocks.unpaid_cases(licence=licence)) == [case]
    # a fine of an unrelated vehicle blocks neither
    assert not blocks.unpaid_cases(vehicle=make_row_vehicle()).exists()


# ---------------------------------------------------------------------------- review findings


def scan(user, vehicle_id):
    from apps.fleet.models import QrToken

    token = QrToken.objects.get(target_type="VEHICLE", target_id=vehicle_id, revoked_at=None)
    out = api(user).get(f"/api/v1/qr/{token.token}/resolve/")
    assert out.status_code == 200, out.content
    return out.json()["path"]


def test_a_scanned_plate_leads_a_division_officer_to_the_filing_form(
    issued, case_officer, django_user_model
):
    vehicle = issued["reg"].vehicle_id
    # a police division scope opens no vehicle profile, so the scan goes to the form
    assert api(case_officer).get(f"/api/v1/fleet/vehicles/{vehicle}/profile/").status_code == 404
    assert scan(case_officer, vehicle) == f"/enforcement/new?subject=VEHICLE&id={vehicle}"
    everywhere = officer(django_user_model, "case_officer")
    assert scan(everywhere, vehicle) == f"/vehicles/{vehicle}"


def test_a_driver_is_one_driver_for_the_repeat_fine(case_officer, division, clerk, driver):
    licence = licence_of(clerk, driver)
    [first] = file(case_officer, division, SubjectType.DRIVER, driver.driver_profile.pk)
    [second] = file(case_officer, division, SubjectType.DRIVING_LICENCE, licence.pk)
    assert (first.is_repeat, second.is_repeat) == (False, True)
    other = make_driver(clerk, name_bn="অন্য চালক", name_en="OTHER")
    [theirs] = file(case_officer, division, SubjectType.DRIVER, other.driver_profile.pk)
    assert not theirs.is_repeat


def test_an_unpaid_fine_blocks_the_fitness_renewal_and_a_citizen_is_told_nothing(
    issued, case_officer, division, clerk, citizen, monkeypatch
):
    from apps.workflow import renewals

    setting("ENF_UNPAID_FINE_BLOCKS_SERVICES", True)
    # not the subject here: the renewal is open
    monkeypatch.setattr(renewals, "status", lambda reg, today: {"blocked_by": ""})
    [case] = file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    with pytest.raises(BusinessRuleError) as exc:
        renewals.create_fitness_renewal(
            actor=clerk, registration=issued["reg"], channel=Channel.COUNTER
        )
    assert exc.value.code == "FINE_UNPAID_BLOCKS" and case.case_no in exc.value.message_en
    with pytest.raises(BusinessRuleError) as exc:
        renewals.create_fitness_renewal(
            actor=citizen(issued["owner"]), registration=issued["reg"], channel=Channel.ONLINE
        )
    assert exc.value.code == "CITIZEN_NEUTRAL_REFUSAL"
    assert case.case_no not in exc.value.message_en + exc.value.message_bn


def test_a_citizen_refused_a_licence_renewal_is_told_nothing(
    case_officer, division, clerk, driver, citizen
):
    setting("ENF_UNPAID_FINE_BLOCKS_SERVICES", True)
    licence = licence_of(clerk, driver)
    [case] = file(case_officer, division, SubjectType.DRIVING_LICENCE, licence.pk)
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.create(
            actor=citizen(driver),
            type=ApplicationType.LICENCE_RENEWAL,
            applicant=driver,
            renews=licence.pk,
        )
    assert exc.value.code == "CITIZEN_NEUTRAL_REFUSAL"
    assert case.case_no not in exc.value.message_en + exc.value.message_bn


def test_one_failing_reminder_does_not_stop_the_others(case_officer, division, driver, monkeypatch):
    cases = file(
        case_officer, division, SubjectType.DRIVER, driver.driver_profile.pk, codes=[SPEED, SIGNAL]
    )
    due = cases[0].fine_invoice.due_date
    real = jobs._remind_one

    def flaky(pk, today):
        if pk == cases[0].pk:
            raise RuntimeError("one broken case")
        return real(pk, today)

    monkeypatch.setattr(jobs, "_remind_one", flaky)
    assert jobs.remind_fines(due) == 1


def test_no_reminder_while_a_payment_is_on_its_way(case_officer, division, driver, monkeypatch):
    from apps.finance import invoices

    [case] = file(case_officer, division, SubjectType.DRIVER, driver.driver_profile.pk)
    monkeypatch.setattr(invoices, "payment_on_its_way", lambda invoice: True)
    assert jobs.remind_fines(case.fine_invoice.due_date) == 0
    assert reminders() == 0


def test_an_http_options_request_is_answered_as_one(case_officer):
    c = api(case_officer)
    out = c.options("/api/v1/enforcement/cases/")
    assert out.status_code < 500 and "offences" not in out.content.decode()


def test_the_battery_offence_reads_without_approval():
    from importlib import import_module

    from django.apps import apps as registry

    from apps.enforcement.management.commands.seed_offences import OFFENCES
    from apps.enforcement.models import EnfOffenceType

    title = next(bn for code, bn, _en, _fine in OFFENCES if code == "R19-BATTERY")
    assert title.startswith("অনুমোদন ")
    old = title.replace("অনুমোদন", "অনুমোদিত")
    module = import_module("apps.enforcement.migrations.0012_battery_offence_wording")
    row, _ = EnfOffenceType.objects.update_or_create(
        offence_code="R19-BATTERY",
        defaults={"title_bn": old, "title_en": "Unauthorised battery", "rule_ref": "Rule 19"},
    )
    module.forwards(registry, None)
    row.refresh_from_db()
    assert row.title_bn == title
    EnfOffenceType.objects.filter(pk=row.pk).update(title_bn="প্রশাসকের লেখা")
    module.forwards(registry, None)
    row.refresh_from_db()
    assert row.title_bn == "প্রশাসকের লেখা"  # an edited name is never touched
