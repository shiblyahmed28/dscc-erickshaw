# ruff: noqa: F811, RUF001
"""R5.3: the two-page registration card, its gate, data, settings and rules sanitiser."""

import base64
import io

import pytest
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core import pii, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import invoices
from apps.finance.enums import FeeCode, InvoiceKind
from apps.fleet import card_settings
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import DocumentPrint, QrToken
from apps.workflow import card_print, plate_print
from apps.workflow.models import Application, ApplicationDocument
from apps.workflow.tests.test_engine import (  # noqa: F401
    masters,
    person,
    world,
)
from apps.workflow.tests.test_issuance import (  # noqa: F401
    approved,
    object_store,
)
from apps.workflow.tests.test_plate_print import PNG, issued, signatory_set  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/fleet/registrations/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


def text_of(object_store, file) -> str:
    reader = PdfReader(io.BytesIO(object_store[file.object_key]))
    return " ".join(" ".join(p.extract_text().split()) for p in reader.pages)


@pytest.fixture
def photo(issued, object_store):
    """The application's PHOTO document points at a real image in the (fake) object store."""
    docs = ApplicationDocument.objects.filter(
        application_id=issued.application_id, doc_type="PHOTO", file__isnull=False
    )
    assert docs.exists()
    for d in docs:
        object_store[d.file.object_key] = PNG
        d.file.mime_type = "image/png"
        d.file.save(update_fields=["mime_type"])
    return docs.first().file


def pay_card_fee(reg, actor):
    inv = card_print.create_fee_invoice(actor=actor, registration=reg)
    invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    return inv


def owner_of(reg):
    return fleet_selectors.current_owner(reg.vehicle).person


# --- gate and data -------------------------------------------------------------------------------


def test_the_card_needs_the_fee_a_photo_and_a_signatory(
    issued, world, photo, signatory_set, object_store
):
    reg, actor = issued, world.actor
    state = card_print.status(reg)  # W7.2: the first card is free
    assert state["reasons"] == [] and state["can_create_fee_invoice"] is False
    ApplicationDocument.objects.filter(application_id=reg.application_id, doc_type="PHOTO").update(
        file=None
    )
    with pytest.raises(BusinessRuleError) as e:  # a missing photo is a message, never a blank
        card_print.print_card(actor=actor, registration=reg)
    assert e.value.code == "CARD_NO_PHOTO" and not DocumentPrint.objects.exists()


def test_the_card_has_two_pages_full_nid_and_the_owner_qr(
    issued, world, photo, signatory_set, object_store
):
    reg, actor = issued, world.actor
    pay_card_fee(reg, actor)
    row = card_print.print_card(actor=actor, registration=reg)
    reader = PdfReader(io.BytesIO(object_store[row.file.object_key]))
    assert len(reader.pages) == 2 and row.doc_type == "CARD" and row.cycle_no == 1
    assert round(float(reader.pages[0].mediabox.width) / 2.8346) == 105  # A6 portrait
    person = owner_of(reg)
    nid = pii.decrypt(bytes(person.nid_encrypted))
    front = " ".join(reader.pages[0].extract_text().split())
    bn_nid = nid.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    assert bn_nid in front.replace(" ", "")  # the FULL number (R-D19), not masked
    assert reg.plate_no_bn.replace(" ", "") in front.replace(" ", "")
    back = reader.pages[1].extract_text()  # (pypdf drops some Bangla conjuncts: compare digits)
    assert "11." in back and "১৮" in back and "৪(১০)" in back  # numbered rules cite rule numbers
    assert QrToken.objects.filter(target_type="OWNER", target_id=person.pk).exists()
    log = AuditLog.objects.filter(entity="fleet.document_print", entity_id=row.pk).get()
    assert nid not in str(log.after) and log.after["document"] == "card"  # never audited with NID


def test_one_renewal_invoice_pays_for_a_plate_and_a_card(
    issued, world, photo, signatory_set, object_store
):
    reg, actor = issued, world.actor
    app = Application.objects.get(pk=reg.application_id)
    inv = invoices.create_invoice(
        actor=actor,
        kind=InvoiceKind.APPLICATION,
        lines=[(str(FeeCode.PLATE_PRINT), 1), (str(FeeCode.CARD_PRINT), 1)],
        application=app,
    )
    invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    plate = plate_print.print_plate(actor=actor, registration=reg)
    card = card_print.print_card(actor=actor, registration=reg)
    assert plate.invoice_id is None and card.invoice_id is None  # the first ones are free (W7.2)
    again_plate = plate_print.print_plate(actor=actor, registration=reg)
    again_card = card_print.print_card(actor=actor, registration=reg)
    assert again_plate.invoice_id == again_card.invoice_id == inv.pk  # one invoice, both reprints
    assert card_print.status(reg)["can_print"] is False  # the next reprint needs a new payment
    assert plate_print.status(reg)["can_print"] is False


