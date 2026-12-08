# ruff: noqa: RUF001
"""R4.2: Mushak-6.3: serial, paid transaction, fiscal year, cancel, PDF, register, summary, API."""

import io
import threading
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
import time_machine
from django.core.management import call_command
from django.db import connection, transaction
from django.template.loader import render_to_string
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import storage
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import invoices, mushak
from apps.finance.enums import InvoiceKind, MushakStatus
from apps.finance.models import FeeType, Invoice, Mushak63
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType

pytestmark = pytest.mark.django_db
D = Decimal
F = "/api/v1/finance/"
DHAKA = ZoneInfo("Asia/Dhaka")


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed_fees", verbosity=0)


@pytest.fixture(autouse=True)
def object_store(monkeypatch):
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (
            f"https://files.test/{key}",
            timezone.now() + timedelta(minutes=5),
        ),
    )
    return objects


@pytest.fixture
def actor(django_user_model):
    from apps.iam.testing import give_counter_rights

    return give_counter_rights(
        django_user_model.objects.create_user("m@dscc.local", "pw-12345-test", user_type="STAFF")
    )


def pay(actor, code="FITNESS", qty=1, **kw):
    """A VAT-bearing invoice, paid in one go with the counter receipt path."""
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[(code, qty)], **kw)
    # one paper receipt pays one invoice (X10.3, ``RECEIPT_NO_USED``): each payment has its own
    return invoices.record_counter_payment(actor=actor, invoice=inv, receipt_no=f"R-{inv.pk}")


def serial_of(invoice):
    return Mushak63.objects.get(invoice=invoice).serial


# ------------------------------------------------------------------ the serial and the trigger


def test_fiscal_year_runs_from_july_to_june():
    assert mushak.fiscal_year(date(2027, 6, 30)) == "2026-27"
    assert mushak.fiscal_year(date(2027, 7, 1)) == "2027-28"
    assert mushak.fiscal_year(date(2026, 11, 24)) == "2026-27"
    assert mushak.fiscal_year(date(2099, 12, 31)) == "2099-00"  # the century wraps to 00
    assert mushak.format_serial("2026-27", 1) == "৬.৩-২০২৬-২৭-০০০০০০১"
    assert mushak.format_serial("2027-28", 12345) == "৬.৩-২০২৭-২৮-০০১২৩৪৫"


def test_paying_an_invoice_creates_one_mushak_with_the_next_serial(actor):
    first, second = pay(actor, "REG_2P"), pay(actor, "REG_4P")  # DSCC's fees: DSCC's sequence
    fy = mushak.fiscal_year(timezone.localdate())
    assert serial_of(first) == mushak.format_serial(fy, 1)
    assert serial_of(second) == mushak.format_serial(fy, 2)
    row = Mushak63.objects.get(invoice=first)
    assert (row.base_amount, row.vat_amount, row.tax_amount, row.total_amount) == (
        D("8000.00"), D("1200.00"), D("0.00"), D("9200.00"),
    )  # fmt: skip
    assert row.status == MushakStatus.ISSUED and row.fiscal_year == fy and row.seq == 1
    assert AuditLog.objects.filter(entity="finance.mushak63", action="CREATE").count() == 2


def test_it_is_issued_once_only_when_fully_paid_and_only_for_vat(actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("REG_2P", 1)])
    invoices.apply_payment_amount(
        actor=actor, invoice_id=inv.pk, amount=D("4000"), channel="COUNTER", ref="R-1"
    )
    assert not Mushak63.objects.exists()  # part-paid: nothing yet
    inv.refresh_from_db()
    paid = invoices.record_counter_payment(actor=actor, invoice=inv, receipt_no="R-2")
    assert Mushak63.objects.filter(invoice=paid).count() == 1
    assert mushak.issue(paid).pk == Mushak63.objects.get().pk  # asking again changes nothing
    mushak.on_invoice_paid(paid)
    assert Mushak63.objects.count() == 1 and mushak.issue(paid).seq == 1
    fee = FeeType.objects.get(code="FITNESS")
    fee.vat_applicable = False
    fee.save()
    exempt = pay(actor, "FITNESS")
    assert exempt.vat_total == 0 and not Mushak63.objects.filter(invoice=exempt).exists()


