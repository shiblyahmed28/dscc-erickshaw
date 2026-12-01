"""Invoices: built from the fee table, never altered after issue (AGENTS.md §5.1, §5.7).

``create_invoice`` takes fee *codes*; amounts come from ``fees.get_fee`` on the invoice date and are
copied onto the lines. Payment recording here is the development mock and the counter receipt;
P4.2 adds real channels and calls ``apply_payment_amount``.
"""

from collections.abc import Callable, Collection, Mapping
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, numbering
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair

from . import fees, payees, tax
from .enums import (
    OPEN_INVOICE_STATUSES,
    OPEN_PAYMENT_STATUSES,
    FeeCode,
    InvoiceKind,
    InvoiceStatus,
    PayChannel,
)
from .models import FeeType, Invoice, InvoiceLine

_paid_hooks: list[Callable[[Invoice], None]] = []
_reversed_hooks: list[Callable[[Invoice], None]] = []


def register_paid_hook(hook: Callable[[Invoice], None]) -> None:
    """Called after an invoice is saved as paid or part-paid (apps above finance refresh their
    own state; finance never imports them)."""
    if hook not in _paid_hooks:
        _paid_hooks.append(hook)


def register_reversed_hook(hook: Callable[[Invoice], None]) -> None:
    """Called after a payment reversal changed an invoice (compliance recomputes the cycle, the
    Mushak-6.3 is cancelled); runs inside the reversal transaction."""
    if hook not in _reversed_hooks:
        _reversed_hooks.append(hook)


_refunded_hooks: list[Callable[[Invoice], None]] = []


def register_refunded_hook(hook: Callable[[Invoice], None]) -> None:
    """Called after a refund was paid out on an invoice (enforcement re-opens a fine's case,
    X1.3); runs inside the payout transaction with the invoice locked."""
    if hook not in _refunded_hooks:
        _refunded_hooks.append(hook)


def run_refunded_hooks(invoice: Invoice) -> None:
    for hook in _refunded_hooks:
        hook(invoice)


def billable(code: str, *, on: date | None = None) -> bool:
    """Is the fee configured and active on ``on`` (so it can be put on an invoice)?"""
    try:
        fees.get_fee(code, on=on)
    except BusinessRuleError:
        return False
    return True


def renewal_code(capacity: int) -> str:
    """The fee table has two bands: up to 2 passengers, and more than 2."""
    return str(FeeCode.RENEW_4P if capacity > 2 else FeeCode.RENEW_2P)


def registration_code(capacity: int) -> str:
    return str(FeeCode.REG_4P if capacity > 2 else FeeCode.REG_2P)


def create_invoice(
    *,
    actor: Any,
    kind: str,
    lines: list[tuple[str, int]],
    payer_person: Any = None,
    application: Any = None,
    registration: Any = None,
    case_id: Any = None,
    due_date: date | None = None,
    issue_date: date | None = None,
    penalty: Decimal = Decimal("0"),
    discount: Decimal = Decimal("0"),
    note: str = "",
    request: Any = None,
    unit_amounts: Mapping[str, Decimal] | None = None,
    vat_off: Collection[str] = (),
) -> Invoice:
    """One invoice with one line per ``(fee code, quantity)``. Fees must be active on the issue
    date; an inactive fee raises ``FEE_NOT_CONFIGURED`` and nothing is created.

    ``unit_amounts`` / ``vat_off``: see ``tax.quote_lines`` (a fine is priced from its offence
    version). The invoice is complete when this returns; nothing rewrites its amounts later."""
    if not lines:
        raise BusinessRuleError.from_code("INVOICE_EMPTY")
    issue = issue_date or timezone.localdate()
    # fee amounts and the VAT/Tax in force on that date
    quote = tax.quote_lines(lines, on=issue, unit_amounts=unit_amounts, vat_off=vat_off)
    with transaction.atomic():
        subtotal = quote.base
        total = subtotal + quote.vat + quote.tax + Decimal(penalty) - Decimal(discount)
        fee_types = list(
            FeeType.objects.select_related("payee").filter(
                pk__in=[c.fee_type_id for c in quote.lines]
            )
        )
        invoice = Invoice(
            invoice_no=numbering.invoice_no(issue.year),
            payee=payees.of_fee_types(fee_types),  # one payee per invoice (W3.1)
            kind=kind,
            payer_person=payer_person,
            application=application,
            registration=registration,
            case_id=case_id,
            issue_date=issue,
            due_date=due_date or issue + timedelta(days=7),
            subtotal=subtotal,
            vat_total=quote.vat,
            tax_total=quote.tax,
            show_tax=quote.show_tax,
            penalty=penalty,
            discount=discount,
            total=total,
            note=note,
        )
        invoice.stamp(actor)
        invoice.save()
        types = {str(t.pk): t for t in fee_types}
        for computed in quote.lines:
            fee_type = types[str(computed.fee_type_id)]
            line = InvoiceLine(
                invoice=invoice,
                fee_type=fee_type,
                code=computed.code,
                description_bn=fee_type.name_bn,
                description_en=fee_type.name_en,
                quantity=computed.quantity,
                **tax.line_fields(computed),
            )
            line.stamp(actor)
            line.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="finance.invoice",
            entity_id=invoice.pk,
            after={
                "invoice_no": invoice.invoice_no,
                "kind": kind,
                "payee": invoice.payee.code,
                "total": str(total),
                "vat_total": str(quote.vat),
                "tax_total": str(quote.tax),
                "vat_rate": str(quote.rates.vat_rate),
            },
            request=request,
        )
        events.emit(
            "invoice.created",
            payload={
                "invoice_id": invoice.pk,
                "kind": kind,
                "application_id": application.pk if application else None,
                "registration_id": registration.pk if registration else None,
            },
            actor=actor,
        )
    return invoice


