"""``/citizen/my-payments/`` (M3.3): what the mobile app's Payments tab and pay screen show.

The web builds these from several calls and its own words; here every word, amount and "may it be
paid" comes with the answer. Paying is the web's ``/citizen/invoices/{id}/pay/``."""

from decimal import Decimal
from typing import Any

from django.conf import settings
from django.utils import timezone

from apps.core import city
from apps.core.i18n import bn_digits
from apps.enforcement import selectors as case_selectors
from apps.enforcement.enums import CaseStatus
from apps.finance import channels
from apps.finance import selectors as finance_selectors
from apps.finance.enums import (
    OPEN_INVOICE_STATUSES,
    OPEN_PAYMENT_STATUSES,
    PaymentStatus,
)
from apps.finance.models import Invoice, Payment
from apps.finance.payment_views import payment_queryset
from apps.finance.receipts import CHANNEL_LABELS
from apps.notify import labels

LIMIT = 100

Words = tuple[str, str]
_PAYMENT_STATUS: dict[str, tuple[str, str, str]] = {
    PaymentStatus.INITIATED: ("শুরু হয়েছে", "Started", "amber"),
    PaymentStatus.PENDING: ("অপেক্ষমাণ", "Waiting", "amber"),
    PaymentStatus.SUCCESS: ("পরিশোধিত", "Paid", "green"),
    PaymentStatus.FAILED: ("ব্যর্থ", "Failed", "red"),
    PaymentStatus.CANCELLED: ("বাতিল", "Cancelled", "grey"),
    PaymentStatus.REVERSED: ("প্রত্যাহারকৃত", "Reversed", "grey"),
}
_WAITING: tuple[Words, Words] = (
    ("নিশ্চিতকরণের অপেক্ষা", "Waiting for confirmation"),
    (
        "প্রদানকারী এখনও নিশ্চিত করেনি। আবার পরিশোধ করবেন না; কয়েক মিনিট লাগতে পারে।",
        "The provider has not confirmed the payment yet. Do not pay again; it can take a few "
        "minutes.",
    ),
)
_OUTCOME: dict[str, tuple[Words, Words]] = {
    PaymentStatus.INITIATED: _WAITING,
    PaymentStatus.PENDING: _WAITING,
    PaymentStatus.SUCCESS: (
        ("পরিশোধ পাওয়া গেছে", "Payment received"),
        ("ধন্যবাদ। রসিদ প্রস্তুত।", "Thank you. The receipt is ready."),
    ),
    PaymentStatus.FAILED: (
        ("পরিশোধ সম্পন্ন হয়নি", "Payment not completed"),
        (
            "পরিশোধ ব্যর্থ হয়েছে। টাকা কেটে থাকলে পরিশোধ নম্বর নিয়ে {city_short_bn}-এর সাথে যোগাযোগ করুন।",
            "The payment failed. If money was deducted, contact {city_short_en} with the payment "
            "number.",
        ),
    ),
    PaymentStatus.CANCELLED: (
        ("পরিশোধ বাতিল", "Payment cancelled"),
        ("আপনি পরিশোধ বাতিল করেছেন। কোনো টাকা কাটা হয়নি।", "You cancelled. Nothing was charged."),
    ),
    PaymentStatus.REVERSED: (
        ("পরিশোধ প্রত্যাহার", "Payment reversed"),
        (
            "{city_short_bn} এই পরিশোধ প্রত্যাহার করেছে।",
            "This payment was reversed by {city_short_en}.",
        ),
    ),
}
_CASE_STATUS: dict[str, tuple[str, str, str]] = {
    CaseStatus.FILED: ("দায়ের করা", "Filed", "amber"),
    CaseStatus.SETTLED: ("নিষ্পত্তি হয়েছে", "Settled", "green"),
    CaseStatus.FORWARDED_TO_COURT: ("আদালতে পাঠানো", "Sent to court", "red"),
    CaseStatus.WITHDRAWN: ("প্রত্যাহার করা", "Withdrawn", "grey"),
}
SLIP_WAITS: Words = (
    "স্লিপ পাওয়া গেছে, ব্যাংকের সাথে যাচাই চলছে। আবার পরিশোধ করতে হবে না।",
    "Slip received; it is being verified with the bank. Do not pay again.",
)
_TEST_MODE: Words = (
    "পরীক্ষামূলক মোড: প্রকৃত টাকা লেনদেন হয় না।",
    "Test mode: no real money moves.",
)
_NO_CHANNEL: Words = (
    "এখন কোনো অনলাইন মাধ্যম চালু নেই।",
    "No online payment channel is available now.",
)
_HOW: dict[str, Words] = {
    "COUNTER": (
        "{payee}-এর কাউন্টারে চালান নম্বর {invoice} জানান। কর্মকর্তা পরিশোধ নথিভুক্ত করে রসিদ দেবেন।",
        "Tell the {payee} counter the invoice number {invoice}. The officer records your payment "
        "and gives a receipt.",
    ),
    "PAY_ORDER": (
        "{payee}-এর নামে করা পে অর্ডার চালান নম্বর {invoice} সহ কাউন্টারে দিন। কর্মকর্তা রসিদ দেবেন।",
        "Hand a pay order made out to {payee} to the counter with invoice number {invoice}. The "
        "officer gives a receipt.",
    ),
}
_NONE: Words = ("", "")


