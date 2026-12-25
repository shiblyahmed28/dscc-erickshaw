# ruff: noqa: F811
"""W7.2: the zone source, the plate templates, free first documents, the registration number on
Form-1 and Form-4, and the OTP handover."""

import io
import re

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.finance import invoices
from apps.fleet import documents
from apps.fleet.models import DocumentHandover
from apps.fleet.tests.factories import make_ward, make_zone
from apps.iam.models import Otp
from apps.workflow import (
    approvals,
    effects,
    form1,
    handover,
    issuance,
    plate_print,
    requests,
    simulation,
)
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_plate_print import signatory_set  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/fleet/registrations/"


@pytest.fixture(autouse=True)
def fees(db, masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def set_setting(key, value):
    definition = settings_registry.get_def(key)
    assert definition is not None
    settings_store.save_current(key, value, group=definition.group)


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def pdf_text(object_store, file) -> str:
    reader = PdfReader(io.BytesIO(object_store[file.object_key]))
    return " ".join(" ".join(page.extract_text().split()) for page in reader.pages)


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks, object_store):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    owner = reg.owner_person
    owner.email = "owner72@example.com"
    owner.mobile = "01712345672"
    owner.save()
    app.refresh_from_db()
    return reg


# ------------------------------------------------------------------ the zone source


def test_the_zone_follows_the_garage_by_default_and_the_owners_address_by_setting(
    world, person, django_capture_on_commit_callbacks
):
    """Rule 9(2): the garage's zone is the plate's zone; DSCC may choose the owner's address."""
    other_zone = make_zone("Z8", "ঘ", "GH")
    owner_ward = make_ward(7, other_zone, x=90.60, y=23.90)
    by_garage, _ = approved(world, person, django_capture_on_commit_callbacks)
    by_address, _ = approved(world, person, django_capture_on_commit_callbacks)
    for app in (by_garage, by_address):
        Application.objects.filter(pk=app.pk).update(registration_ward=owner_ward)

    assert issuance.zone_source() == "GARAGE"
    first = issuance.issue_registration(application_id=by_garage.pk)
    assert first.op_zone_id == world.zone.pk  # the garage's zone, whatever the owner's address
    assert first.area_code_en == world.zone.area_code_en

    set_setting("ZONE_SOURCE", "OWNER_ADDRESS")
    second = issuance.issue_registration(application_id=by_address.pk)
    assert second.op_zone_id == other_zone.pk
    assert second.area_code_en == other_zone.area_code_en
    assert second.vehicle.op_zone_id == other_zone.pk


# ------------------------------------------------------------------ the plate templates


def test_the_plate_template_setting_switches_between_the_dscc_and_the_gazette_form3(
    issued, world, signatory_set, object_store
):
    reg, actor = issued, world.actor
    assert documents.plate_template() == "DSCC"
    dscc = plate_print.print_plate(actor=actor, registration=reg)
    assert dscc.settings_snapshot["template"] == "DSCC"
    assert "www.dscc.gov.bd" in pdf_text(object_store, dscc.file)

    set_setting("PLATE_TEMPLATE", "FORM3")
    pay = plate_print.create_fee_invoice(actor=actor, registration=reg)
    invoices.mock_pay(actor=actor, invoice_id=pay.pk)  # a reprint pays the fee
    form3 = plate_print.print_plate(actor=actor, registration=reg)
    text = pdf_text(object_store, form3.file)
    assert form3.settings_snapshot["template"] == "FORM3"
    squeezed = text.replace(" ", "")  # the wide letters of the title are spaced in the PDF text
    assert "E-RICKSHAW" in squeezed and reg.plate_no_bn.replace(" ", "") in squeezed
    assert "www.dscc.gov.bd" not in text  # the Gazette plate is not the DSCC design


def test_an_unknown_template_value_falls_back_to_the_dscc_plate():
    from unittest import mock

    with mock.patch.object(settings_store, "get_value", return_value="BOGUS"):
        assert documents.plate_template() == "DSCC"


def test_the_template_preview_follows_the_setting(person, signatory_set, object_store):
    set_setting("PLATE_TEMPLATE", "FORM3")
    from apps.fleet import plate_settings

    data = plate_print.preview_pdf(layout=plate_settings.get_layout())
    assert data.startswith(b"%PDF")


# ---------------------------------------------------------------- free documents, numbers on forms


