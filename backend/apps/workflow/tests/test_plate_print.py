# ruff: noqa: F811
"""R5.2: the licence plate is printed only after the payment checks, once per paid print fee."""

import base64
import io

import pytest
from django.core.management import call_command
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import bangla_calendar
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File, Setting
from apps.finance import invoices
from apps.finance.enums import FeeCode
from apps.finance.models import FeeType
from apps.fleet import plate_settings
from apps.fleet.models import DocumentPrint, Registration
from apps.iam.models import StaffProfile
from apps.workflow import issuance, plate_print
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    person,
    world,
)
from apps.workflow.tests.test_issuance import (  # noqa: F401
    approved,
    object_store,
)

pytestmark = pytest.mark.django_db
R = "/api/v1/fleet/registrations/"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


def pdf_text(object_store, file) -> str:
    reader = PdfReader(io.BytesIO(object_store[file.object_key]))
    return " ".join(" ".join(p.extract_text().split()) for p in reader.pages)


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks, object_store):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    call_command("seed_fees", verbosity=0)  # after issue: no application invoice in the way
    return reg


@pytest.fixture
def signatory_set(person, object_store):
    """A plate signatory with a signature image."""
    from apps.iam import signatory

    user = person("cro")
    object_store["sig/1.png"] = PNG
    file = File.objects.create(
        bucket="b",
        object_key="sig/1.png",
        original_name="sig.png",
        mime_type="image/png",
        size_bytes=len(PNG),
        sha256="0" * 64,
        purpose="STAFF_SIGNATURE",
    )
    StaffProfile.objects.update_or_create(user=user, defaults={"signature_file": file})
    signatory.save(actor=user, data={"plate": user.pk, "card": user.pk})
    return user


def settle_cycle_invoices(reg, actor):
    """Pay everything the registration owes so far (the application invoice)."""
    from apps.finance.models import Invoice

    for inv in Invoice.objects.filter(application_id=reg.application_id, status="UNPAID"):
        invoices.mock_pay(actor=actor, invoice_id=inv.pk)


def pay_fee(reg, actor):
    inv = plate_print.create_fee_invoice(actor=actor, registration=reg)
    invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    return inv


# --- gating matrix ----------------------------------------------------------------------------


def test_nothing_is_printed_until_every_invoice_and_the_print_fee_are_paid(
    issued, world, signatory_set, object_store
):
    reg, actor = issued, world.actor
    # W7.2: the first plate of a registration is free, whatever the fee table says
    free = plate_print.status(reg)
    assert free["can_print"] and free["fee_required"] is False
    first = plate_print.print_plate(actor=actor, registration=reg)
    assert first.invoice_id is None

    # a reprint (a lost plate) needs the fee
    state = plate_print.status(reg)
    assert not state["can_print"] and "PLATE_FEE_REQUIRED" in state["reasons"]
    assert state["can_create_fee_invoice"] is True
    with pytest.raises(BusinessRuleError) as e:
        plate_print.print_plate(actor=actor, registration=reg)
    assert e.value.code == "PLATE_FEE_REQUIRED" and DocumentPrint.objects.count() == 1

    inv = plate_print.create_fee_invoice(actor=actor, registration=reg)
    state = plate_print.status(reg)  # an unpaid invoice of the cycle blocks the print
    assert not state["can_print"] and "PLATE_UNPAID_INVOICES" in state["reasons"]
    assert state["open_fee_invoice"]["invoice_no"] == inv.invoice_no
    assert state["can_create_fee_invoice"] is False
    with pytest.raises(BusinessRuleError) as e:  # one open fee invoice at a time
        plate_print.create_fee_invoice(actor=actor, registration=reg)
    assert e.value.code == "PLATE_FEE_INVOICE_OPEN"

    invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    row = plate_print.print_plate(actor=actor, registration=reg)
    assert row.invoice_id == inv.pk and row.doc_type == "PLATE" and row.cycle_no == 1
    assert AuditLog.objects.filter(entity="fleet.document_print", entity_id=row.pk).exists()


def test_a_reprint_needs_another_paid_fee_and_the_fee_is_used_once(
    issued, world, signatory_set, object_store
):
    reg, actor = issued, world.actor
    plate_print.print_plate(actor=actor, registration=reg)  # the first plate is free (W7.2)
    state = plate_print.status(reg)
    assert not state["can_print"] and state["reasons"] == ["PLATE_FEE_REQUIRED"]
    assert state["last_print"] is not None
    with pytest.raises(BusinessRuleError):
        plate_print.print_plate(actor=actor, registration=reg)  # same cycle, lost plate
    pay_fee(reg, actor)
    plate_print.print_plate(actor=actor, registration=reg)
    assert DocumentPrint.objects.filter(registration=reg).count() == 2
    assert DocumentPrint.objects.values("invoice").distinct().count() == 2