def _settle(
    invoice: Invoice, *, actor: Any, channel: str, ref: str, amount: Decimal, request: Any
) -> Invoice:
    """Mark ``amount`` as paid on a locked invoice; PAID when the balance reaches zero."""
    invoice.paid_total = Decimal(invoice.paid_total) + amount
    invoice.status = (
        InvoiceStatus.PAID if invoice.paid_total >= invoice.total else InvoiceStatus.PARTIAL
    )
    invoice.paid_channel = channel
    invoice.paid_ref = ref[:60]
    invoice.paid_at = timezone.now()
    invoice.stamp(actor)
    invoice.save()
    audit.record(
        actor=actor,
        action=AuditAction.PAYMENT,
        entity="finance.invoice",
        entity_id=invoice.pk,
        after={
            "invoice_no": invoice.invoice_no,
            "status": invoice.status,
            "paid_total": str(invoice.paid_total),
            "channel": channel,
        },
        request=request,
    )
    events.emit(
        "invoice.paid",
        payload={"invoice_id": invoice.pk, "status": invoice.status},
        actor=actor,
    )
    for hook in _paid_hooks:
        hook(invoice)
    return invoice


def settle(
    invoice: Invoice, *, actor: Any, channel: str, ref: str, amount: Decimal, request: Any = None
) -> Invoice:
    """The public name of ``_settle`` for the payment services (same path, same hooks)."""
    return _settle(invoice, actor=actor, channel=channel, ref=ref, amount=amount, request=request)


def unsettle(invoice: Invoice, *, amount: Decimal, actor: Any, request: Any = None) -> Invoice:
    """Take ``amount`` back off a locked invoice (a reversed payment): UNPAID when nothing is left
    paid, else PARTIAL; the reversed hooks then run."""
    invoice.paid_total = max(Decimal("0"), Decimal(invoice.paid_total) - Decimal(amount))
    if invoice.paid_total <= 0:
        invoice.status = InvoiceStatus.UNPAID
        invoice.paid_channel = ""
        invoice.paid_ref = ""
        invoice.paid_at = None
    else:
        invoice.status = InvoiceStatus.PARTIAL
    invoice.stamp(actor)
    invoice.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="finance.invoice",
        entity_id=invoice.pk,
        after={
            "invoice_no": invoice.invoice_no,
            "status": invoice.status,
            "paid_total": str(invoice.paid_total),
            "reversed": str(amount),
        },
        request=request,
    )
    for hook in _reversed_hooks:
        hook(invoice)
    return invoice


def apply_payment_amount(
    *, actor: Any, invoice_id: Any, amount: Decimal, channel: str, ref: str, request: Any = None
) -> Invoice:
    """Low-level: record ``amount`` against an invoice without a payment row. The payment
    services (``apps.finance.payments``) are the normal route; this stays for data repair."""
    with transaction.atomic():
        invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
        if invoice.status not in OPEN_INVOICE_STATUSES:
            raise BusinessRuleError.from_code(
                "INVOICE_ALREADY_PAID"
                if invoice.status == InvoiceStatus.PAID
                else "INVOICE_NOT_PAYABLE"
            )
        return _settle(
            invoice, actor=actor, channel=channel, ref=ref, amount=Decimal(amount), request=request
        )


