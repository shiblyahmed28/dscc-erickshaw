"""Invoice PDF (bilingual A4, total in words, QR to the citizen's pay page)."""

from decimal import Decimal
from typing import Any

import segno
from django.conf import settings

from apps.compliance.documents import date_bn, date_en
from apps.core import pdf
from apps.core.models import File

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
    return f"{str(settings.PUBLIC_BASE_URL).rstrip('/')}/citizen/dues"


def _qr(invoice: Invoice) -> str:
    uri: str = segno.make(pay_url(invoice), error="m").svg_data_uri(
        scale=3, border=1, dark="#000000", light="#ffffff", xmldecl=False
    )
    return uri


def render_invoice(invoice: Invoice, *, actor: Any) -> File:
    payer = invoice.payer_person
    reg = invoice.registration
    app = invoice.application
    context = {
        "invoice_no": invoice.invoice_no,
        "status": invoice.status,
        "issue_bn": date_bn(invoice.issue_date),
        "issue_en": date_en(invoice.issue_date),
        "due_bn": date_bn(invoice.due_date),
        "due_en": date_en(invoice.due_date),
        "payer_bn": payer.name_bn if payer else "",
        "payer_en": payer.name_en if payer else "",
        "nid_masked": f"••••{payer.nid_last4}" if payer and payer.nid_last4 else "",
        "subject_ref": (reg.registration_no if reg else (app.application_no if app else "")),
        "lines": [
            {
                "bn": line.description_bn,
                "en": line.description_en,
                "qty": line.quantity,
                "unit_bn": money_bn(line.unit_amount),
                "unit_en": money_en(line.unit_amount),
                "total_bn": money_bn(line.line_total),
                "total_en": money_en(line.line_total),
            }
            for line in invoice.lines.all()
        ],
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
