# ruff: noqa: RUF001
"""P4.1: invoices from the fee table, totals, words, payment states, PDF."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.finance.documents import money_bn, money_en, render_invoice
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import FeeType, Invoice
from apps.finance.words import amount_in_words_bn, amount_in_words_en

pytestmark = pytest.mark.django_db
D = date.fromisoformat


@pytest.fixture
def seeded():
    call_command("seed_fees", verbosity=0)


@pytest.fixture
def actor(django_user_model):
    from apps.iam.testing import give_counter_rights

    return give_counter_rights(
        django_user_model.objects.create_user("fin@dscc.local", "pw-12345-test", user_type="STAFF")
    )


@pytest.mark.parametrize(
    ("amount", "en", "bn"),
    [
        ("0", "Zero taka only", "শূন্য টাকা মাত্র"),
        ("1", "One taka only", "এক টাকা মাত্র"),
        ("10100", "Ten thousand one hundred taka only", "দশ হাজার একশত টাকা মাত্র"),
        ("100000", "One lakh taka only", "এক লক্ষ টাকা মাত্র"),
        ("1250000", "Twelve lakh fifty thousand taka only", "বারো লক্ষ পঞ্চাশ হাজার টাকা মাত্র"),
        ("10000000", "One crore taka only", "এক কোটি টাকা মাত্র"),
        (
            "123456789",
            "Twelve crore thirty-four lakh fifty-six thousand seven hundred eighty-nine taka only",
            "বারো কোটি চৌত্রিশ লক্ষ ছাপ্পান্ন হাজার সাতশত ঊননব্বই টাকা মাত্র",
        ),
        ("5000.50", "Five thousand taka and fifty paisa only", "পাঁচ হাজার টাকা পঞ্চাশ পয়সা মাত্র"),
        ("99.99", "Ninety-nine taka and ninety-nine paisa only", "নিরানব্বই টাকা নিরানব্বই পয়সা মাত্র"),
    ],
)
def test_amount_in_words(amount, en, bn):
    assert amount_in_words_en(Decimal(amount)) == en
    assert amount_in_words_bn(Decimal(amount)) == bn


def test_money_uses_lakh_grouping_and_bangla_digits():
    assert money_en(Decimal("10100")) == "৳ 10,100.00"
    assert money_en(Decimal("1250000")) == "৳ 12,50,000.00"
    assert money_bn(Decimal("10100")) == "৳ ১০,১০০.০০"


def test_invoice_lines_come_from_the_fee_table_and_total_adds_up(seeded, actor):
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.APPLICATION, lines=[("FORM", 1), ("REG_4P", 1)]
    )
    assert inv.invoice_no.startswith(f"INV-{date.today().year}-")
    # R4.1/W3.1: a line carries 15 % VAT on top unless its fee is VAT-free (the form fee is);
    # Tax is 0 by default and so is not charged
    assert [
        (line.code, line.unit_amount, line.vat_amount, line.line_total) for line in inv.lines.all()
    ] == [
        ("FORM", Decimal("100.00"), Decimal("0.00"), Decimal("100.00")),
        ("REG_4P", Decimal("10000.00"), Decimal("1500.00"), Decimal("11500.00")),
    ]
    assert inv.subtotal == Decimal("10100.00") and inv.vat_total == Decimal("1500.00")
    assert inv.tax_total == 0 and inv.total == Decimal("11600.00")
    assert inv.status == InvoiceStatus.UNPAID
    assert inv.due_date > inv.issue_date


def test_a_later_fee_change_does_not_alter_an_issued_invoice(seeded, actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)])
    fee = FeeType.objects.get(code="FITNESS")
    fee.amount = Decimal("2500.00")
    fee.save()
    inv.refresh_from_db()
    assert inv.total == Decimal("1150.00")  # 1,000 + 15 % VAT, as issued
    assert inv.lines.get().unit_amount == Decimal("1000.00")


def test_an_inactive_fee_cannot_be_invoiced_and_nothing_is_created(seeded, actor):
    with pytest.raises(BusinessRuleError) as exc:
        invoices.create_invoice(actor=actor, kind=InvoiceKind.REQUEST, lines=[("DUP_PLATE", 1)])
    assert exc.value.code == "FEE_NOT_CONFIGURED" and Invoice.objects.count() == 0
    assert invoices.billable("FORM") and not invoices.billable("DUP_PLATE")
    with pytest.raises(BusinessRuleError):
        invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[])


def test_the_database_refuses_an_invoice_whose_total_does_not_add_up(seeded, actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)])
    with pytest.raises(IntegrityError), transaction.atomic():
        Invoice.objects.filter(pk=inv.pk).update(total=Decimal("1.00"))


def test_numbers_are_consecutive(seeded, actor):
    a = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)])
    b = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)])
    assert int(b.invoice_no[-6:]) == int(a.invoice_no[-6:]) + 1


def test_mock_pay_settles_once_and_refuses_when_switched_off(seeded, actor, settings):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)])
    settings.PAYMENT_MODE = "live"
    with pytest.raises(BusinessRuleError) as off:
        invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    assert off.value.code == "MOCK_PAY_OFF"
    settings.PAYMENT_MODE = "mock"
    paid = invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    assert paid.status == InvoiceStatus.PAID and paid.paid_total == Decimal("100.00")
    assert paid.paid_channel == "MOCK" and paid.paid_ref.startswith("PAY-")
    pay = paid.payments.get()  # P4.2: every settlement has a payment row and a receipt
    assert pay.channel == "MOCK" and pay.status == "SUCCESS" and pay.payment_no == paid.paid_ref
    assert pay.receipt.receipt_no.startswith("RCP-")
    with pytest.raises(BusinessRuleError) as again:
        invoices.mock_pay(actor=actor, invoice_id=inv.pk)
    assert again.value.code == "INVOICE_ALREADY_PAID"


def test_partial_then_full_payment_and_counter_receipt(seeded, actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("REG_4P", 1)])
    part = invoices.apply_payment_amount(
        actor=actor, invoice_id=inv.pk, amount=Decimal("4000"), channel="COUNTER", ref="R-1"
    )
    assert part.status == InvoiceStatus.PARTIAL and part.balance == Decimal("7500.00")  # 11,500
    full = invoices.record_counter_payment(actor=actor, invoice=part, receipt_no=" R-2 ")
    assert full.status == InvoiceStatus.PAID and full.paid_ref.startswith("PAY-")
    assert full.payments.get().reference == "R-2"  # the paper receipt number is kept (P4.2)
    with pytest.raises(BusinessRuleError):
        invoices.record_counter_payment(actor=actor, invoice=full, receipt_no="")


def test_cancel_needs_a_reason_and_an_unpaid_invoice(seeded, actor):
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)])
    with pytest.raises(BusinessRuleError):
        invoices.cancel_invoice(actor=actor, invoice=inv, reason=" ")
    done = invoices.cancel_invoice(actor=actor, invoice=inv, reason="withdrawn")
    assert done.status == InvoiceStatus.CANCELLED
    with pytest.raises(BusinessRuleError):
        invoices.cancel_invoice(actor=actor, invoice=done, reason="again")
    with pytest.raises(BusinessRuleError):
        invoices.mock_pay(actor=actor, invoice_id=done.pk)


def test_invoice_pdf_has_the_total_in_words(seeded, actor, monkeypatch):
    from apps.core import pdf as pdf_module

    seen = {}
    real = pdf_module.render_bytes

    def spy(template, context):
        seen.update(context)
        return real(template, context)

    monkeypatch.setattr(pdf_module, "render_bytes", spy)
    inv = invoices.create_invoice(
        actor=actor, kind=InvoiceKind.APPLICATION, lines=[("FORM", 1), ("REG_4P", 1)]
    )
    file = render_invoice(inv, actor=actor)
    assert file.pk and seen["words_bn"] == "এগারো হাজার ছয়শত টাকা মাত্র"
    assert seen["total_bn"] == "৳ ১১,৬০০.০০" and seen["words_en"].startswith(
        "Eleven thousand six hundred"
    )
    assert seen["summary"]["base_bn"] == "৳ ১০,১০০.০০" and seen["summary"]["vat_bn"] == "৳ ১,৫০০.০০"
    assert seen["summary"]["show_tax"] is False  # Tax is 0: the row is hidden


def test_x21_the_invoice_pdf_prints_the_payers_nid_in_full(seeded, actor, monkeypatch):
    """X2.1 (ADR-X01): text extracted from the invoice PDF has the full NID and no dots."""
    import io

    from pypdf import PdfReader

    from apps.core import pdf as pdf_module
    from apps.person.tests.factories import make_person

    made = {}
    real = pdf_module.render_bytes

    def keep(template, context):
        made["bytes"] = real(template, context)
        return made["bytes"]

    monkeypatch.setattr(pdf_module, "render_bytes", keep)
    payer = make_person(actor, nid="19876543210987654")
    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("FORM", 1)])
    Invoice.objects.filter(pk=inv.pk).update(payer_person=payer)
    inv.refresh_from_db()
    render_invoice(inv, actor=actor)
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(made["bytes"])).pages)
    assert "19876543210987654" in text.replace(" ", "") and "•" not in text
