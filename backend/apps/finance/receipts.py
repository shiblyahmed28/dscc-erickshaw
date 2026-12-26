"""Payment receipts (P4.2): ``RCP-YYYY-NNNNNN``, a bilingual PDF with the payer, invoice, lines,
amount with words, channel, transaction id, time and a QR to a public verify page that shows only
a short summary. The receipt is made in the transaction that marks the payment SUCCESS (the number
sequence has no gaps); the PDF is rendered right after, and a failure there never blocks the
payment (the PDF is made again on request)."""

import logging
from typing import Any

import segno
from django.db import transaction
from django.utils import timezone

from apps.compliance.documents import date_bn, date_en
from apps.core import links, numbering, pdf, pii
from apps.core.i18n import bn_digits
from apps.core.models import File
from apps.fleet import qr as fleet_qr

from . import documents as inv_docs
from . import mushak
from .models import Payment, Receipt
from .words import amount_in_words_bn, amount_in_words_en

logger = logging.getLogger(__name__)

CHANNEL_LABELS = {
    "BKASH": ("বিকাশ", "bKash"),
    "NAGAD": ("নগদ", "Nagad"),
    "ROCKET": ("রকেট", "Rocket"),
    "SSLCOMMERZ": ("এসএসএলকমার্জ", "SSLCommerz"),
    "BANK": ("ব্যাংক জমা", "Bank deposit"),
    "COUNTER": ("কাউন্টার (নগদ)", "Counter (cash)"),
    "MOCK": ("পরীক্ষামূলক", "Test payment"),
    # W3.1: the buttons of the payment page
    "EKPAY": ("ইকপে", "EkPay"),
    "JANATA": ("জনতা ব্যাংক", "Janata Bank"),
    "DHAKA_BANK": ("ঢাকা ব্যাংক", "Dhaka Bank"),
    "BRAC": ("ব্র্যাক ব্যাংক", "BRAC Bank"),
    "MTB": ("মিউচুয়াল ট্রাস্ট ব্যাংক", "Mutual Trust Bank"),
    "COMMUNITY": ("কমিউনিটি ব্যাংক", "Community Bank"),
    "SHIMANTO": ("সীমান্ত ব্যাংক", "Shimanto Bank"),
    "DBBL_NEXUS": ("ডিবিবিএল নেক্সাস ও কার্ড", "DBBL Nexus and Card"),
    "PAY_ORDER": ("পে অর্ডার", "Pay order"),
}


def verify_url(token: str) -> str:
    """The link the receipt's QR opens: the citizen portal's public receipt page.

    The citizen SPA is mounted under ``/citizen`` (frontend/src/apps/citizen/main.tsx), so the
    bare ``/receipt/<token>`` 404s at nginx. The link goes through ``links.citizen_base()`` like
    every other citizen link (iam/otp.py, finance/documents.py, notify/catalogue.py) — ADR-X73.
    """
    return f"{links.citizen_base()}/citizen/receipt/{token}"


def issue(payment: Payment, *, actor: Any) -> Receipt:
    """The receipt of a SUCCESS payment (the existing one if there is one). Call inside the
    transaction that marked it SUCCESS; the PDF follows on commit."""
    existing = Receipt.objects.filter(payment=payment).first()
    if existing is not None:
        return existing
    now = timezone.now()
    receipt = Receipt(
        payment=payment,
        receipt_no=numbering.receipt_no(timezone.localdate(now).year),
        token=fleet_qr.new_token(),
        issued_at=now,
    )
    receipt.stamp(actor)
    receipt.save()
    transaction.on_commit(lambda: _render_after_commit(receipt.pk))
    return receipt


def _render_after_commit(receipt_id: Any) -> None:
    try:
        render_pdf(Receipt.objects.select_related("payment__invoice").get(pk=receipt_id))
    except Exception:
        logger.exception("receipt PDF failed for %s; it will be made on request", receipt_id)