def test_the_first_plate_and_card_are_free_and_the_blue_book_never_costs(
    issued, world, signatory_set, object_store
):
    reg = issued
    assert invoices.billable(
        "PLATE_PRINT"
    )  # a print fee is configured: it applies to reprints only
    assert reg.blue_books.filter(superseded_by__isnull=True).exists()  # made at issuance, no fee
    state = plate_print.status(reg)
    assert state["can_print"] and state["fee_required"] is False
    first = plate_print.print_plate(actor=world.actor, registration=reg)
    assert first.invoice_id is None
    assert plate_print.status(reg)["fee_required"] is True  # the second plate is a reprint


def test_the_registration_number_is_on_form4_and_form1_after_issuance(issued, world, object_store):
    from apps.compliance import selectors as compliance

    reg = issued
    app = Application.objects.get(pk=reg.application_id)
    Application.objects.filter(pk=app.pk).update(registration_id=None)
    app.refresh_from_db()
    form1.render(app, actor=world.actor)  # the Form-1 as made at submit: no number yet
    assert reg.registration_no not in pdf_text(object_store, app.form1_file)
    Application.objects.filter(pk=app.pk).update(registration_id=reg.pk)
    app.refresh_from_db()

    issuance.regenerate_documents(registration=reg, actor=world.actor)
    app.refresh_from_db()
    assert reg.registration_no in pdf_text(object_store, app.form1_file)
    cert = compliance.valid_certificate(reg.vehicle_id)
    assert cert is not None
    number = reg.registration_no.replace(" ", "")
    assert number in pdf_text(object_store, cert.file).replace(" ", "")  # the Form-4 wraps lines


# ------------------------------------------------------------------ the handover


def last_code() -> str:
    found = re.search(r"\b(\d{6})\b", str(mail.outbox[-1].body))
    assert found is not None
    return found.group(1)


def test_the_registration_waits_for_collection_with_the_contacts_in_full(issued, person):
    status = handover.status(issued)
    assert status["ready"] and status["can_start"] and not status["delivered"]
    assert status["contacts"]["EMAIL"] == "owner72@example.com"  # in full (ADR-X01)
    assert status["items_available"] == ["BLUE_BOOK"]  # nothing printed yet


def test_an_officer_starts_a_handover_the_owner_tells_the_code_and_the_application_is_collected(
    issued, world, person, signatory_set, object_store
):
    reg, desk = issued, person("collection_desk")
    plate_print.print_plate(actor=world.actor, registration=reg)
    row = handover.start(actor=desk, registration=reg, channel="EMAIL")
    assert row.status == "STARTED" and row.target_hint == "owner72@example.com"
    assert len(mail.outbox) >= 1 and mail.outbox[-1].to == ["owner72@example.com"]

    done = handover.verify(
        actor=desk, handover=row, code=last_code(), items=["PLATE", "BLUE_BOOK"], other_items="Key"
    )
    assert done.status == "DELIVERED" and done.items == ["BLUE_BOOK", "PLATE"]
    assert done.other_items == "Key" and done.delivered_by == desk and done.delivered_at
    app = Application.objects.get(pk=reg.application_id)
    assert app.state == S.COLLECTED
    assert app.workflow_steps.get(code="COLLECTION").status == "DONE"
    assert (
        AuditLog.objects.filter(entity="fleet.document_handover", entity_id=str(done.pk)).count()
        >= 2
    )
    assert EventLog.objects.filter(code="registration.handed_over").exists()
    assert Otp.objects.filter(purpose="HANDOVER", consumed_at__isnull=False).exists()
    log = handover.status(reg)["log"][0]
    assert (
        log["items"] == ["BLUE_BOOK", "PLATE"] and log["channel"] == "EMAIL" and log["delivered_by"]
    )


def test_a_wrong_code_is_counted_and_changes_nothing_and_a_new_code_opens_it_again(
    issued, world, person
):
    reg, desk = issued, person("collection_desk")
    row = handover.start(actor=desk, registration=reg, channel="EMAIL")
    good = last_code()
    wrong = "000000" if good != "000000" else "111111"
    for n in range(1, 4):
        with pytest.raises(BusinessRuleError) as e:
            handover.verify(actor=desk, handover=row, code=wrong, items=["BLUE_BOOK"])
        assert e.value.code == "OTP_INVALID"
        row.refresh_from_db()
        assert row.wrong_tries == n and row.status == "STARTED"
    assert Application.objects.get(pk=reg.application_id).state == S.READY_FOR_COLLECTION
    # a fresh code (after the resend limit) opens it again; the wrong tries stay counted
    from django.utils import timezone as tz

    Otp.objects.filter(purpose="HANDOVER").update(created_at=tz.now() - tz.timedelta(minutes=5))
    row = handover.resend(actor=desk, handover=row)
    assert row.resend_count == 1 and row.wrong_tries == 3
    done = handover.verify(actor=desk, handover=row, code=last_code(), items=["BLUE_BOOK"])
    assert done.status == "DELIVERED" and done.wrong_tries == 3