def mock_pay(*, actor: Any, invoice_id: Any, request: Any = None) -> Invoice:
    """Development stand-in (``PAYMENT_MODE=mock``): a MOCK payment for the whole balance, made
    through the same payment service as every channel (payment row, receipt, events)."""
    from . import payments

    if settings.PAYMENT_MODE != "mock":
        raise BusinessRuleError.from_code("MOCK_PAY_OFF")
    payments.record_success_direct(
        actor=actor, invoice_id=invoice_id, channel=PayChannel.MOCK, request=request
    )
    return Invoice.objects.get(pk=invoice_id)


_PAY_COUNTER = "payment.record_counter"


def _assert_counter_operator(actor: Any, invoice: Invoice) -> None:
    """X2.3 (ADR-X26): a receipt number marks the invoice paid, so only someone who may take that
    money does it: ``payment.record_counter`` and the payee's own permission (DSCC or police)."""
    from apps.iam import selectors as iam_selectors

    if not (
        iam_selectors.is_super_admin(actor)
        or (
            iam_selectors.effective_access(actor).has(_PAY_COUNTER)
            and payees.may_record(actor, invoice.payee)
        )
    ):
        bn, en = message_pair("PAYEE_OPERATOR_REQUIRED")
        raise BusinessRuleError("PAYEE_OPERATOR_REQUIRED", bn, en, status=403)


def record_counter_payment(
    *, actor: Any, invoice: Invoice, receipt_no: str, request: Any = None
) -> Invoice:
    """The counter took the money and wrote a receipt number (the invoice is paid in full).
    Never a citizen: a receipt number is not a payment they can make (audit X1)."""
    from . import counter_day, payments

    if getattr(actor, "user_type", None) == "CITIZEN":
        bn, en = message_pair("PAYEE_OPERATOR_REQUIRED")
        raise BusinessRuleError("PAYEE_OPERATOR_REQUIRED", bn, en, status=403)

    if not receipt_no.strip():
        raise BusinessRuleError.from_code("RECEIPT_REQUIRED")
    if getattr(actor, "pk", None) is not None:
        _assert_counter_operator(actor, invoice)
        counter_day.assert_open(actor)  # a closed counter day takes no more cash (W3.2)
    payments.record_cash(
        actor=actor,
        invoice_id=invoice.pk,
        amount=Decimal(invoice.balance),
        reference=receipt_no.strip(),
        request=request,
        enforce_payee=False,  # filing at the counter: the application flow, not an API recording
    )
    return Invoice.objects.get(pk=invoice.pk)


def payment_on_its_way(invoice: Invoice) -> bool:
    """A bank slip, pay order or online payment not yet settled either way."""
    return bool(invoice.payments.filter(status__in=OPEN_PAYMENT_STATUSES).exists())


# an invoice another record depends on may not be cancelled by hand: (invoice) -> raises
_manual_cancel_guards: list[Callable[[Invoice], None]] = []


def register_manual_cancel_guard(guard: Callable[[Invoice], None]) -> None:
    if guard not in _manual_cancel_guards:
        _manual_cancel_guards.append(guard)


def cancel_invoice_by_hand(
    *, actor: Any, invoice: Invoice, reason: str, request: Any = None
) -> Invoice:
    """A finance officer cancels an invoice. Invoices that only their own process may cancel
    (a renewal year's) are refused."""
    for guard in _manual_cancel_guards:
        guard(invoice)
    return cancel_invoice(actor=actor, invoice=invoice, reason=reason, request=request)


def cancel_invoice(*, actor: Any, invoice: Invoice, reason: str, request: Any = None) -> Invoice:
    """Cancel an invoice nobody has paid (for example the application was withdrawn)."""
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        locked = Invoice.objects.select_for_update().get(pk=invoice.pk)
        if locked.status != InvoiceStatus.UNPAID:
            raise BusinessRuleError.from_code("INVOICE_CANCEL_NOT_ALLOWED")
        if payment_on_its_way(locked):
            # its success would land on a cancelled invoice, where nothing can be refunded
            raise BusinessRuleError.from_code("INVOICE_PAYMENT_PENDING")
        locked.status = InvoiceStatus.CANCELLED
        locked.cancel_reason = reason.strip()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.CANCEL,
            entity="finance.invoice",
            entity_id=locked.pk,
            after={"invoice_no": locked.invoice_no, "reason": reason.strip()},
            request=request,
        )
        events.emit("invoice.cancelled", payload={"invoice_id": locked.pk}, actor=actor)
    return locked


__all__ = [
    "InvoiceKind",
    "apply_payment_amount",
    "billable",
    "cancel_invoice",
    "create_invoice",
    "mock_pay",
    "record_counter_payment",
    "register_refunded_hook",
    "register_reversed_hook",
    "registration_code",
    "renewal_code",
    "run_refunded_hooks",
    "settle",
    "unsettle",
]
