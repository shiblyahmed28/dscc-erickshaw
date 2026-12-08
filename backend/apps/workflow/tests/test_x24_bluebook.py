# ruff: noqa: F811, RUF001  (fixtures are imported and used by name; Bangla digits)
"""X2.4: the Blue Book is Bangla (labels, values, digits, dates), carries fitness, renewals and
dues, the services history, cases and fines and accidents, and is regenerated after every change
without a new number (ADR-X27).

Bangla words are checked in the rendered HTML (exact strings): ``pypdf`` cannot put Bengali vowel
signs back in order, so the PDF text is used for the digits and codes only."""

import io
import re

import pytest
from django.core.management import call_command
from django.template.loader import render_to_string
from django.utils import timezone
from pypdf import PdfReader

from apps.core import pii
from apps.core.i18n import bn_digits
from apps.core.models import AuditLog
from apps.enforcement import services as enforcement
from apps.enforcement.enums import SubjectType
from apps.enforcement.tests.test_enforcement import officer
from apps.fleet import bluebook_events, documents, registration_services
from apps.fleet.models import BlueBook
from apps.police.models import PoliceDivision
from apps.workflow import issuance
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401  (fixtures)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401

pytestmark = pytest.mark.django_db

ENGLISH_LABELS = re.compile(
    r"\b(Registration|Chassis|Motor|Owner|Garage|Blue Book|Issue history|Verify|Drivers?|Fitness"
    r"|Zone|Address|Mobile|NID|Name|Charging|Seats|Colour|Plate|Valid|Registered|Scan to verify"
    r"|No driver|Dues|Cases|Fines|Accidents|Services)\b"
)


@pytest.fixture
def shown(monkeypatch):
    """The HTML of every Blue Book that is rendered, newest last."""
    pages: list[str] = []
    real = documents.pdf.render

    def spy(template, ctx, **kwargs):
        if template == "pdf/blue_book.html":
            pages.append(render_to_string(template, ctx))
        return real(template, ctx, **kwargs)

    monkeypatch.setattr(documents.pdf, "render", spy)
    return pages


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks, object_store, shown):
    for seed in ("seed_fees", "seed_offences", "seed_settings", "seed_rules"):
        call_command(seed, verbosity=0)
    app, cert = approved(world, person, django_capture_on_commit_callbacks)
    call_command("seed_police", verbosity=0)  # after the approval: the world has its own divisions
    with django_capture_on_commit_callbacks(execute=True):
        reg = issuance.issue_registration(application_id=app.pk)
    issuance.regenerate_documents(registration=reg)
    shown.clear()
    reg.test_cert = cert  # the fitness certificate the registration was issued with
    return reg


def visible(html: str) -> str:
    """What a reader sees: the HTML without its style block and tags."""
    return " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<style>.*?</style>", "", html)).split())


def pdf_text(file, store) -> str:
    pages = PdfReader(io.BytesIO(store[file.object_key])).pages
    return " ".join(" ".join(p.extract_text().split()) for p in pages)


def current(reg) -> BlueBook:
    return reg.blue_books.get(superseded_by__isnull=True)


def case_officer(django_user_model):
    return officer(django_user_model, "case_officer", PoliceDivision.objects.get(code="WARI"))


# ------------------------------------------------------------------ Bangla, nothing masked


def test_the_blue_book_is_bangla_with_bangla_digits_and_nothing_masked(issued, shown, object_store):
    reg = issued
    book = documents.refresh_blue_book(reg)
    text = visible(shown[-1])
    for label in (
        "ব্লু-বুক",
        "নিবন্ধন নম্বর",
        "চেসিস নম্বর",
        "মোটর নম্বর",
        "জাতীয় পরিচয়পত্র নম্বর",
        "গ্যারেজ ও চার্জিং",
        "চালক",
        "ফিটনেস",
        "নবায়ন ও বকেয়া",
        "সেবার ইতিহাস",
        "মামলা ও জরিমানা",
        "দুর্ঘটনা",
    ):
        assert label in text, label
    assert not ENGLISH_LABELS.search(text), ENGLISH_LABELS.search(text)
    owner = reg.owner_person
    # the NID and mobile in full (ADR-X01) and in Bangla digits; the stored ASCII form is not shown
    assert bn_digits(pii.plain_nid(owner)) in text and pii.plain_nid(owner) not in text
    assert bn_digits(owner.mobile) in text and owner.mobile not in text
    assert "•" not in text and "*" not in text
    assert owner.name_bn in text
    # values stored in English stay as stored: the registration number, chassis and motor
    assert reg.registration_no in text and reg.vehicle.chassis_no in text
    assert reg.vehicle.motor_no in text
    assert reg.plate_no_bn in text and reg.plate_no_en not in text
    # dates are Bangla ("২ ডিসেম্বর ২০২৬"), never an ISO date or an English month
    assert re.search(r"[০-৯]+ [^\sA-Za-z]+ [০-৯]{4}", text)
    assert not re.search(r"\b\d{4}-\d{2}-\d{2}\b|January|February|March|April|May|June|July", text)
    # the PDF: the same digits, no English label
    pdf = pdf_text(book.file, object_store)
    assert bn_digits(pii.plain_nid(owner)) in pdf.replace(" ", "")
    assert bn_digits(owner.mobile) in pdf
    assert not re.search(r"Blue Book|Garage and charging|Registration No|Issue history", pdf)