def test_the_serial_is_taken_in_the_paid_transaction_so_a_rollback_gives_it_back(actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    with pytest.raises(RuntimeError), transaction.atomic():
        invoices.record_counter_payment(actor=actor, invoice=inv, receipt_no="R-1")
        assert Mushak63.objects.count() == 1  # inside the same transaction as the paid status
        raise RuntimeError("the payment is rolled back")
    inv.refresh_from_db()
    assert inv.status == "UNPAID" and not Mushak63.objects.exists()
    nxt = pay(actor, "FITNESS")  # the same payee again: its sequence gave the serial back
    assert Mushak63.objects.get(invoice=nxt).seq == 1  # nothing was skipped


@pytest.mark.django_db(transaction=True)
def test_parallel_payments_get_consecutive_serials_without_gaps_or_duplicates(django_user_model):
    call_command("seed_fees", verbosity=0)
    actor = django_user_model.objects.create_user(
        "p@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    ids = [
        invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("PLATE_PRINT", 1)]).pk
        for _ in range(8)
    ]
    errors: list[str] = []

    def go(pk):
        try:
            invoices.apply_payment_amount(
                actor=actor, invoice_id=pk, amount=Invoice.objects.get(pk=pk).total,
                channel="COUNTER", ref="R-x",
            )  # fmt: skip
        except Exception as exc:
            errors.append(repr(exc))
        finally:
            connection.close()

    threads = [threading.Thread(target=go, args=(pk,)) for pk in ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    seqs = sorted(Mushak63.objects.values_list("seq", flat=True))
    assert seqs == list(range(1, 9)) and Mushak63.objects.values("serial").distinct().count() == 8


def test_the_sequence_restarts_in_a_new_fiscal_year_and_not_before(actor):
    with time_machine.travel(datetime(2027, 6, 30, 12, 0, tzinfo=DHAKA), tick=False):
        a = pay(actor, "REG_2P")
    with time_machine.travel(datetime(2027, 6, 30, 23, 30, tzinfo=DHAKA), tick=False):
        b = pay(actor, "REG_2P")  # still 30 June in Dhaka
    with time_machine.travel(datetime(2027, 7, 1, 0, 30, tzinfo=DHAKA), tick=False):
        c = pay(actor, "REG_2P")  # 1 July Dhaka (still 30 June in UTC): a new year
    with time_machine.travel(datetime(2027, 7, 1, 9, 0, tzinfo=DHAKA), tick=False):
        d = pay(actor, "REG_2P")
    assert [serial_of(x) for x in (a, b, c, d)] == [
        mushak.format_serial("2026-27", 1),
        mushak.format_serial("2026-27", 2),
        mushak.format_serial("2027-28", 1),
        mushak.format_serial("2027-28", 2),
    ]


# ------------------------------------------------------------------ cancel


def test_cancelling_keeps_the_serial_and_the_sequence_unbroken(actor):
    a, b = pay(actor, "REG_2P"), pay(actor, "PLATE_PRINT")  # both DSCC: one sequence
    ma = Mushak63.objects.get(invoice=a)
    with pytest.raises(BusinessRuleError) as e:
        mushak.cancel(actor=actor, mushak=ma, reason="  ")
    assert e.value.code == "REASON_REQUIRED"
    done = mushak.cancel(actor=actor, mushak=ma, reason="Issued by mistake")
    assert done.status == MushakStatus.CANCELLED and done.cancel_reason == "Issued by mistake"
    assert done.cancelled_by == actor and done.cancelled_at
    assert Mushak63.objects.filter(pk=ma.pk).exists() and Mushak63.objects.count() == 2
    with pytest.raises(BusinessRuleError) as again:
        mushak.cancel(actor=actor, mushak=ma, reason="again")
    assert again.value.code == "MUSHAK_ALREADY_CANCELLED"
    c = pay(actor, "REG_4P")
    assert [m.seq for m in Mushak63.objects.order_by("seq")] == [1, 2, 3]  # no gap after a cancel
    assert serial_of(b) != serial_of(c)
    assert AuditLog.objects.filter(entity="finance.mushak63", action="CANCEL").count() == 1


# ------------------------------------------------------------------ settings and the PDF


def test_the_bin_is_a_setting_and_validated(actor):
    assert mushak.get_settings()["bin"] == ""
    assert (
        mushak.save_settings(actor=actor, data={"bin": "123-456-789 0101"})["bin"]
        == "1234567890101"
    )
    for bad in ("12345", "abcdefghij", "12345678901234"):
        with pytest.raises(BusinessRuleError) as e:
            mushak.save_settings(actor=actor, data={"bin": bad})
        assert e.value.code == "BIN_INVALID"
    assert mushak.save_settings(actor=actor, data={"bin": ""})["bin"] == ""  # pending again
    row = AuditLog.objects.filter(entity="finance.mushak_settings").latest("at")
    assert row.after["bin"] == "" and row.before["bin"] == "1234567890101"


def html_of(row):
    ctx = mushak._context(Mushak63.objects.get(pk=row.pk), mushak.get_settings())
    return ctx, render_to_string("pdf/mushak63.html", ctx)


def test_the_pdf_has_every_field_and_a_pending_watermark_until_the_bin_is_set(actor):
    inv = pay(actor, "REG_4P")
    row = Mushak63.objects.get(invoice=inv)
    ctx, html = html_of(row)
    assert "কর চালানপত্র — মূসক-৬.৩" in html and row.serial in html
    assert "ঢাকা দক্ষিণ সিটি কর্পোরেশন" in html and "নগর ভবন, ঢাকা-১০০০" in html
    assert inv.invoice_no in html and "মোট (মূসকসহ)" in html
    assert ctx["lines"][0]["base_bn"] == "৳ ১০,০০০.০০" and ctx["lines"][0]["vat_bn"] == "৳ ১,৫০০.০০"
    assert ctx["lines"][0]["rate_bn"] == "১৫%" and ctx["total_bn"] == "৳ ১১,৫০০.০০"
    assert ctx["words_bn"] == "এগারো হাজার পাঁচশত টাকা মাত্র"
    assert "বিআইএন অপেক্ষমাণ" in html and ctx["bin_pending"] is True  # the watermark
    assert "বাতিল" not in html and '<th class="num">কর</th>' not in html  # Tax hidden at 0
    mushak.save_settings(actor=actor, data={"bin": "000000000-0101"})
    done = mushak.generate_pdf(row, actor=actor)
    assert done.serial == row.serial and done.supplier_bin == "0000000000101" and done.pdf_id
    _, html2 = html_of(row)
    assert 'class="mark pending"' not in html2 and "০০০০০০০০০০১০১" in html2  # the watermark is gone


def test_a_cancelled_document_says_so_and_tax_shows_when_charged(actor):
    from apps.finance import tax_services

    tax_services.change_tax_setting(
        actor=actor, vat_rate="15", tax_mode="PERCENT", tax_value="15", vat_label_bn="ভ্যাট",
        vat_label_en="VAT", tax_label_bn="কর", tax_label_en="Tax", show_tax_when_zero=False,
        effective_from=timezone.localdate() + timedelta(days=1), gazette_ref="N", reason="t",
    )  # fmt: skip
    inv = pay(actor, issue_date=timezone.localdate() + timedelta(days=1))
    row = Mushak63.objects.get(invoice=inv)
    assert row.tax_amount == D("150.00") and row.total_amount == D("1300.00")
    mushak.cancel(actor=actor, mushak=row, reason="Wrong buyer")
    ctx, html = html_of(row)
    assert ctx["cancelled"] and "বাতিল" in html and "Wrong buyer" in html
    assert '<th class="num">কর</th>' in html


def test_issuing_and_regenerating_make_a_real_pdf_file(actor, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        inv = pay(actor)
    row = Mushak63.objects.get(invoice=inv)
    assert row.pdf_id and row.pdf.mime_type == "application/pdf" and row.pdf_generated_at
    first = row.pdf_id
    again = mushak.generate_pdf(row)
    assert again.pdf_id != first and again.serial == row.serial  # a new file, the same serial


# ------------------------------------------------------------------ register, summary, export


@pytest.fixture
def world(actor):
    """Three paid invoices in two zones, one cancelled, one at another time."""
    z1, z2 = make_zone("Z1", "ক", "KA"), make_zone("Z2", "খ", "KHA")
    a = pay(actor, "FITNESS")
    b = pay(actor, "RENEW_2P")
    c = pay(actor, "REG_4P")
    for inv, zone in ((a, z1), (b, z2), (c, z1)):
        Mushak63.objects.filter(invoice=inv).update(op_zone=zone)
    mushak.cancel(actor=actor, mushak=Mushak63.objects.get(invoice=c), reason="Duplicate")
    return {"z1": z1, "z2": z2, "a": a, "b": b, "c": c}


def staff(django_user_model, grant, *codes, zone=None):
    user = django_user_model.objects.create_user(
        f"u{django_user_model.objects.count()}@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    if zone is None:
        grant(user, *codes)
    else:
        grant(user, *codes, scope_type=ScopeType.OP_ZONE, scope_ids=[zone.pk])
    return user


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_the_register_is_scoped_by_zone_and_filtered(world, django_user_model, grant):
    allz = staff(django_user_model, grant, "finance.mushak_view")
    only2 = staff(django_user_model, grant, "finance.mushak_view", zone=world["z2"])
    nobody = staff(django_user_model, grant, "page.revenue")
    assert api(nobody).get(F + "mushak/").status_code == 403
    rows = api(allz).get(F + "mushak/").json()["results"]
    assert len(rows) == 3 and {r["status"] for r in rows} == {"ISSUED", "CANCELLED"}
    assert [r["invoice_no"] for r in api(only2).get(F + "mushak/").json()["results"]] == [
        world["b"].invoice_no
    ]
    q = lambda **p: {r["invoice_no"] for r in api(allz).get(F + "mushak/", p).json()["results"]}  # noqa: E731
    assert q(fee="FITNESS") == {world["a"].invoice_no}
    assert q(zone=str(world["z1"].pk)) == {world["a"].invoice_no, world["c"].invoice_no}
    assert q(status="CANCELLED") == {world["c"].invoice_no}
    assert q(search=serial_of(world["b"])) == {world["b"].invoice_no}
    assert q(date_from=(timezone.localdate() + timedelta(days=1)).isoformat()) == set()
    assert q(date_to=timezone.localdate().isoformat()) != set()
    assert api(allz).get(F + "mushak/", {"date_from": "nope"}).status_code in (400, 422)


def test_vat_summary_counts_quantities_and_has_no_refund_vat_without_a_refund(
    actor, django_user_model, grant
):
    pay(actor, "PLATE_PRINT", qty=3)
    user = staff(django_user_model, grant, "finance.mushak_view")
    s = api(user).get(F + "vat-summary/").json()
    assert s["base"] == f"{sum(i.subtotal for i in Invoice.objects.all()):.2f}"
    assert s["vat"] == f"{sum(i.vat_total for i in Invoice.objects.all()):.2f}"
    assert s["refund_vat"] == "0.00"  # X1.4: refunds are wired (test_x14_refund_vat.py)


def test_the_vat_summary_matches_the_invoices_and_counts_cancelled_apart(
    world, django_user_model, grant
):
    user = staff(django_user_model, grant, "finance.mushak_view")
    s = api(user).get(F + "vat-summary/").json()
    live = [world["a"], world["b"]]  # the third is cancelled
    assert s["documents"] == 2
    assert s["base"] == f"{sum(i.subtotal for i in live):.2f}" == "5000.00"
    assert s["vat"] == f"{sum(i.vat_total for i in live):.2f}" == "750.00"
    assert s["total"] == f"{sum(i.total for i in live):.2f}" == "5750.00"
    assert s["tax"] == "0.00" and s["refund_vat"] == "0.00" and s["net_vat"] == "750.00"
    assert (s["cancelled_documents"], s["cancelled_vat"]) == (1, "1500.00")
    assert len(s["periods"]) == 1 and s["periods"][0]["vat"] == "750.00"
    assert {r["code"]: r["vat"] for r in s["by_fee"]} == {"FITNESS": "150.00", "RENEW_2P": "600.00"}
    fy = api(user).get(F + "vat-summary/", {"group": "fy"}).json()
    assert fy["periods"][0]["period"] == mushak.fiscal_year(timezone.localdate())
    zone = staff(django_user_model, grant, "finance.mushak_view", zone=world["z2"])
    assert api(zone).get(F + "vat-summary/").json()["vat"] == "600.00"  # only its own zone


def test_csv_and_excel_exports_carry_the_register_and_guard_formulas(
    world, django_user_model, grant, actor
):
    from openpyxl import load_workbook

    user = staff(django_user_model, grant, "finance.mushak_view")
    got = api(user).get(F + "mushak/export/")
    assert got.status_code == 200 and got["Content-Type"].startswith("text/csv")
    text = got.content.decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0].startswith("serial,issued_at,status,invoice_no") and len(lines) == 4
    assert serial_of(world["a"]) in text and "Duplicate" in text
    wb = load_workbook(io.BytesIO(api(user).get(F + "mushak/export/", {"as": "xlsx"}).content))
    assert wb.active.max_row == 4 and wb.active["A1"].value == "serial"
    assert mushak._safe("=1+1") == "'=1+1" and mushak._safe("ok") == "ok"
    assert mushak._safe("\tcmd") == "'\tcmd" and mushak._safe("\r=1") == "'\r=1"
    assert AuditLog.objects.filter(entity="finance.mushak63", action="EXPORT").count() >= 2


# ------------------------------------------------------------------ API


def test_cancel_and_regenerate_need_the_cancel_permission(world, django_user_model, grant):
    viewer = staff(django_user_model, grant, "finance.mushak_view")
    officer = staff(django_user_model, grant, "finance.mushak_view", "finance.mushak_cancel")
    target = Mushak63.objects.get(invoice=world["a"])
    url = f"{F}mushak/{target.pk}/"
    assert api(viewer).post(url + "cancel/", {"reason": "x"}, format="json").status_code == 403
    assert api(officer).post(url + "cancel/", {}, format="json").status_code == 400
    done = api(officer).post(url + "cancel/", {"reason": "Wrong amount"}, format="json")
    assert done.status_code == 200 and done.json()["status"] == "CANCELLED"
    again = api(officer).post(url + "cancel/", {"reason": "twice"}, format="json")
    assert again.status_code == 422 and again.json()["code"] == "MUSHAK_ALREADY_CANCELLED"
    other = Mushak63.objects.get(invoice=world["b"])
    assert api(viewer).post(f"{F}mushak/{other.pk}/regenerate/").status_code == 403
    ok = api(officer).post(f"{F}mushak/{other.pk}/regenerate/")
    assert ok.status_code == 200 and ok.json()["has_pdf"] is True
    zone_a = staff(
        django_user_model, grant, "finance.mushak_view", "finance.mushak_cancel", zone=world["z1"]
    )
    assert (
        api(zone_a)
        .post(f"{F}mushak/{other.pk}/cancel/", {"reason": "x"}, format="json")
        .status_code
        == 404
    )
    link = api(viewer).get(f"{F}mushak/{other.pk}/pdf/").json()
    assert link["url"].startswith("https://files.test/") and link["serial"] == other.serial


def test_the_pdf_link_remakes_the_document_when_the_bin_changed(
    world, django_user_model, grant, actor
):
    viewer = staff(django_user_model, grant, "finance.mushak_view")
    row = Mushak63.objects.get(invoice=world["b"])
    first = api(viewer).get(f"{F}mushak/{row.pk}/pdf/").json()
    row.refresh_from_db()
    assert row.supplier_bin == "" and first["url"]
    mushak.save_settings(actor=actor, data={"bin": "123456789"})
    api(viewer).get(f"{F}mushak/{row.pk}/pdf/")
    row.refresh_from_db()
    assert row.supplier_bin == "123456789"


def test_the_bin_settings_endpoint(django_user_model, grant):
    viewer = staff(django_user_model, grant, "finance.mushak_view")
    admin = staff(django_user_model, grant, "finance.tax_manage", "finance.mushak_view")
    got = api(viewer).get(F + "mushak-settings/").json()
    assert got["bin"] == "" and got["bin_pending"] is True
    assert (
        api(viewer).put(F + "mushak-settings/", {"bin": "123456789"}, format="json").status_code
        == 403
    )
    done = api(admin).put(F + "mushak-settings/", {"bin": "123456789-0101"}, format="json")
    assert done.status_code == 200 and done.json()["bin_pending"] is False
    bad = api(admin).put(F + "mushak-settings/", {"bin": "12"}, format="json")
    assert bad.status_code == 422 and bad.json()["code"] == "BIN_INVALID"


def test_the_default_roles_that_may_see_and_cancel():
    from apps.iam.registry import DEFAULT_ROLES

    view = {r.code for r in DEFAULT_ROLES if "finance.mushak_view" in r.permissions}
    cancel = {r.code for r in DEFAULT_ROLES if "finance.mushak_cancel" in r.permissions}
    assert view == {"super_admin", "dscc_admin", "finance_officer", "cro", "auditor"}
    assert cancel == {"super_admin", "dscc_admin", "finance_officer", "cro"}


def test_a_citizen_downloads_only_their_own_valid_mushak(django_user_model, actor):
    from apps.person.tests.factories import make_person

    owner = make_person(actor)
    me = django_user_model.objects.create_user(
        "c@example.com", None, user_type="CITIZEN", person=owner
    )
    other = django_user_model.objects.create_user("o@example.com", None, user_type="CITIZEN")
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)], payer_person=owner
    )
    url = f"/api/v1/citizen/invoices/{inv.pk}/mushak/"
    assert api(me).get(url).status_code == 404  # not paid: no Mushak-6.3 yet
    invoices.record_counter_payment(actor=actor, invoice=inv, receipt_no="R-1")
    got = api(me).get(url)
    assert got.status_code == 200 and got.json()["url"].startswith("https://files.test/")
    listed = api(me).get("/api/v1/citizen/invoices/").json()["results"][0]
    assert listed["mushak_serial"] == serial_of(inv)
    assert api(other).get(url).status_code == 404
    mushak.cancel(actor=actor, mushak=Mushak63.objects.get(invoice=inv), reason="x")
    assert api(me).get(url).status_code == 404  # a cancelled one is not offered
    assert api(me).get("/api/v1/citizen/invoices/").json()["results"][0]["mushak_serial"] is None


