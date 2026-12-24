"""Invoice PDF (bilingual A4, total in words, QR to the citizen's pay page)."""

from decimal import Decimal
from typing import Any

import segno

from apps.compliance.documents import date_bn, date_en
from apps.core import links, pdf, pii
from apps.core.i18n import bn_digits
from apps.core.models import File

from . import tax
from .models import Invoice
from .words import amount_in_words_bn, amount_in_words_en

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def _group(n: int) -> str:
    """Lakh/crore grouping (1,25,000)."""
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts: list[str] = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join([*parts, tail])


def money_en(amount: Decimal) -> str:
    whole, paise = divmod(int(Decimal(amount) * 100), 100)
    return f"৳ {_group(whole)}.{paise:02d}".translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))


def money_bn(amount: Decimal) -> str:
    return money_en(amount).translate(BN_DIGITS)


def pay_url(invoice: Invoice) -> str:
    return f"{links.citizen_base()}/citizen/dues"


def _qr(invoice: Invoice) -> str:
    uri: str = segno.make(pay_url(invoice), error="m").svg_data_uri(
        scale=3, border=1, dark="#000000", light="#ffffff", xmldecl=False
    )
    return uri


def _summary(invoice: Invoice) -> dict[str, Any]:
    """Base, VAT, Tax (hidden when zero unless the setting says to print it) and the total payable,
    with the rates the invoice was issued with (R4.1)."""
    info = tax.invoice_summary(invoice)
    rate_bn = info["vat_rate"].rstrip("0").rstrip(".").translate(BN_DIGITS)
    rate_en = info["vat_rate"].rstrip("0").rstrip(".")
    if info["tax_mode"] == "PERCENT":
        tax_rate_bn = info["tax_rate"].rstrip("0").rstrip(".").translate(BN_DIGITS) + "%"
        tax_rate_en = info["tax_rate"].rstrip("0").rstrip(".") + "%"
    else:
        tax_rate_bn = tax_rate_en = ""
    return {
        "base_bn": money_bn(invoice.subtotal),
        "base_en": money_en(invoice.subtotal),
        "vat_bn": money_bn(invoice.vat_total),
        "vat_en": money_en(invoice.vat_total),
        "vat_label_bn": f"{info['vat_label_bn'] or 'ভ্যাট'} ({rate_bn}%)",
        "vat_label_en": f"{info['vat_label_en'] or 'VAT'} ({rate_en}%)",
        "penalty_bn": money_bn(invoice.penalty) if invoice.penalty else "",
        "penalty_en": money_en(invoice.penalty) if invoice.penalty else "",
        "discount_bn": money_bn(invoice.discount) if invoice.discount else "",
        "discount_en": money_en(invoice.discount) if invoice.discount else "",
        "show_tax": info["show_tax"],
        "tax_bn": money_bn(invoice.tax_total),
        "tax_en": money_en(invoice.tax_total),
        "tax_label_bn": " ".join(x for x in (info["tax_label_bn"] or "কর", tax_rate_bn) if x),
        "tax_label_en": " ".join(x for x in (info["tax_label_en"] or "Tax", tax_rate_en) if x),
    }


def render_invoice(invoice: Invoice, *, actor: Any) -> File:
    payer = invoice.payer_person
    reg = invoice.registration
    app = invoice.application
    context = {
        "invoice_no": invoice.invoice_no,
        "payee_bn": invoice.payee.name_bn,
        "payee_en": invoice.payee.name_en,
        "status": invoice.status,
        "issue_bn": date_bn(invoice.issue_date),
        "issue_en": date_en(invoice.issue_date),
        "due_bn": date_bn(invoice.due_date),
        "due_en": date_en(invoice.due_date),
        "payer_bn": payer.name_bn if payer else "",
        "payer_en": payer.name_en if payer else "",
        "nid": pii.plain_nid(payer) if payer else "",
        "subject_ref": (reg.registration_no if reg else (app.application_no if app else "")),
        "lines": [
            {
                "bn": line.description_bn,
                "en": line.description_en,
                "qty": bn_digits(line.quantity),
                "unit_bn": money_bn(line.unit_amount),
                "unit_en": money_en(line.unit_amount),
                "total_bn": money_bn(line.base_amount),
                "total_en": money_en(line.base_amount),
            }
            for line in invoice.lines.all()
        ],
        "summary": _summary(invoice),
        "penalty": invoice.penalty,
        "discount": invoice.discount,
        "total_bn": money_bn(invoice.total),
        "total_en": money_en(invoice.total),
        "words_bn": amount_in_words_bn(invoice.total),
        "words_en": amount_in_words_en(invoice.total),
        "qr_svg": _qr(invoice),
    }
    return pdf.render(
        "pdf/invoice.html",
        context,
        actor=actor,
        name=f"{invoice.invoice_no}.pdf",
        app="finance",
    )