def pair(key: str, words: Words) -> dict[str, str]:
    out = []
    for text in words:
        out.append(city.fill(text))
    return {f"{key}_bn": out[0], f"{key}_en": out[1]}


def _kind(kind: str) -> Words:
    words = labels.pair(labels.INVOICE_KIND, kind)
    return words["bn"], words["en"]


def _channel(code: str) -> Words:
    return CHANNEL_LABELS.get(code, (code, code))


def _bill(invoice: Invoice, reference: str, slips: set[Any]) -> dict[str, Any]:
    open_ = invoice.status in OPEN_INVOICE_STATUSES
    waits = invoice.pk in slips
    return {
        "id": invoice.pk,
        "invoice_no": invoice.invoice_no,
        **pair("title", _kind(invoice.kind)),
        "reference": reference,
        "amount": f"{invoice.balance:.2f}",
        "due_date": invoice.due_date,
        "is_overdue": open_ and invoice.due_date < timezone.localdate(),
        "can_pay": open_ and not waits,
        **pair("note", SLIP_WAITS if waits else _NONE),
    }


def _reference(invoice: Invoice, cases: dict[Any, str]) -> str:
    if invoice.pk in cases:
        return cases[invoice.pk]
    application = invoice.application
    return (application.application_no or "") if application else ""


def _case_numbers(person_id: Any) -> dict[Any, str]:
    rows = case_selectors.citizen_cases(person_id).filter(fine_invoice__isnull=False)
    return dict(rows.values_list("fine_invoice_id", "case_no"))


def payment_row(payment: Payment) -> dict[str, Any]:
    bn, en, colour = _PAYMENT_STATUS[payment.status]
    title, text = _OUTCOME[payment.status]
    return {
        "payment_no": payment.payment_no,
        "invoice_no": payment.invoice.invoice_no,
        **pair("title", _kind(payment.invoice.kind)),
        "amount": f"{payment.amount:.2f}",
        "at": payment.paid_at or payment.created_at,
        **pair("channel", _channel(payment.channel)),
        **pair("status", (bn, en)),
        "colour": colour,
        "is_open": payment.status in OPEN_PAYMENT_STATUSES,
        "is_paid": payment.status == PaymentStatus.SUCCESS,
        **pair("outcome", title),
        **pair("text", text),
        "has_receipt": getattr(payment, "receipt", None) is not None,
    }


def _fine(case: Any, person_id: Any, slips: set[Any], receipts: dict[Any, str]) -> dict[str, Any]:
    bn, en, colour = _CASE_STATUS[case.status]
    invoice = case.fine_invoice
    mine = invoice is not None and invoice.payer_person_id == person_id
    about = (
        (case.registration.plate_no_bn, case.registration.plate_no_en)
        if case.registration
        else (case.licence_no or "", case.licence_no or "")
    )
    note = _NONE
    if not mine:
        payer = case.owner_person if case.vehicle_owner_person_id == person_id else None
        note = (
            (
                f"জরিমানা দেবেন {payer.name_bn}। এটি আপনার অবগতির জন্য।",
                f"The fine is to be paid by {payer.name_en or payer.name_bn}. This is for your "
                "information.",
            )
            if payer is not None and case.owner_person_id != person_id
            else (
                "জরিমানাটি আপনার নামে নয়। এটি আপনার অবগতির জন্য।",
                "The fine is not billed to you. This is for your information.",
            )
        )
    return {
        "case_no": case.case_no,
        "offence_bn": case.offence_type.title_bn,
        "offence_en": case.offence_type.title_en,
        **pair("about", about),
        "place": case.place or "",
        "at": case.occurred_at or case.filed_at,
        "amount": f"{case.fine_amount:.2f}",
        **pair("status", (bn, en)),
        "colour": colour,
        **pair("note", note),
        "bill": _bill(invoice, case.case_no, slips) if mine else None,
        "payment_no": receipts.get(case.fine_invoice_id, "") if mine else "",
    }