def test_without_a_driver_the_book_says_so_in_bangla(issued, shown):
    from apps.fleet.models import DriverAssignment

    DriverAssignment.objects.filter(vehicle=issued.vehicle).delete()
    documents.refresh_blue_book(issued)
    # the identity sections stay as issued: the snapshot still has its drivers, so use a book
    # built without them
    snap = {**current(issued).snapshot, "drivers": []}
    BlueBook.objects.filter(pk=current(issued).pk).update(snapshot=snap)
    documents.render_blue_book(current(issued), actor=None)
    text = visible(shown[-1])
    assert "চালক নেই" in text and "No driver" not in text


# ------------------------------------------------------------------ the sections


def test_every_section_is_there_for_a_fresh_registration(issued, shown):
    documents.refresh_blue_book(issued)
    records = current(issued).snapshot["records"]
    assert records["fitness"]["cert_no"] == issued.test_cert.cert_no
    assert [c["cycle_no"] for c in records["cycles"]] == [1]
    assert records["dues"] == [] and records["dues_total"] == "0.00"
    assert records["services"] == [] and records["cases"] == [] and records["accidents"] == []
    text = visible(shown[-1])
    for empty in ("কোনো বকেয়া নেই", "কোনো সেবার তথ্য নেই", "কোনো মামলা নেই"):
        assert empty in text, empty
    assert issued.test_cert.cert_no in text


def test_a_filed_case_appears_in_the_blue_book_and_follows_its_status(
    issued, shown, django_capture_on_commit_callbacks, django_user_model
):
    reg = issued
    officer_user = case_officer(django_user_model)
    with django_capture_on_commit_callbacks(execute=True):  # the event refreshes the book
        case = enforcement.file_case(
            actor=officer_user,
            offence_code="R19-OVERSPEED",
            subject_type=SubjectType.VEHICLE,
            subject_id=reg.vehicle_id,
            police_division_id=PoliceDivision.objects.get(code="WARI").pk,
        )
    book = current(reg)
    assert [c["case_no"] for c in book.snapshot["records"]["cases"]] == [case.case_no]
    text = visible(shown[-1])
    offence_bn = case.offence_type.title_bn
    assert case.case_no in text and offence_bn in text
    assert "৳ ১,০০০.০০" in text and "দায়েরকৃত" in text  # the fine, in Bangla digits, and its status
    # the unpaid fine is also a due, and the open fines are totalled
    assert case.fine_invoice.invoice_no in text and "মোট বকেয়া" in text
    assert "অনিষ্পন্ন জরিমানা" in text
    assert current(reg).blue_book_no == book.blue_book_no  # same number
    # settled: the status follows
    with django_capture_on_commit_callbacks(execute=True):
        enforcement.settle_case(case=case, actor=officer_user, resolution_note="x")
    text = visible(shown[-1])
    assert "নিষ্পত্তি" in text and "দায়েরকৃত" not in text
    assert current(reg).snapshot["records"]["cases"][0]["status"] == "SETTLED"