def test_the_registration_invoice_pays_for_the_first_print_only(
    issued, world, signatory_set, object_store
):
    """W7.2: the first plate is free and uses no invoice; a paid ``PLATE_PRINT`` line on the
    application's invoice then covers one reprint."""
    from apps.finance.enums import InvoiceKind
    from apps.workflow.models import Application

    reg, actor = issued, world.actor
    app = Application.objects.get(pk=reg.application_id)
    inv = invoices.create_invoice(
        actor=actor,
        kind=InvoiceKind.APPLICATION,
        lines=[(str(FeeCode.PLATE_PRINT), 1)],
        application=app,
    )
    state = plate_print.status(reg)
    assert state["can_create_fee_invoice"] is False  # the first plate is free: no fee asked
    assert state["reasons"] == ["PLATE_UNPAID_INVOICES"]  # but an unpaid invoice still blocks
    invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    row = plate_print.print_plate(actor=actor, registration=reg)
    assert row.invoice_id is None  # free: the paid fee stays unused
    reprint = plate_print.print_plate(actor=actor, registration=reg)
    assert reprint.invoice_id == inv.pk  # it pays for the first reprint
    assert plate_print.status(reg)["can_create_fee_invoice"] is True  # the next is a new payment


def test_a_revoked_registration_cannot_print(issued, world, signatory_set, object_store):
    reg = issued
    pay_fee(reg, world.actor)
    Registration.objects.filter(pk=reg.pk).update(status="CANCELLED")
    reg.refresh_from_db()
    state = plate_print.status(reg)
    assert "PLATE_NOT_ACTIVE" in state["reasons"] and state["can_create_fee_invoice"] is False
    with pytest.raises(BusinessRuleError) as e:
        plate_print.print_plate(actor=world.actor, registration=reg)
    assert e.value.code == "PLATE_NOT_ACTIVE"


def test_without_a_configured_fee_nothing_extra_is_asked(
    issued, world, signatory_set, object_store
):
    FeeType.objects.filter(code=FeeCode.PLATE_PRINT).update(is_active=False)
    state = plate_print.status(issued)
    assert state["fee_required"] is False and state["can_print"] is True
    row = plate_print.print_plate(actor=world.actor, registration=issued)
    assert row.invoice_id is None


def test_a_missing_signatory_or_qr_stops_the_print_before_any_charge_is_used(
    issued, world, person, object_store
):
    reg = issued
    inv = pay_fee(reg, world.actor)
    with pytest.raises(BusinessRuleError) as e:
        plate_print.print_plate(actor=world.actor, registration=reg)
    assert e.value.code == "PLATE_NO_SIGNATORY"
    assert not DocumentPrint.objects.filter(invoice=inv).exists()  # the paid fee is still unused
    # X11 (I-33): the panel names what is missing instead of offering a print that is refused
    state = plate_print.status(reg)
    assert state["fee_paid"] is True and state["can_print"] is False
    assert state["reasons"] == ["PLATE_NO_SIGNATORY"]
    assert plate_print.status(reg, kind=plate_print.CARD)["reasons"] == ["CARD_NO_SIGNATORY"]
    reg.qr_tokens.update(revoked_at=timezone.now())
    assert plate_print.status(reg)["reasons"] == ["PLATE_NO_QR", "PLATE_NO_SIGNATORY"]


# --- the PDF ----------------------------------------------------------------------------------


def test_the_plate_pdf_carries_the_number_and_the_dates_in_both_calendars(
    issued, world, signatory_set, object_store
):
    reg = issued
    pay_fee(reg, world.actor)
    row = plate_print.print_plate(actor=world.actor, registration=reg)
    text = pdf_text(object_store, row.file)
    assert reg.plate_no_bn.replace(" ", "") in text.replace(" ", "")
    # (pypdf drops some Bangla conjuncts, so only ASCII, digits and plain words are compared)
    assert "www.dscc.gov.bd" in text and "ঢাকা দক্ষিণ সিটি" in text
    assert text.count("খ্রিস্টাব্দ") == 3 and text.count("বঙ্গাব্দ") == 3  # registration, renewal, fitness
    expiry = reg.valid_until
    assert bangla_calendar.format_gregorian_bn(expiry).replace(" ", "") in text.replace(" ", "")
    assert bangla_calendar.format_date_bn(expiry).replace(" ", "") in text.replace(" ", "")
    assert row.settings_snapshot["background"] == "#F7D417"
    page = PdfReader(io.BytesIO(object_store[row.file.object_key])).pages[0]
    assert round(float(page.mediabox.width) / 2.8346) == 210  # A5 landscape by default
    assert round(float(page.mediabox.height) / 2.8346) == 148