def _qr(token: str) -> str:
    uri: str = segno.make(verify_url(token), error="m").svg_data_uri(
        scale=3, border=1, dark="#000000", light="#ffffff", xmldecl=False
    )
    return uri


def render_pdf(receipt: Receipt, *, actor: Any = None) -> File:
    payment = receipt.payment
    invoice = payment.invoice
    payer = invoice.payer_person
    label_bn, label_en = CHANNEL_LABELS.get(payment.channel, (payment.channel, payment.channel))
    paid = payment.paid_at or receipt.issued_at
    application = invoice.application
    # a form bought at the counter has no person yet: the buyer is the basic details (W5.2)
    basic = ((application.form_data or {}).get("basic") or {}) if application else {}
    context = {
        "application_no": application.application_no if application else "",
        "receipt_no": receipt.receipt_no,
        "reversed": payment.status == "REVERSED",
        "payer_bn": payer.name_bn if payer else basic.get("name_bn", ""),
        "payer_en": payer.name_en if payer else basic.get("name_en", ""),
        "nid": pii.plain_nid(payer) if payer else "",
        "invoice_no": invoice.invoice_no,
        "payee_bn": invoice.payee.name_bn,
        "payee_en": invoice.payee.name_en,
        "payee_bin": mushak.supplier_for(invoice.payee)["bin"],
        "payment_no": payment.payment_no,
        "channel_bn": label_bn,
        "channel_en": label_en,
        "txn": payment.gateway_txn_id or payment.reference or "—",
        "paid_bn": date_bn(timezone.localtime(paid).date()),
        "paid_en": date_en(timezone.localtime(paid).date()),
        "paid_time": bn_digits(timezone.localtime(paid).strftime("%H:%M")),
        "lines": [
            {
                "bn": line.description_bn,
                "en": line.description_en,
                "total_bn": inv_docs.money_bn(line.base_amount),
                "total_en": inv_docs.money_en(line.base_amount),
            }
            for line in invoice.lines.all()
        ],
        "summary": inv_docs._summary(invoice),
        "amount_bn": inv_docs.money_bn(payment.amount),
        "amount_en": inv_docs.money_en(payment.amount),
        "words_bn": amount_in_words_bn(payment.amount),
        "words_en": amount_in_words_en(payment.amount),
        "qr_svg": _qr(receipt.token),
        "mushak": getattr(invoice, "mushak", None) and invoice.mushak.serial,
    }
    file = pdf.render(
        "pdf/receipt.html", context, actor=actor, name=f"{receipt.receipt_no}.pdf", app="finance"
    )
    receipt.file = file
    receipt.save(update_fields=["file", "updated_at"])
    return file


def ensure_pdf(receipt: Receipt, *, actor: Any = None) -> File:
    """The receipt PDF, made now when it is missing (or when the payment was reversed since)."""
    if receipt.file is not None and receipt.payment.status != "REVERSED":
        return receipt.file
    return render_pdf(receipt, actor=actor)


def public_summary(token: str) -> dict[str, Any] | None:
    """What the public verify page shows: number, date, amount, channel, state and the payer's
    name in full (ADR-X12: no masking). It never adds a NID, mobile number, address or transaction
    id, which the page never showed."""
    receipt = (
        Receipt.objects.select_related("payment__invoice__payer_person").filter(token=token).first()
    )
    if receipt is None:
        return None
    payment = receipt.payment
    payer = payment.invoice.payer_person
    return {
        "receipt_no": receipt.receipt_no,
        "issued_on": timezone.localtime(receipt.issued_at).date().isoformat(),
        "amount": f"{payment.amount:.2f}",
        "currency": payment.currency,
        "channel": payment.channel,
        "payee": payment.invoice.payee.code,
        "invoice_no": payment.invoice.invoice_no,
        "status": "REVERSED" if payment.status == "REVERSED" else "VALID",
        "payer_name_bn": payer.name_bn if payer else "",
        "payer_name_en": payer.name_en if payer else "",
    }
