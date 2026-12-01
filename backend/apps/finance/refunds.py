"""Refunds (W3.2, ADR-W-019): ask → an administrator decides → the payout is recorded.

A refund gives back part or all of one SUCCESS payment, VAT and Tax included in proportion
(``tax.refund_breakdown``); the Mushak-6.3 stays issued. Three steps, three people when
``REFUND_REQUIRES_TWO_PEOPLE`` is on: the one who asks (an operator of the payee), the administrator
who decides (``finance.refund_decide``), the one who records the payout. The treasury's fees are
refunded only when ``REFUND_ENABLED_TREASURY`` is on."""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core import audit, numbering, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import counter_day, payees, tax
from .enums import InvoiceStatus, PayeeCode, PaymentStatus, RefundMethod, RefundStatus
from .models import Invoice, Payment, Refund

COUNTING = (RefundStatus.REQUESTED, RefundStatus.APPROVED, RefundStatus.PAID_OUT)


def _setting(code: str) -> Any:
    return settings_store.get_value(code)


def refunded_so_far(payment: Payment) -> Decimal:
    """What refunds already asked for, approved or paid out take from the payment."""
    total = Refund.objects.filter(payment=payment, status__in=COUNTING).aggregate(t=Sum("amount"))[
        "t"
    ]
    return Decimal(total or 0)


def refundable(payment: Payment) -> Decimal:
    return Decimal(payment.amount) - refunded_so_far(payment)


def _audit(actor: Any, refund: Refund, before: Any, after: dict[str, Any], request: Any) -> None:
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE if before is not None else AuditAction.CREATE,
        entity="finance.refund",
        entity_id=refund.pk,
        before=before,
        after={"refund_no": refund.refund_no, "status": refund.status, **after},
        request=request,
    )


def _check_payee_allowed(payee: Any) -> None:
    if payee.code == PayeeCode.GOB_TREASURY and not _setting("REFUND_ENABLED_TREASURY"):
        raise BusinessRuleError.from_code("REFUND_DISABLED_TREASURY")


@transaction.atomic
def request_refund(
    *,
    actor: Any,
    payment_id: Any,
    amount: Decimal | None,
    reason: str,
    request: Any = None,
) -> Refund:
    """Ask to give money back for a SUCCESS payment (the whole of what is left when ``amount`` is
    None). Needs an operator of the invoice's payee; one open request at a time per payment is not
    enforced, but the sum of all requests can never exceed the payment."""
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    payment = (
        Payment.objects.select_for_update().select_related("invoice__payee").get(pk=payment_id)
    )
    invoice = payment.invoice
    payees.assert_may_record(actor, invoice)
    if payment.status != PaymentStatus.SUCCESS or invoice.status == InvoiceStatus.CANCELLED:
        raise BusinessRuleError.from_code("REFUND_NOT_ALLOWED")
    _check_payee_allowed(invoice.payee)
    return _create(actor, payment, amount, reason, request)


def _parts(payment: Payment, invoice: Invoice, value: Decimal) -> dict[str, Decimal]:
    """The fee / VAT / Tax split of a refund of ``value``. The refund that completes the invoice's
    total takes exactly the VAT and Tax not yet given back, so rounding of earlier part refunds
    never leaves a paisa of VAT behind (X1.4). A refund of an overpayment is split on its own."""
    parts = tax.refund_breakdown(invoice, value)
    if payment.failure_code == "OVERPAYMENT":
        return parts
    earlier = (
        Refund.objects.filter(invoice=invoice, status__in=COUNTING)
        .exclude(payment__failure_code="OVERPAYMENT")
        .aggregate(amount=Sum("amount"), vat=Sum("vat_amount"), tax=Sum("tax_amount"))
    )
    if Decimal(earlier["amount"] or 0) + value != Decimal(invoice.total):
        return parts
    vat = Decimal(invoice.vat_total) - Decimal(earlier["vat"] or 0)
    tax_part = Decimal(invoice.tax_total) - Decimal(earlier["tax"] or 0)
    base = value - vat - tax_part
    if min(vat, tax_part, base) < 0:  # earlier refunds were split another way: keep proportions
        return parts
    return {"base": base, "vat": vat, "tax": tax_part, "total": value}