def test_a_suspension_and_a_done_service_are_in_the_services_history(
    issued, shown, django_capture_on_commit_callbacks, world
):
    reg = issued
    Application.objects.create(
        application_no="DUP-X24-0001",
        type="DUPLICATE_PLATE",
        state="COLLECTED",
        applicant_person=reg.owner_person,
        vehicle=reg.vehicle,
    )
    Application.objects.create(  # still in review: not a record yet
        application_no="TRF-X24-0002",
        type="TRANSFER",
        state="UNDER_DSCC_VERIFICATION",
        applicant_person=reg.owner_person,
        vehicle=reg.vehicle,
    )
    with django_capture_on_commit_callbacks(execute=True):
        registration_services.suspend_registration(
            actor=world.actor, registration=reg, reason="পরিদর্শনে ত্রুটি"
        )
    text = visible(shown[-1])
    assert "ডুপ্লিকেট নম্বর প্লেট" in text and "DUP-X24-0001" in text
    assert "TRF-X24-0002" not in text
    assert "অবস্থা: স্থগিত" in text and "পরিদর্শনে ত্রুটি" in text
    with django_capture_on_commit_callbacks(execute=True):
        registration_services.reinstate_registration(
            actor=world.actor, registration=reg, reason="ত্রুটি সংশোধিত"
        )
    assert "অবস্থা: সক্রিয়" in visible(shown[-1])


# ------------------------------------------------------------------ regeneration


def test_a_refresh_keeps_the_number_and_the_identity_and_can_be_repeated(issued):
    reg = issued
    before = current(reg)
    identity = {k: before.snapshot[k] for k in ("owner", "vehicle", "garage", "drivers")}
    first = documents.refresh_blue_book(reg)
    second = documents.refresh_blue_book(reg)
    assert first.pk == second.pk == before.pk
    assert BlueBook.objects.filter(registration=reg).count() == 1
    assert second.blue_book_no == before.blue_book_no and second.superseded_by_id is None
    assert {k: second.snapshot[k] for k in identity} == identity
    assert first.snapshot["records"] == second.snapshot["records"]  # the same data, the same book
    assert second.file_id and second.file_id != before.file_id  # a new PDF, the old one is kept
    assert AuditLog.objects.filter(entity="fleet.blue_book", entity_id=str(before.pk)).count() >= 2


def test_a_registration_without_a_blue_book_makes_nothing(issued):
    BlueBook.objects.filter(registration=issued).delete()
    assert documents.refresh_blue_book(issued) is None
    assert not BlueBook.objects.filter(registration=issued).exists()


def test_a_book_printed_before_x24_still_prints_and_gets_its_records_on_the_next_event(
    issued, shown
):
    book = current(issued)
    old = {k: v for k, v in book.snapshot.items() if k != "records"}
    BlueBook.objects.filter(pk=book.pk).update(snapshot=old)
    documents.render_blue_book(BlueBook.objects.get(pk=book.pk), actor=None)
    assert "পরবর্তী হালনাগাদে যুক্ত হবে" in visible(shown[-1])
    documents.refresh_blue_book(issued)
    assert "records" in current(issued).snapshot


def _payloads(reg, case, cert, accident):
    vehicle = str(reg.vehicle_id)
    return {
        "registration.suspended": {"registration_id": reg.pk},
        "registration.reinstated": {"registration_id": reg.pk},
        "registration.cancelled": {"registration_id": reg.pk},
        "registration.service_done": {"registration_id": reg.pk},
        "fitness.passed": {"vehicle": vehicle},
        "fitness.failed": {"vehicle": vehicle},
        "fitness.countersigned": {"vehicle": vehicle},
        "fitness.expired": {"vehicle_id": reg.vehicle_id},
        "fitness.revoked": {"certificate": str(cert.pk)},
        "accident.recorded": {"vehicle_id": reg.vehicle_id},
        "accident.status_changed": {"accident_id": accident.pk},  # X4.2
        "enforcement.case_filed": {"case_id": case.pk},
        "enforcement.case_settled": {"case_id": case.pk},
        "enforcement.case_reopened": {"case_id": case.pk},
        "enforcement.case_forwarded": {"case_id": case.pk},
        "enforcement.case_withdrawn": {"case_id": case.pk},
        "invoice.paid": {"invoice_id": case.fine_invoice_id},
        "invoice.cancelled": {"invoice_id": case.fine_invoice_id},
        # X10.3 audit: new dues, a reversed payment and an overdue year refresh the book too
        "invoice.created": {"invoice_id": case.fine_invoice_id},
        "payment.reversed": {"invoice_id": case.fine_invoice_id},
        "renewal.overdue": {"registration_id": reg.pk},
    }