@pytest.mark.parametrize("size,width", [("A6", 105), ("CR80", 54)])
def test_both_sizes_stay_on_two_pages_with_very_long_text(
    issued, world, photo, signatory_set, object_store, size, width
):
    reg, actor = issued, world.actor
    person = owner_of(reg)
    person.name_bn = "মোহাম্মদ আব্দুর রহমান খান চৌধুরী " * 4
    person.father_name = "আবুল কালাম মোহাম্মদ আজাদ হোসেন " * 4
    person.present_address = "বাড়ি ১২৩, রোড ৪৫, ব্লক-গ, লালবাগ, ঢাকা-১২১১ " * 6
    person.save()
    card_settings.save(actor=actor, data={"size": size})
    pay_card_fee(reg, actor)
    row = card_print.print_card(actor=actor, registration=reg)
    reader = PdfReader(io.BytesIO(object_store[row.file.object_key]))
    assert len(reader.pages) == 2  # nothing spills onto a third page
    assert round(float(reader.pages[0].mediabox.width) / 2.8346) == width
    if size == "CR80":  # compact layout cuts long text with an ellipsis
        assert "…" in reader.pages[0].extract_text()
    assert card_settings.get_layout().size == size


def test_the_default_rules_fit_both_sizes_and_cite_rule_numbers():
    html = card_settings.sanitise_rules(card_settings.get_rules())
    assert html.count("<li>") == html.count("বিধি") >= 8
    for size in ("A6", "CR80"):
        pt, fits = card_print.fit_rules(html, size)
        assert fits and pt >= card_print.MIN_RULES_PT[size]
    pt, fits = card_print.fit_rules("<ol><li>" + "ক" * 5000 + "</li></ol>", "CR80")
    assert fits is False  # the settings page warns instead of silently clipping


# --- settings and sanitiser --------------------------------------------------------------------


def test_the_rules_editor_keeps_only_allowed_tags():
    dirty = (
        '<ol onclick="x()"><li>এক <b>মোটা</b></li></ol><script>alert(1)</script>'
        '<a href="http://evil">লিংক</a><img src=x onerror=y><style>p{}</style><p>শেষ'
    )
    clean = card_settings.sanitise_rules(dirty)
    assert clean == "<ol><li>এক <b>মোটা</b></li></ol>লিংক<p>শেষ</p>"
    assert "script" not in clean and "onclick" not in clean and "href" not in clean
    assert card_settings.sanitise_rules("a < b & c") == "a &lt; b &amp; c"


def test_settings_api_rules_draft_flag_preview_and_permissions(person, object_store):
    admin, officer = person("dscc_admin"), person("officer")
    url = "/api/v1/fleet/card-settings/"
    assert api(officer).put(url, {"size": "CR80"}, format="json").status_code == 403
    got = api(admin).get(url).json()
    assert got["background"] == "#F4EE9A" and got["size"] == "A6" and got["rules_is_draft"] is True
    bad = api(admin).put(url, {"size": "A3"}, format="json")
    assert bad.status_code in (400, 422)
    ok = api(admin).put(
        url,
        {"size": "CR80", "crop_marks": True, "rules": "<ol><li>নতুন<script>x</script></li></ol>"},
        format="json",
    )
    body = ok.json()
    assert ok.status_code == 200 and body["rules"] == "<ol><li>নতুন</li></ol>"
    assert body["rules_is_draft"] is False and body["size"] == "CR80" and body["crop_marks"]
    pdf = api(admin).post(f"{url}preview/", {"size": "A6"}, format="json")
    assert pdf.status_code == 200
    reader = PdfReader(io.BytesIO(base64.b64decode(pdf.json()["pdf_base64"])))
    assert len(reader.pages) == 2
    assert card_settings.get_layout().size == "CR80"  # a preview saves nothing


def test_card_endpoints_and_citizen_download(
    issued, world, person, photo, signatory_set, object_store, django_user_model
):
    reg = issued
    assert (
        api(person("licence_verification_officer")).get(f"{R}{reg.pk}/card-status/").status_code
        == 403
    )  # X10.1: a role without the print rights
    officer = api(person("officer"))
    assert officer.get(f"{R}{reg.pk}/card-pdf/").status_code == 404
    out = officer.post(f"{R}{reg.pk}/print-card/")  # the first card is free (W7.2)
    assert out.status_code == 201 and out.json()["url"].startswith("https://files.test/")
    assert officer.get(f"{R}{reg.pk}/card-pdf/").status_code == 200
    assert officer.post(f"{R}{reg.pk}/print-card/").status_code == 422  # a reprint needs the fee
    made = officer.post(f"{R}{reg.pk}/card-fee-invoice/")
    assert made.status_code == 201
    invoices.mock_pay(actor=world.actor, invoice_id=made.json()["id"])
    assert officer.post(f"{R}{reg.pk}/print-card/").status_code == 201
    me = django_user_model.objects.create_user(
        "owner@example.com", None, user_type="CITIZEN", person=owner_of(reg)
    )
    base = f"/api/v1/citizen/vehicles/{reg.vehicle_id}"
    # W7.2: the card is collected at the desk; a citizen downloads it only when the DSCC allows
    assert api(me).get("/api/v1/citizen/vehicles/").json()[0]["registration"]["has_card"] is False
    assert api(me).get(f"{base}/card/").status_code == 422
    settings_store.save_current("CITIZEN_CAN_DOWNLOAD_CARD", True, group="citizen")
    assert api(me).get("/api/v1/citizen/vehicles/").json()[0]["registration"]["has_card"] is True
    assert api(me).get(f"{base}/card/").status_code == 200
    other = django_user_model.objects.create_user("o2@example.com", None, user_type="CITIZEN")
    assert api(other).get(f"{base}/card/").status_code == 404