def test_the_resend_limit_of_every_code_applies(issued, person):
    reg, desk = issued, person("collection_desk")
    row = handover.start(actor=desk, registration=reg, channel="EMAIL")
    with pytest.raises(BusinessRuleError) as e:
        handover.resend(actor=desk, handover=row)  # within the minute
    assert e.value.code == "OTP_TOO_SOON"


def test_only_printed_documents_can_be_ticked_and_something_must_be_handed_over(issued, person):
    reg, desk = issued, person("collection_desk")
    row = handover.start(actor=desk, registration=reg, channel="EMAIL")
    code = last_code()
    for bad in ([], ["PLATE"], ["CARD", "BLUE_BOOK"]):
        with pytest.raises(BusinessRuleError) as e:
            handover.verify(actor=desk, handover=row, code=code, items=bad)
        assert e.value.code == "HANDOVER_ITEMS_INVALID"
    ok = handover.verify(actor=desk, handover=row, code=code, items=[], other_items="Box")
    assert ok.status == "DELIVERED" and ok.items == [] and ok.other_items == "Box"


def test_the_rules_of_starting_one_handover(issued, person, world):
    reg, desk = issued, person("collection_desk")
    with pytest.raises(BusinessRuleError) as bad:
        handover.start(actor=desk, registration=reg, channel="FAX")
    assert bad.value.code == "validation"
    owner = reg.owner_person
    owner.mobile = ""
    owner.save()
    with pytest.raises(BusinessRuleError) as none:
        handover.start(actor=desk, registration=reg, channel="SMS")
    assert none.value.code == "HANDOVER_NO_CONTACT"
    row = handover.start(actor=desk, registration=reg, channel="EMAIL")
    with pytest.raises(BusinessRuleError) as again:
        handover.start(actor=desk, registration=reg, channel="EMAIL")
    assert again.value.code == "HANDOVER_STARTED"
    cancelled = handover.cancel(actor=desk, handover=row, reason="owner left")
    assert cancelled.status == "CANCELLED"
    Otp.objects.filter(purpose="HANDOVER").update(
        created_at=timezone.now() - timezone.timedelta(minutes=5)
    )  # a new code may be asked for a minute later
    with pytest.raises(BusinessRuleError) as reason:
        handover.cancel(actor=desk, handover=row, reason="x")
    assert reason.value.code == "HANDOVER_NOT_OPEN"
    again2 = handover.start(actor=desk, registration=reg, channel="EMAIL")  # a new one may start
    handover.verify(actor=desk, handover=again2, code=last_code(), items=["BLUE_BOOK"])
    with pytest.raises(BusinessRuleError) as done:
        handover.start(actor=desk, registration=reg, channel="EMAIL")
    assert done.value.code in ("HANDOVER_DONE", "HANDOVER_NOT_READY")
    assert DocumentHandover.objects.filter(registration=reg).count() == 2  # nothing deleted


def test_the_collection_step_cannot_be_clicked_through_without_the_handover(issued, person):
    reg = issued
    task = open_task(Application.objects.get(pk=reg.application_id), "collection_desk")
    assert task is not None
    with pytest.raises(BusinessRuleError) as e:
        approvals.approve(actor=person("collection_desk"), task=task)
    assert e.value.code == "GATE_FAILED"
    assert Application.objects.get(pk=reg.application_id).state == S.READY_FOR_COLLECTION