def test_every_listed_event_refreshes_the_blue_book_of_its_vehicle(
    issued, django_user_model, monkeypatch
):
    reg = issued
    officer = case_officer(django_user_model)
    accident = enforcement.record_accident(
        actor=officer,
        vehicle_id=reg.vehicle_id,
        police_division_id=PoliceDivision.objects.get(code="WARI").pk,
        accident_date=timezone.localdate(),
        location_bn="গুলিস্তান",
        location_en="Gulistan",
    )
    case = enforcement.file_case(
        actor=officer,
        offence_code="R19-OVERSPEED",
        subject_type=SubjectType.VEHICLE,
        subject_id=reg.vehicle_id,
        police_division_id=PoliceDivision.objects.get(code="WARI").pk,
    )
    payloads = _payloads(reg, case, reg.test_cert, accident)
    assert set(payloads) == set(bluebook_events.CODES)  # a new code needs a payload here
    refreshed: list = []
    monkeypatch.setattr(
        documents, "refresh_blue_book", lambda registration, **kw: refreshed.append(registration.pk)
    )
    for code, payload in payloads.items():
        refreshed.clear()
        bluebook_events.on_event(code=code, payload=payload, log_id=0)
        assert refreshed == [reg.pk], code
    # a licence service has no registration: nothing is refreshed, nothing fails
    refreshed.clear()
    bluebook_events.on_event(
        code="registration.service_done", payload={"application_id": "x"}, log_id=0
    )
    assert refreshed == []


def test_a_failing_refresh_is_logged_and_never_reaches_the_event(issued, monkeypatch, caplog):
    def boom(registration, **kw):
        raise RuntimeError("pdf")

    monkeypatch.setattr(documents, "refresh_blue_book", boom)
    bluebook_events.on_event(
        code="registration.suspended", payload={"registration_id": issued.pk}, log_id=0
    )
    assert "the Blue Book was not refreshed" in caplog.text


def test_one_failing_book_does_not_stop_the_refresh_of_the_others(monkeypatch, caplog):
    seen: list = []

    def flaky(registration_id):
        seen.append(registration_id)
        if registration_id == "a":
            raise RuntimeError("pdf")

    monkeypatch.setattr(bluebook_events, "refresh", flaky)
    monkeypatch.setattr(bluebook_events, "registration_ids", lambda code, payload: ["a", "b", "a"])
    bluebook_events.on_event(code="registration.suspended", payload={}, log_id=0)
    assert seen == ["a", "b"]  # each once; the failure of "a" did not stop "b"
    assert "the Blue Book was not refreshed" in caplog.text


def test_a_refund_paid_out_queues_a_refresh_of_the_book(issued, django_capture_on_commit_callbacks):
    """X10.3 audit: a refund has no event of its own; the finance hook queues the rebuild."""
    from types import SimpleNamespace
    from unittest import mock

    from apps.finance import invoices
    from apps.fleet import tasks

    assert bluebook_events.on_refund in invoices._refunded_hooks
    with (
        mock.patch.object(tasks.refresh_blue_book, "delay") as queued,
        django_capture_on_commit_callbacks(execute=True),
    ):
        bluebook_events.on_refund(SimpleNamespace(registration_id=issued.pk))
        bluebook_events.on_refund(SimpleNamespace(registration_id=None))
    queued.assert_called_once_with(str(issued.pk))


def test_a_driver_or_garage_changed_on_the_vehicle_page_shows_under_the_same_number(
    issued, django_user_model, grant, django_capture_on_commit_callbacks
):
    """ADR-X94 (X10.3 audit): the direct staff edits did not touch the book at all."""
    from rest_framework.test import APIClient

    from apps.fleet.models import DriverAssignment

    staff = django_user_model.objects.create_user(
        "veh@dscc.test", "pw-12345-test", user_type="STAFF"
    )
    grant(staff, "page.vehicles", "vehicle.manage")
    client = APIClient()
    client.force_authenticate(staff)
    book = current(issued)
    open_ones = list(
        DriverAssignment.objects.filter(vehicle=issued.vehicle, period__upper_inf=True)
    )
    assert open_ones and book.snapshot["drivers"]
    url = f"/api/v1/fleet/vehicles/{issued.vehicle_id}/end-assignment/"
    for assignment in open_ones:
        with django_capture_on_commit_callbacks(execute=True):
            res = client.post(
                url, {"assignment": str(assignment.pk), "reason": "left"}, format="json"
            )
        assert res.status_code == 200, res.json()
    after = current(issued)
    assert after.pk == book.pk and after.blue_book_no == book.blue_book_no
    assert after.snapshot["drivers"] == []
    assert after.snapshot["owner"] == book.snapshot["owner"]  # the rest stays as issued