def _create(
    actor: Any, payment: Payment, amount: Decimal | None, reason: str, request: Any
) -> Refund:
    invoice = payment.invoice
    left = refundable(payment)
    value = left if amount is None else Decimal(amount).quantize(Decimal("0.01"))
    if value <= 0 or value > left:
        raise BusinessRuleError.from_code("REFUND_AMOUNT_INVALID")
    parts = _parts(payment, invoice, value)
    refund = Refund(
        refund_no=numbering.refund_no(timezone.localdate().year),
        payment=payment,
        invoice=invoice,
        payee=invoice.payee,
        amount=value,
        base_amount=parts["base"],
        vat_amount=parts["vat"],
        tax_amount=parts["tax"],
        reason=reason.strip()[:1000],
        requested_by=actor,
    )
    refund.stamp(actor)
    refund.save()
    _audit(actor, refund, None, {"amount": str(value), "payment_no": payment.payment_no}, request)
    return refund


def _assert_no_appeal_open(refund: Refund) -> None:
    """A fee asked back for a rejected application is not given while the applicant can still
    appeal (the window is open or an appeal is waiting): an overturn would have to take it back."""
    from datetime import date

    from apps.workflow import letters
    from apps.workflow.enums import ApplicationState
    from apps.workflow.models import Appeal

    app = refund.invoice.application
    if app is None:
        return
    if app.state == ApplicationState.APPEALED:
        raise BusinessRuleError.from_code("REFUND_APPEAL_OPEN")
    if app.state == ApplicationState.REJECTED:
        decided: date = letters.appeal_deadline(app)
        if timezone.localdate() <= decided and not Appeal.objects.filter(application=app).exists():
            raise BusinessRuleError.from_code("REFUND_APPEAL_OPEN")


def _assert_payment_still_paid(refund: Refund) -> None:
    """Money cannot go out for a payment that was reversed in the meantime."""
    status = (
        Payment.objects.select_for_update()
        .values_list("status", flat=True)
        .get(pk=refund.payment_id)
    )
    if status != PaymentStatus.SUCCESS:
        raise BusinessRuleError.from_code("REFUND_NOT_ALLOWED")


@transaction.atomic
def decide(
    *, actor: Any, refund_id: Any, approve: bool, note: str = "", request: Any = None
) -> Refund:
    """The administrator approves or denies. Not the person who asked; a denial needs a note."""
    refund = Refund.objects.select_for_update().select_related("invoice__payee").get(pk=refund_id)
    if refund.status != RefundStatus.REQUESTED:
        raise BusinessRuleError.from_code("REFUND_NOT_PENDING")
    payees.assert_may_record(actor, refund.invoice)
    _assert_payment_still_paid(refund)
    if refund.requested_by_id is not None and refund.requested_by_id == getattr(actor, "pk", None):
        raise BusinessRuleError.from_code("REFUND_SAME_PERSON")
    if approve:
        _check_payee_allowed(refund.payee)
        _assert_no_appeal_open(refund)
    elif not note.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    before = {"status": refund.status}
    refund.status = RefundStatus.APPROVED if approve else RefundStatus.DENIED
    refund.decided_by = actor
    refund.decided_at = timezone.now()
    refund.decision_note = note.strip()[:500]
    refund.stamp(actor)
    refund.save()
    _audit(actor, refund, before, {"approve": approve}, request)
    return refund