def test_the_handover_api_needs_the_permission_and_runs_the_whole_flow(
    issued, person, world, signatory_set, object_store
):
    reg = issued
    plate_print.print_plate(actor=world.actor, registration=reg)
    url = f"{R}{reg.pk}/handover/"
    assert api(person("officer")).get(url).status_code == 403
    desk = api(person("collection_desk"))
    got = desk.get(url).json()
    assert got["can_start"] is True and "PLATE" in got["items_available"]
    assert desk.post(f"{url}start/", {"channel": "EMAIL"}, format="json").status_code == 200
    again = desk.post(f"{url}start/", {"channel": "EMAIL"}, format="json")
    assert again.status_code == 422 and again.json()["code"] == "HANDOVER_STARTED"
    wrong = desk.post(f"{url}verify/", {"code": "123456", "items": ["PLATE"]}, format="json")
    assert wrong.status_code == 422
    assert desk.get(url).json()["current"]["wrong_tries"] == 1
    ok = desk.post(
        f"{url}verify/", {"code": last_code(), "items": ["PLATE", "BLUE_BOOK"]}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["delivered"] is True
    assert Application.objects.get(pk=reg.application_id).state == S.COLLECTED


def test_a_scripted_simulation_still_reaches_collected_without_a_code(
    world, person, django_capture_on_commit_callbacks, object_store
):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    simulation.run_to_end(
        Application.objects.get(pk=app.pk),
        payer=world.actor,
        officer=person("dscc_admin"),
    )
    assert Application.objects.get(pk=app.pk).state == S.COLLECTED
    assert DocumentHandover.objects.filter(registration=reg, status="DELIVERED").exists()


# ------------------------------------------------------------------ citizen visibility


def test_the_citizen_downloads_the_blue_book_only_when_the_setting_allows(
    issued, django_user_model, world
):
    reg = issued
    issuance.regenerate_documents(registration=reg, actor=world.actor)  # the Blue Book PDF
    me = django_user_model.objects.create_user(
        "owner-72@example.com", None, user_type="CITIZEN", person=reg.owner_person
    )
    base = f"/api/v1/citizen/vehicles/{reg.vehicle_id}"
    row = api(me).get("/api/v1/citizen/vehicles/").json()[0]["registration"]
    assert row["has_blue_book"] is False and row["has_card"] is False
    off = api(me).get(f"{base}/blue-book/")
    assert off.status_code == 422 and off.json()["code"] == "CITIZEN_DOWNLOAD_OFF"
    set_setting("CITIZEN_CAN_DOWNLOAD_BLUEBOOK", True)
    assert api(me).get("/api/v1/citizen/vehicles/").json()[0]["registration"]["has_blue_book"]
    assert api(me).get(f"{base}/blue-book/").status_code == 200


# ------------------------------------------------------------------ a partial collection (X18)


def test_a_collection_with_only_the_blue_book_is_partial_and_the_rest_can_follow(
    issued, world, person, signatory_set, object_store
):
    """The human, 2026-12-22 (G-004): the Blue Book alone may be collected; the registration is
    marked partly collected and the plate and card are handed over later."""
    reg, desk = issued, person("collection_desk")
    first = handover.start(actor=desk, registration=reg, channel="EMAIL")
    handover.verify(actor=desk, handover=first, code=last_code(), items=["BLUE_BOOK"])
    status = handover.status(reg)
    assert status["collection"]["state"] == "PARTIAL"
    assert status["collection"]["missing"] == ["PLATE", "CARD"]
    assert Application.objects.get(pk=reg.application_id).state == S.COLLECTED
    assert not status["can_start"]  # nothing else is printed yet
    with pytest.raises(BusinessRuleError) as nothing:
        handover.start(actor=desk, registration=reg, channel="EMAIL")
    assert nothing.value.code == "HANDOVER_NOT_READY"

    plate_print.print_plate(actor=world.actor, registration=reg)  # the plate is printed later
    status = handover.status(reg)
    assert status["can_start"] and status["items_available"] == ["PLATE"]  # the Blue Book is done
    Otp.objects.filter(purpose="HANDOVER").update(
        created_at=timezone.now() - timezone.timedelta(minutes=5)
    )
    second = handover.start(actor=desk, registration=reg, channel="EMAIL")
    with pytest.raises(BusinessRuleError) as again:  # the Blue Book was already handed over
        handover.verify(actor=desk, handover=second, code=last_code(), items=["BLUE_BOOK"])
    assert again.value.code == "HANDOVER_ITEMS_INVALID"
    handover.verify(actor=desk, handover=second, code=last_code(), items=["PLATE"])
    status = handover.status(reg)
    assert status["collection"]["state"] == "PARTIAL"
    assert status["collection"]["missing"] == ["CARD"]
    assert Application.objects.get(pk=reg.application_id).state == S.COLLECTED
    assert len(status["log"]) == 2


def test_a_collection_of_all_three_is_complete_and_cannot_start_again(
    issued, person, signatory_set, object_store
):
    from apps.fleet.models import DocumentHandover

    reg, desk = issued, person("collection_desk")
    row = handover.start(actor=desk, registration=reg, channel="EMAIL")
    handover.verify(actor=desk, handover=row, code=last_code(), items=["BLUE_BOOK"])
    assert handover.collection(reg)["state"] == "PARTIAL"
    # the plate and the card were handed over at a second visit (written as the log row directly:
    # printing a card needs a photo this fixture does not have)
    DocumentHandover.objects.create(
        registration=reg,
        application_id=reg.application_id,
        status="DELIVERED",
        channel="EMAIL",
        target_hint="x",
        started_by=desk,
        items=["PLATE", "CARD"],
        delivered_by=desk,
        delivered_at=timezone.now(),
    )
    status = handover.status(reg)
    assert status["collection"] == {
        "state": "COMPLETE",
        "missing": [],
        "delivered_items": ["BLUE_BOOK", "CARD", "PLATE"],
    }
    assert not status["can_start"]
    with pytest.raises(BusinessRuleError) as done:
        handover.start(actor=desk, registration=reg, channel="EMAIL")
    assert done.value.code == "HANDOVER_DONE"


# ------------------------------------------------------------------ duplicates (W17 walk, B-073)


def later_code_allowed() -> None:
    Otp.objects.filter(purpose="HANDOVER").update(
        created_at=timezone.now() - timezone.timedelta(minutes=5)
    )


def approved_request(kind, reg, world, person, callbacks) -> Application:
    app = requests.create_request(
        actor=world.actor,
        type=kind,
        registration=reg,
        data={"reason": "LOST", "gd_number": "GD-1"},
    )
    verify_docs(app)
    with callbacks(execute=True):
        approvals.approve(actor=person("officer"), task=open_task(app, "officer"))
    effects.apply_effect(application_id=app.pk)
    app.refresh_from_db()
    assert app.state == S.READY_FOR_COLLECTION
    return app


def test_a_duplicate_blue_book_is_handed_over_after_the_papers_of_the_registration(
    issued, world, person, django_capture_on_commit_callbacks
):
    """Before, no desk could hand a duplicate over: it stayed "ready for collection" for ever."""
    reg, desk = issued, person("collection_desk")
    copy = approved_request(
        "DUPLICATE_BLUE_BOOK", reg, world, person, django_capture_on_commit_callbacks
    )
    # the registration itself was not collected yet: that comes first
    assert handover.status(reg)["application_id"] == str(reg.application_id)
    first = handover.start(actor=desk, registration=reg, channel="EMAIL")
    handover.verify(actor=desk, handover=first, code=last_code(), items=["BLUE_BOOK"])
    copy.refresh_from_db()
    assert copy.state == S.READY_FOR_COLLECTION

    status = handover.status(reg)
    assert status["application_no"] == copy.application_no and status["can_start"]
    assert status["items_available"] == ["BLUE_BOOK"]
    later_code_allowed()
    second = handover.start(actor=desk, registration=reg, channel="EMAIL")
    with pytest.raises(BusinessRuleError) as other:
        handover.verify(actor=desk, handover=second, code=last_code(), items=["CARD"])
    assert other.value.code == "HANDOVER_ITEMS_INVALID"
    done = handover.verify(actor=desk, handover=second, code=last_code(), items=["BLUE_BOOK"])
    assert done.application_id == copy.pk
    copy.refresh_from_db()
    assert copy.state == S.COLLECTED
    assert not handover.status(reg)["can_start"]


def test_a_duplicate_plate_waits_for_the_plate_printed_after_its_approval(
    issued, world, person, signatory_set, object_store, django_capture_on_commit_callbacks
):
    reg, desk = issued, person("collection_desk")
    plate_print.print_plate(actor=world.actor, registration=reg)
    first = handover.start(actor=desk, registration=reg, channel="EMAIL")
    handover.verify(actor=desk, handover=first, code=last_code(), items=["PLATE", "BLUE_BOOK"])
    copy = approved_request(
        "DUPLICATE_PLATE", reg, world, person, django_capture_on_commit_callbacks
    )
    status = handover.status(reg)
    assert status["application_id"] == str(copy.pk) and not status["can_start"]
    assert status["collection"]["missing"] == ["PLATE"]  # the lost plate does not count
    later_code_allowed()
    with pytest.raises(BusinessRuleError) as early:
        handover.start(actor=desk, registration=reg, channel="EMAIL")
    assert early.value.code == "HANDOVER_NOT_READY"

    old = reg.document_prints.get(doc_type="PLATE")
    old.pk = None  # the new plate comes off the printer
    old.invoice = None
    old.printed_at = timezone.now()
    old.save(force_insert=True)
    second = handover.start(actor=desk, registration=reg, channel="EMAIL")
    handover.verify(actor=desk, handover=second, code=last_code(), items=["PLATE"])
    copy.refresh_from_db()
    assert copy.state == S.COLLECTED