def test_the_dev_helper_pays_the_last_invoice_and_refuses_outside_dev(actor):
    out = io.StringIO()
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("PLATE_PRINT", 1)])
    with pytest.raises(Exception, match="dev only"):
        call_command("test_pay_invoice", "--last", stdout=out)
    with override_settings(DEBUG=True, PAYMENT_MODE="mock"):
        call_command("test_pay_invoice", "--last", stdout=out)
        text = out.getvalue()
        with pytest.raises(Exception, match="No unpaid invoice"):
            call_command("test_pay_invoice", "--last", stdout=out)
    inv.refresh_from_db()
    assert inv.status == "PAID" and serial_of(inv) in text and "BIN PENDING" in text


def test_each_payee_has_its_own_serial_sequence_and_supplier(actor):
    """W3.1: DSCC and the treasury number their Mushaks separately; the treasury's serial carries
    its code so the two never collide, and the supplier printed is the payee."""
    fy = mushak.fiscal_year(timezone.localdate())
    d1, t1 = pay(actor, "REG_2P"), pay(actor, "FITNESS")
    d2, t2 = pay(actor, "REG_4P"), pay(actor, "FITNESS")
    rows = {x.pk: Mushak63.objects.get(invoice=x) for x in (d1, t1, d2, t2)}
    assert [(rows[x.pk].payee.code, rows[x.pk].seq) for x in (d1, t1, d2, t2)] == [
        ("DSCC", 1),
        ("GOB_TREASURY", 1),
        ("DSCC", 2),
        ("GOB_TREASURY", 2),
    ]
    assert serial_of(d1) == mushak.format_serial(fy, 1)
    assert serial_of(t1) == mushak.format_serial(fy, 1, "GOB_TREASURY") != serial_of(d1)
    assert "GOB_TREASURY" in serial_of(t1) and "GOB_TREASURY" not in serial_of(d1)
    supplier = mushak.supplier_for(rows[t1.pk].payee)
    assert supplier["supplier_name_en"] == "Government of Bangladesh treasury"
    assert (
        mushak.supplier_for(rows[d1.pk].payee)["supplier_name_en"] == "Dhaka South City Corporation"
    )


def test_x21_the_mushak_pdf_prints_the_buyers_nid_in_full(actor, object_store):
    """X2.1 (ADR-X01): text extracted from the Mushak-6.3 PDF has the full NID and no dots."""
    from pypdf import PdfReader

    from apps.person.tests.factories import make_person

    payer = make_person(actor, nid="19876543210987654")
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("REG_4P", 1)])
    Invoice.objects.filter(pk=inv.pk).update(payer_person=payer)
    inv.refresh_from_db()
    invoices.record_counter_payment(actor=actor, invoice=inv, receipt_no="R-1")
    row = mushak.generate_pdf(Mushak63.objects.get(invoice=inv), actor=actor)
    pdf = object_store[row.pdf.object_key]
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert "19876543210987654" in text.replace(" ", "") and "•" not in text