@transaction.atomic
def record_payout(
    *,
    actor: Any,
    refund_id: Any,
    method: str,
    reference: str,
    request: Any = None,
) -> Refund:
    """The money has been given back: recorded once, by someone other than the decider when two
    people are required. A refund of the whole invoice makes it REFUNDED."""
    refund = Refund.objects.select_for_update().select_related("invoice__payee").get(pk=refund_id)
    if refund.status != RefundStatus.APPROVED:
        raise BusinessRuleError.from_code("REFUND_NOT_APPROVED")
    payees.assert_may_record(actor, refund.invoice)
    _assert_payment_still_paid(refund)
    if method not in RefundMethod.values or not reference.strip():
        raise BusinessRuleError.from_code("REFUND_METHOD_REQUIRED")
    if _setting("REFUND_REQUIRES_TWO_PEOPLE") and getattr(actor, "pk", None) in (
        refund.decided_by_id,
        refund.requested_by_id,
    ):
        raise BusinessRuleError.from_code("REFUND_SAME_PERSON")
    if method == RefundMethod.CASH:
        counter_day.assert_open(actor)  # cash out of the drawer after the day is closed is refused
    before = {"status": refund.status}
    refund.status = RefundStatus.PAID_OUT
    refund.payout_method = method
    refund.payout_ref = reference.strip()[:80]
    refund.paid_out_by = actor
    refund.paid_out_at = timezone.now()
    refund.stamp(actor)
    refund.save()
    invoice = Invoice.objects.select_for_update().get(pk=refund.invoice_id)
    # a refund of an overpayment gives back money that never counted on the invoice
    paid_back = (
        Refund.objects.filter(invoice=invoice, status=RefundStatus.PAID_OUT)
        .exclude(payment__failure_code="OVERPAYMENT")
        .aggregate(t=Sum("amount"))["t"]
    )
    if Decimal(paid_back or 0) >= Decimal(invoice.paid_total) > 0:
        invoice.status = InvoiceStatus.REFUNDED
        invoice.stamp(actor)
        invoice.save(update_fields=["status", "updated_at", "updated_by"])
    _audit(actor, refund, before, {"method": method, "reference": refund.payout_ref}, request)
    from . import invoices as invoice_services

    invoice_services.run_refunded_hooks(invoice)  # money given back: a fine's case re-opens
    return refund


def request_for_rejection(*, actor: Any, application: Any, request: Any = None) -> Refund | None:
    """W7.1: an application rejected after its registration fee was paid asks to give the fee back
    (the whole of it). It is a request only: the administrator decides (never the officer who
    rejected), and a refund of a treasury fee still needs ``REFUND_ENABLED_TREASURY`` when
    approved. Nothing is asked when no registration fee was paid, or one was asked already."""
    invoice = (
        Invoice.objects.filter(
            application=application,
            status=InvoiceStatus.PAID,
            lines__code__startswith="REG_",
        )
        .order_by("-created_at")
        .first()
    )
    if invoice is None:
        return None
    reason = (
        f"Application {application.application_no} was rejected after the registration fee "
        "was paid: the applicant asks for the fee back."
    )
    made: list[Refund] = []
    with transaction.atomic():
        payments = (
            Payment.objects.select_for_update()
            .select_related("invoice__payee")
            .filter(invoice=invoice, status=PaymentStatus.SUCCESS)
            .order_by("created_at")
        )
        for payment in payments:  # every instalment, each for what is left of it
            if refundable(payment) > 0:
                made.append(_create(actor, payment, None, reason, request))
    return made[0] if made else None


def deny_open_for_application(*, actor: Any, application: Any, note: str) -> int:
    """The rejection was overturned on appeal: the refund requests it raised, still waiting for
    the administrator, are closed (denied with a note). Returns how many."""
    closed = 0
    with transaction.atomic():
        for refund in Refund.objects.select_for_update().filter(
            invoice__application=application, status=RefundStatus.REQUESTED
        ):
            before = {"status": refund.status}
            refund.status = RefundStatus.DENIED
            refund.decided_by = actor
            refund.decided_at = timezone.now()
            refund.decision_note = note[:500]
            refund.stamp(actor)
            refund.save()
            _audit(
                actor, refund, before, {"approve": False, "reason": "REJECTION_OVERTURNED"}, None
            )
            closed += 1
    return closed