def build(user: Any) -> dict[str, Any]:
    """The three lists of the Payments tab."""
    person_id = getattr(user, "person_id", None)
    if person_id is None:
        return {"total_due": "0.00", "due": [], "paid": [], "fines": []}
    own = finance_selectors.own_invoices(user)
    slips = finance_selectors.slip_pending_ids(own)
    numbers = _case_numbers(person_id)
    due = own.filter(status__in=OPEN_INVOICE_STATUSES).order_by("due_date", "created_at")
    paid = [payment_row(p) for p in payment_queryset().filter(payer_person_id=person_id)[:LIMIT]]
    cases = list(case_selectors.citizen_cases(person_id)[:LIMIT])
    receipts = {
        p.invoice_id: p.payment_no
        for p in Payment.objects.filter(
            payer_person_id=person_id,
            invoice__in=[c.fine_invoice_id for c in cases if c.fine_invoice_id],
            receipt__isnull=False,
        ).order_by("created_at")
    }
    return {
        "total_due": finance_selectors.due_summary(own)["open_total"],
        "due": [_bill(i, _reference(i, numbers), slips) for i in due],
        "paid": paid,
        "fines": [_fine(c, person_id, slips, receipts) for c in cases],
    }


def _lines(invoice: Invoice) -> list[dict[str, str]]:
    """The amount broken down; the parts add up to the balance."""
    rows: list[tuple[Words, Decimal]] = [
        (
            (
                line.description_bn
                + (f" x {bn_digits(line.quantity)}" if line.quantity > 1 else ""),
                line.description_en + (f" x {line.quantity}" if line.quantity > 1 else ""),
            ),
            line.unit_amount * line.quantity,
        )
        for line in invoice.lines.all()
    ]
    for words, amount in (
        (("ভ্যাট", "VAT"), invoice.vat_total),
        (("কর", "Tax"), invoice.tax_total),
        (("জরিমানা", "Penalty"), invoice.penalty),
        (("ছাড়", "Discount"), -invoice.discount),
        (("আগে পরিশোধিত", "Already paid"), -invoice.paid_total),
    ):
        if amount:
            rows.append((words, amount))
    return [{**pair("label", words), "amount": f"{amount:.2f}"} for words, amount in rows]


def _buttons(invoice: Invoice) -> list[dict[str, str]]:
    payee = invoice.payee
    out = []
    for ch in channels.listing():
        how = _HOW.get(ch["mode"], _NONE)
        out.append(
            {
                "code": ch["code"],
                "name_bn": ch["name_bn"],
                "name_en": ch["name_en"],
                "online": ch["mode"] == "CHECKOUT",
                "how_bn": how[0].format(payee=payee.name_bn, invoice=invoice.invoice_no),
                "how_en": how[1].format(payee=payee.name_en, invoice=invoice.invoice_no),
            }
        )
    return out


def bill(invoice: Invoice, user: Any) -> dict[str, Any]:
    """The pay screen of one invoice."""
    slips = finance_selectors.slip_pending_ids([invoice])
    row = _bill(invoice, _reference(invoice, _case_numbers(user.person_id)), slips)
    buttons = _buttons(invoice) if row["can_pay"] else []
    if row["can_pay"]:
        if not any(b["online"] for b in buttons):
            row.update(pair("note", _NO_CHANNEL))
        elif settings.PAYMENT_MODE == "mock":
            row.update(pair("note", _TEST_MODE))
    return {
        **row,
        "payee_bn": invoice.payee.name_bn,
        "payee_en": invoice.payee.name_en,
        "lines": _lines(invoice),
        "channels": buttons,
        "bank_slip": f"/dues/{invoice.pk}/pay" if row["can_pay"] else "",
    }