def test_settings_change_the_output(issued, world, signatory_set, object_store):
    reg = issued
    plate_settings.save_layout(
        actor=world.actor,
        data={
            "size": "A4",
            "background": "#aabbcc",
            "vehicle_label": "ZZLABEL",
            "show_dates": ["registration"],
        },
    )
    pay_fee(reg, world.actor)
    row = plate_print.print_plate(actor=world.actor, registration=reg)
    text = pdf_text(object_store, row.file)
    assert "ZZLABEL" in text
    assert text.count("খ্রিস্টাব্দ") == 1 and text.count("বঙ্গাব্দ") == 1  # only the expiry
    page = PdfReader(io.BytesIO(object_store[row.file.object_key])).pages[0]
    assert round(float(page.mediabox.width) / 2.8346) == 297
    assert row.settings_snapshot["background"] == "#AABBCC"
    assert row.settings_snapshot["dates"] == ["registration"]


def test_the_background_colour_is_painted(issued, world, signatory_set, object_store):
    """Render the first page to an image and check the sheet colour (a visual snapshot)."""
    fitz = pytest.importorskip("fitz")
    plate_settings.save_layout(actor=world.actor, data={"background": "#F7D417"})
    pay_fee(issued, world.actor)
    row = plate_print.print_plate(actor=world.actor, registration=issued)
    doc = fitz.open(stream=object_store[row.file.object_key], filetype="pdf")
    pix = doc[0].get_pixmap(dpi=50)
    # bottom-centre is inside the plate but away from text and the hologram circle edge
    r, g, b = pix.pixel(int(pix.width * 0.25), int(pix.height * 0.62))[:3]
    assert max(abs(r - 0xF7), abs(g - 0xD4), abs(b - 0x17)) <= 2  # JPEG-free, rounding only
    top_band = pix.pixel(int(pix.width * 0.02), int(pix.height * 0.36))[:3]
    assert max(abs(c - e) for c, e in zip(top_band, (0x0B, 0x7A, 0x3E), strict=True)) <= 2


# --- API --------------------------------------------------------------------------------------


def test_the_print_endpoints_need_the_permission_and_never_serve_an_unprinted_plate(
    issued, world, person, signatory_set, object_store
):
    reg = issued
    reader = api(person("licence_verification_officer"))  # X10.1: a role without the print rights
    assert reader.get(f"{R}{reg.pk}/print-status/").status_code == 403
    assert reader.post(f"{R}{reg.pk}/print-plate/").status_code == 403
    officer = api(person("officer"))
    st = officer.get(f"{R}{reg.pk}/print-status/").json()
    assert st["can_print"] is True and st["fee_required"] is False  # the first plate is free
    assert officer.get(f"{R}{reg.pk}/plate-pdf/").status_code == 404  # nothing printed yet
    assert officer.post(f"{R}{reg.pk}/print-plate/").status_code == 201
    assert officer.get(f"{R}{reg.pk}/plate-pdf/").status_code == 200
    assert officer.post(f"{R}{reg.pk}/print-plate/").status_code == 422  # a reprint needs the fee
    made = officer.post(f"{R}{reg.pk}/print-fee-invoice/")
    assert made.status_code == 201
    invoices.mock_pay(actor=world.actor, invoice_id=made.json()["id"])
    out = officer.post(f"{R}{reg.pk}/print-plate/")
    assert out.status_code == 201 and out.json()["url"].startswith("https://files.test/")
    assert officer.get(f"{R}{reg.pk}/plate-pdf/").status_code == 200
    assert AuditLog.objects.filter(entity="fleet.registration", entity_id=reg.pk).exists()


def test_settings_api_preview_and_permissions(person, object_store):
    admin, officer = person("dscc_admin"), person("officer")
    url = "/api/v1/fleet/plate-settings/"
    assert api(officer).put(url, {"background": "#112233"}, format="json").status_code == 403
    got = api(admin).get(url).json()
    assert got["background"] == "#F7D417" and got["size"] == "A5" and got["size_mm"] == [210, 148]
    bad = api(admin).put(url, {"background": "yellow"}, format="json")
    assert bad.status_code == 422 and "PLATE_SETTING_INVALID" in str(bad.json())
    ok = api(admin).put(url, {"background": "#112233", "show_dates": ["fitness"]}, format="json")
    assert ok.status_code == 200 and ok.json()["show_dates"] == ["fitness"]
    assert Setting.objects.get(code=plate_settings.KEY).value["background"] == "#112233"
    assert AuditLog.objects.filter(entity="core.setting", entity_id=plate_settings.KEY).exists()
    pdf = api(admin).post(f"{url}preview/", {"size": "A4"}, format="json")
    assert pdf.status_code == 200
    assert base64.b64decode(pdf.json()["pdf_base64"]).startswith(b"%PDF")
    assert plate_settings.get_layout().size == "A5"  # the preview saved nothing


def test_custom_size_is_validated():
    with pytest.raises(BusinessRuleError):
        plate_settings.validate({"size": "CUSTOM", "custom_width_mm": 10, "custom_height_mm": 10})
    layout = plate_settings.validate(
        {"size": "CUSTOM", "custom_width_mm": 200, "custom_height_mm": 100}
    )
    assert layout.size_mm == (200.0, 100.0)
