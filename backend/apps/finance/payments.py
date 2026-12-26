"""Payments (P4.2): every way money reaches an invoice goes through here.

* **Online** (bKash, Nagad, Rocket, SSLCommerz, and the mock): ``start_online_payment`` creates the
  payment row *before* the redirect; the return page and the provider's callback both end in
  ``confirm_with_query``. An invoice is marked paid **only** after the gateway's own server-side
  ``query`` confirmed status, amount, currency (BDT) and the merchant reference (our
  ``payment_no``); the browser and the callback are never trusted on their own.
* **Counter**: ``record_cash`` takes the exact balance (SUCCESS at once, receipt).
* **Bank deposit**: ``submit_bank_deposit`` waits PENDING; a tax officer ``verify_bank_deposit``.
* ``apply_success`` is the one place that locks the invoice, calls ``invoices._settle`` (paid
  hooks, Mushak-6.3, ``invoice.paid``), makes the receipt and emits ``payment.received``.
* Callbacks are idempotent: a payment that is already SUCCESS answers again without side effects,
  and ``(channel, gateway_txn_id)`` is unique.
Money is ``Decimal`` BDT; this layer never recomputes an amount: it charges the invoice balance and
compares the provider's figure with it.
"""

import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, events, numbering
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from integrations.payments import (
    ChannelNotAvailable,
    PaymentGatewayError,
    available_online_channels,
    get_gateway,
)
from integrations.payments.scrub import scrub

from . import channels, counter_day, payees
from . import invoices as invoice_services
from .enums import (
    ONLINE_CHANNELS,
    OPEN_INVOICE_STATUSES,
    OPEN_PAYMENT_STATUSES,
    InvoiceStatus,
    PayChannel,
    PaymentStatus,
)
from .models import Invoice, Payment

logger = logging.getLogger(__name__)

CURRENCY = "BDT"
POLL_AFTER = timedelta(minutes=2)
EXPIRE_AFTER = timedelta(minutes=60)
LATE_WINDOW = timedelta(hours=24)  # how long a given-up payment is re-checked for a late SUCCESS
LATE_CODES = ("EXPIRED", "SUPERSEDED", "CANCELLED", "FAILED", "GATEWAY_ERROR")
# the poller only sweeps those WE gave up on; ones the provider itself reported failed or
# cancelled are re-checked when its callback arrives (keeps the sweep small)
POLL_LATE_CODES = ("EXPIRED", "SUPERSEDED", "GATEWAY_ERROR")
_TERMINAL = (
    PaymentStatus.SUCCESS,
    PaymentStatus.FAILED,
    PaymentStatus.CANCELLED,
    PaymentStatus.REVERSED,
)


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _new_payment(
    *, invoice: Invoice, channel: str, amount: Decimal, actor: Any, **extra: Any
) -> Payment:
    payment = Payment(
        payment_no=numbering.payment_no(timezone.localdate().year),
        invoice=invoice,
        payer_person=invoice.payer_person,
        channel=channel,
        amount=amount,
        currency=CURRENCY,
        **extra,
    )
    payment.stamp(actor)
    payment.save()
    return payment


def _audit(
    actor: Any,
    action: str,
    payment: Payment,
    before: Any,
    after: dict[str, Any],
    request: Any = None,
) -> None:
    audit.record(
        actor=actor,
        action=action,
        entity="finance.payment",
        entity_id=payment.pk,
        before=before,
        after={"payment_no": payment.payment_no, "channel": payment.channel, **after},
        request=request,
    )


def _open_invoice(invoice_id: Any) -> Invoice:
    """The invoice locked, which must still be payable."""
    invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
    if invoice.status not in OPEN_INVOICE_STATUSES:
        raise _err(
            "INVOICE_ALREADY_PAID"
            if invoice.status == InvoiceStatus.PAID
            else "INVOICE_NOT_PAYABLE"
        )
    return invoice


# ------------------------------------------------------------------ online channels


def backend_return_url(channel: str) -> str:
    """Where the provider sends the browser back: the backend, which confirms and then redirects
    to the page the payer started from (``Payment.return_url``)."""
    return f"{str(settings.PUBLIC_BASE_URL).rstrip('/')}/api/v1/finance/return/{channel}/"


def channels_for_payer() -> list[str]:
    return available_online_channels()


def start_online_payment(
    *,
    actor: Any,
    invoice_id: Any,
    channel: str,
    return_url: str,
    cancel_url: str = "",
    idempotency_key: str = "",
    request: Any = None,
) -> Payment:
    """Create the payment (full balance), then ask the gateway for the checkout. A repeated call
    with the same ``idempotency_key`` returns the first payment; a stale INITIATED/PENDING attempt
    is settled first, each in its own transaction (one that turned out paid is kept and the new
    attempt is refused), and cancelled once its query says it was not paid."""
    key = idempotency_key.strip()[:80]
    if key:
        again = _replay(key, invoice_id)
        if again is not None:
            return again
    if not channels.offered(channel):
        raise _err("PAYMENT_CHANNEL_UNAVAILABLE", channel=channel)
    gateway = get_gateway(channel)
    for old_id in list(
        Payment.objects.filter(
            invoice_id=invoice_id, status__in=OPEN_PAYMENT_STATUSES, channel__in=ONLINE_CHANNELS
        ).values_list("pk", flat=True)
    ):
        with transaction.atomic():
            old = Payment.objects.select_for_update().get(pk=old_id)
            if old.status in OPEN_PAYMENT_STATUSES:
                _supersede(old, actor=actor)
    try:
        with transaction.atomic():
            invoice = _open_invoice(invoice_id)  # INVOICE_ALREADY_PAID if a stale one was paid
            if key:
                again = _replay(key, invoice_id)  # a concurrent request with the same key
                if again is not None:
                    return again
            payment = _new_payment(
                invoice=invoice,
                channel=channel,
                amount=invoice.balance,
                actor=actor,
                idempotency_key=key,
                return_url=return_url,
            )
            _audit(
                actor, AuditAction.CREATE, payment, None, {"amount": str(payment.amount)}, request
            )
    except IntegrityError as exc:  # a concurrent attempt won the unique constraint
        again = _replay(key, invoice_id) if key else None
        if again is not None:
            return again
        raise _err("PAYMENT_IN_PROGRESS") from exc
    try:
        back = backend_return_url(channel)
        result = gateway.initiate(
            invoice,
            amount=payment.amount,
            merchant_ref=payment.payment_no,
            return_url=back,
            cancel_url=back,
            payer=invoice.payer_person,
        )
    except PaymentGatewayError as exc:
        logger.warning("gateway initiate failed for %s: %s", channel, type(exc).__name__)
        _fail(payment, code="GATEWAY_ERROR", reason="The provider could not start the payment.")
        raise _err("PAYMENT_GATEWAY_ERROR") from exc
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        locked.redirect_url = result.redirect_url or ""
        locked.instructions = result.instructions or ""
        locked.raw_request = scrub({"initiate": result.raw})
        if result.gateway_txn_id:
            locked.gateway_txn_id = result.gateway_txn_id
        locked.save(
            update_fields=[
                "redirect_url",
                "instructions",
                "raw_request",
                "gateway_txn_id",
                "updated_at",
            ]
        )
    return locked


def _replay(key: str, invoice_id: Any) -> Payment | None:
    again = Payment.objects.filter(idempotency_key=key).first()
    if again is not None and str(again.invoice_id) != str(invoice_id):
        raise ConflictError.from_code("IDEMPOTENCY_KEY_REUSED")
    return again


def _supersede(old: Payment, *, actor: Any) -> None:
    """A new attempt replaces an open one, unless the provider says the old one was paid."""
    try:
        result = get_gateway(old.channel).query(old)
    except PaymentGatewayError:
        result = None
    if result is not None and result.status == "SUCCESS":
        _apply_query(old, result, actor=actor, request=None)  # it was paid after all
        return
    before = {"status": old.status}
    old.status = PaymentStatus.CANCELLED
    old.failure_code = "SUPERSEDED"
    old.failure_reason = "Replaced by a new payment attempt."
    old.stamp(actor)
    old.save()
    _audit(actor, AuditAction.UPDATE, old, before, {"status": "CANCELLED", "code": "SUPERSEDED"})


def handle_return(*, payment_no: str, params: dict[str, Any], actor: Any = None) -> Payment:
    """The payer came back from the provider. The parameters only say what to look at: the
    answer is the gateway's ``query``."""
    payment = Payment.objects.filter(payment_no=payment_no).first()
    if payment is None:
        raise _err("PAYMENT_NOT_FOUND")
    result = get_gateway(payment.channel).handle_return(params)
    if result.merchant_ref and result.merchant_ref != payment.payment_no:
        raise _err("PAYMENT_REFERENCE_MISMATCH")
    _store_raw(payment, "return", result.raw)
    return confirm_with_query(payment.pk, actor=actor, hint=result.outcome)


def handle_callback(
    *, channel: str, body: dict[str, Any], headers: dict[str, str], request: Any = None
) -> Payment | None:
    """A provider's server-to-server notification. Invalid ones are refused; a valid one for an
    already-paid payment is acknowledged without side effects (idempotent). One for a payment we
    had given up on (failed, cancelled, expired) is re-checked: a late SUCCESS is recorded."""
    try:
        gateway = get_gateway(channel)
    except ChannelNotAvailable as exc:
        raise _err("PAYMENT_CALLBACK_INVALID") from exc
    result = gateway.verify_callback(body, headers)
    if not result.valid:
        raise _err("PAYMENT_CALLBACK_INVALID")
    payment = Payment.objects.filter(payment_no=result.merchant_ref, channel=channel).first()
    if payment is None:
        raise _err("PAYMENT_NOT_FOUND")
    if payment.status in (PaymentStatus.SUCCESS, PaymentStatus.REVERSED):
        return payment
    _store_raw(payment, "callback", result.raw)
    return confirm_with_query(payment.pk, hint=result.outcome, request=request, late=True)


def _store_raw(payment: Payment, key: str, data: dict[str, Any]) -> None:
    Payment.objects.filter(pk=payment.pk).update(
        raw_response={**(payment.raw_response or {}), key: scrub(data)}
    )
    payment.refresh_from_db(fields=["raw_response"])


def confirm_with_query(
    payment_id: Any,
    *,
    actor: Any = None,
    hint: str = "UNKNOWN",
    request: Any = None,
    late: bool = False,
) -> Payment:
    """Ask the gateway for the truth and act on it. Safe to call any number of times, from the
    return page, the callback and the poller at once. With ``late`` a payment we had given up on
    (failed, cancelled, expired, replaced) is asked again, and a SUCCESS is recorded."""
    payment = Payment.objects.get(pk=payment_id)
    reopen = (
        late
        and payment.status in (PaymentStatus.FAILED, PaymentStatus.CANCELLED)
        and payment.channel in {c.value for c in ONLINE_CHANNELS}
        and payment.failure_code in LATE_CODES
    )
    if payment.status in _TERMINAL and not reopen:
        return payment
    try:
        result = get_gateway(payment.channel).query(payment)
    except PaymentGatewayError:
        logger.warning("gateway query failed for %s", payment.payment_no)
        return payment  # try again later (the poller)
    if reopen and result.status != "SUCCESS":
        return payment
    return _apply_query(payment, result, actor=actor, request=request, hint=hint, reopen=reopen)


def _apply_query(
    payment: Payment,
    result: Any,
    *,
    actor: Any,
    request: Any,
    hint: str = "UNKNOWN",
    reopen: bool = False,
) -> Payment:
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status in _TERMINAL and not (
            reopen and locked.status in (PaymentStatus.FAILED, PaymentStatus.CANCELLED)
        ):
            return locked
        locked.last_queried_at = timezone.now()
        if result.status == "SUCCESS":
            problem = _mismatch(locked, result)
            if problem:
                return _fail_locked(
                    locked, code=problem, reason="The provider's figures differ.", alert=True
                )
            try:
                with transaction.atomic():
                    paid = apply_success(
                        locked,
                        txn_id=result.gateway_txn_id,
                        paid_at=result.paid_at,
                        actor=actor,
                        request=request,
                    )
            except IntegrityError:
                return _fail_locked(
                    locked, code="DUPLICATE_TXN", reason="Transaction id reused.", alert=True
                )
            if reopen and paid.failure_code != "OVERPAYMENT":
                paid.failure_code = "LATE_SUCCESS"
                paid.failure_reason = "The provider collected the money after we gave up."
                paid.save(update_fields=["failure_code", "failure_reason", "updated_at"])
                events.emit(
                    "payment.mismatch",
                    payload={
                        "payment_id": paid.pk,
                        "invoice_id": paid.invoice_id,
                        "code": "LATE_SUCCESS",
                    },
                    actor=None,
                )
            return paid
        if result.status in ("FAILED", "CANCELLED"):
            return _fail_locked(
                locked,
                code=result.status,
                reason="The provider reports the payment as " + result.status.lower() + ".",
                status=(
                    PaymentStatus.CANCELLED
                    if result.status == "CANCELLED"
                    else PaymentStatus.FAILED
                ),
            )
        # still pending at the provider. A browser that says "cancelled" is only a hint and never
        # ends the payment: the provider's own answer (or the 60-minute expiry) does, so money the
        # provider later collects can never be left on a CANCELLED row.
        if locked.status == PaymentStatus.INITIATED:
            locked.status = PaymentStatus.PENDING
        locked.save()
        return locked


def _mismatch(payment: Payment, result: Any) -> str:
    """The first of amount, currency, reference that does not match, else ''. The provider's
    answer must carry our merchant reference: an answer without one is not accepted."""
    if result.amount is None or Decimal(result.amount) != Decimal(payment.amount):
        return "AMOUNT_MISMATCH"
    if (result.currency or CURRENCY).upper() != CURRENCY:
        return "CURRENCY_MISMATCH"
    if result.merchant_ref != payment.payment_no:
        return "REFERENCE_MISMATCH"
    if not result.gateway_txn_id:
        return "TXN_MISSING"
    return ""


def _fail(payment: Payment, *, code: str, reason: str) -> Payment:
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status in _TERMINAL:
            return locked
        return _fail_locked(locked, code=code, reason=reason)


def _fail_locked(
    payment: Payment,
    *,
    code: str,
    reason: str,
    status: str = PaymentStatus.FAILED,
    alert: bool = False,
) -> Payment:
    before = {"status": payment.status}
    payment.status = status
    payment.failure_code = code
    payment.failure_reason = reason[:300]
    payment.last_queried_at = timezone.now()
    payment.save()
    _audit(None, AuditAction.UPDATE, payment, before, {"status": status, "code": code})
    if code != "CANCELLED":  # the payer who cancelled it knows, and it did not fail (B-116)
        events.emit(
            "payment.failed",
            payload={"payment_id": payment.pk, "invoice_id": payment.invoice_id, "code": code},
            actor=None,
        )
    if alert:  # an amount/currency/reference problem: tax officers must look at it
        events.emit(
            "payment.mismatch",
            payload={"payment_id": payment.pk, "invoice_id": payment.invoice_id, "code": code},
            actor=None,
        )
    return payment


# ------------------------------------------------------------------ marking paid


def apply_success(
    payment: Payment,
    *,
    txn_id: str | None,
    paid_at: datetime | None,
    actor: Any,
    request: Any = None,
    verified_by: Any = None,
) -> Payment:
    """Mark ``payment`` SUCCESS and settle its invoice. Call inside a transaction with the payment
    row locked. If the invoice was paid by another route meanwhile the money is still recorded
    (SUCCESS, code ``OVERPAYMENT``) and tax officers are alerted for a refund (P4.3)."""
    from . import receipts

    invoice = Invoice.objects.select_for_update().get(pk=payment.invoice_id)
    before = {"status": payment.status}
    payment.status = PaymentStatus.SUCCESS
    payment.paid_at = paid_at or timezone.now()
    if txn_id:
        payment.gateway_txn_id = txn_id[:100]
    if verified_by is not None:
        payment.verified_by = verified_by
        payment.verified_at = timezone.now()
    overpaid = invoice.status not in OPEN_INVOICE_STATUSES
    if overpaid:
        payment.failure_code = "OVERPAYMENT"
        payment.failure_reason = "The invoice was already paid; refund needed."
    payment.stamp(actor)
    payment.save()
    if not overpaid:
        invoice_services.settle(
            invoice,
            actor=actor,
            channel=payment.channel,
            ref=payment.payment_no,
            amount=Decimal(payment.amount),
            request=request,
        )
    receipts.issue(payment, actor=actor)
    _audit(
        actor,
        AuditAction.PAYMENT,
        payment,
        before,
        {"status": "SUCCESS", "amount": str(payment.amount)},
        request,
    )
    events.emit(
        "payment.received",
        payload={"payment_id": payment.pk, "invoice_id": payment.invoice_id},
        actor=actor,
    )
    if overpaid:
        events.emit(
            "payment.mismatch",
            payload={
                "payment_id": payment.pk,
                "invoice_id": payment.invoice_id,
                "code": "OVERPAYMENT",
            },
            actor=actor,
        )
    return payment


def record_success_direct(
    *,
    actor: Any,
    invoice_id: Any,
    channel: str,
    amount: Decimal | None = None,
    reference: str = "",
    request: Any = None,
    txn_id: str | None = None,
) -> Payment:
    """A payment taken by staff or the development mock that needs no provider round trip: the
    invoice balance is paid in full and the payment is SUCCESS at once."""
    with transaction.atomic():
        invoice = _open_invoice(invoice_id)
        due = invoice.balance
        if amount is not None and Decimal(amount) != due:
            raise _err("PAYMENT_AMOUNT_MISMATCH", expected=str(due))
        payment = _new_payment(
            invoice=invoice,
            channel=channel,
            amount=due,
            actor=actor,
            status=PaymentStatus.SUCCESS,  # inside the transaction; rolled back if settling fails
            reference=reference[:60],
        )
        return apply_success(payment, txn_id=txn_id, paid_at=None, actor=actor, request=request)


# ------------------------------------------------------------------ counter and bank


def _refuse_used_receipt(invoice_id: Any, reference: str) -> None:
    """X10.3 audit: one paper receipt is one payment. A receipt number already on a successful
    counter payment of the same payee is refused, so one slip cannot mark several invoices paid."""
    ref = reference.strip()[:60]
    if not ref:
        return
    payee_id = Invoice.objects.filter(pk=invoice_id).values_list("payee_id", flat=True).first()
    if payee_id is None:  # no such invoice: the payment itself answers
        return
    if Payment.objects.filter(
        channel=PayChannel.COUNTER,
        reference=ref,
        status=PaymentStatus.SUCCESS,
        invoice__payee_id=payee_id,
    ).exists():
        raise BusinessRuleError.from_code("RECEIPT_NO_USED")


def record_cash(
    *,
    actor: Any,
    invoice_id: Any,
    amount: Decimal,
    reference: str = "",
    request: Any = None,
    enforce_payee: bool = True,
) -> Payment:
    """The counter took the exact balance in cash (``payment.record_counter``). The operator must
    work for the invoice's payee (W3.1); ``enforce_payee=False`` is for the system recording a
    counter submission, never for an API call."""
    if enforce_payee:
        payees.assert_may_record(actor, _open_invoice_payee(invoice_id))
        counter_day.assert_open(actor)  # a closed day takes no more cash
    _refuse_used_receipt(invoice_id, reference)
    return record_success_direct(
        actor=actor,
        invoice_id=invoice_id,
        channel=PayChannel.COUNTER,
        amount=amount,
        reference=reference,
        request=request,
    )


def _open_invoice_payee(invoice_id: Any) -> Invoice:
    invoice = Invoice.objects.select_related("payee").filter(pk=invoice_id).first()
    if invoice is None:
        raise _err("PAYMENT_NOT_FOUND")
    return invoice


def record_pay_order(
    *,
    actor: Any,
    invoice_id: Any,
    order_no: str,
    bank_name: str,
    bank_branch: str,
    order_date: date,
    amount: Decimal,
    scan_file_id: Any = None,
    request: Any = None,
) -> Payment:
    """An operator of the payee records a pay order the payer handed in (W3.1): number, bank,
    branch, date and a scan. The exact balance is paid at once. DSCC's fees are recorded by a
    DSCC operator (``payment.record_dscc``), the treasury's by a police operator
    (``payment.record_police``). One pay order is recorded once."""
    number, bank, branch = order_no.strip(), bank_name.strip(), bank_branch.strip()
    if not number or not bank or not branch:
        raise _err("PAY_ORDER_INCOMPLETE")
    if order_date > timezone.localdate():
        raise _err("PAY_ORDER_DATE_INVALID")
    try:
        return _record_pay_order(
            actor=actor,
            invoice_id=invoice_id,
            number=number,
            bank=bank,
            branch=branch,
            order_date=order_date,
            amount=amount,
            scan_file_id=scan_file_id,
            request=request,
        )
    except IntegrityError as exc:  # two requests with the same pay order at the same moment
        raise _err("PAY_ORDER_DUPLICATE") from exc


def _record_pay_order(
    *,
    actor: Any,
    invoice_id: Any,
    number: str,
    bank: str,
    branch: str,
    order_date: date,
    amount: Decimal,
    scan_file_id: Any,
    request: Any,
) -> Payment:
    counter_day.assert_open(actor)
    with transaction.atomic():
        invoice = _open_invoice(invoice_id)
        payees.assert_may_record(actor, invoice)
        if Decimal(amount) != invoice.balance:
            raise _err("PAYMENT_AMOUNT_MISMATCH", expected=str(invoice.balance))
        txn = f"PO:{bank.upper()}:{number}"[:100]
        if Payment.objects.filter(channel=PayChannel.PAY_ORDER, gateway_txn_id=txn).exists():
            raise _err("PAY_ORDER_DUPLICATE")
        payment = _new_payment(
            invoice=invoice,
            channel=PayChannel.PAY_ORDER,
            amount=invoice.balance,
            actor=actor,
            status=PaymentStatus.SUCCESS,
            gateway_txn_id=txn,
            reference=number[:60],
            bank_name=bank[:100],
            bank_branch=branch[:100],
            slip_no=number[:60],
            slip_date=order_date,
            slip_file_id=_own_slip_file(actor, scan_file_id),
        )
        return apply_success(payment, txn_id=txn, paid_at=None, actor=actor, request=request)


def submit_bank_deposit(
    *,
    actor: Any,
    invoice_id: Any,
    bank_name: str,
    bank_branch: str,
    slip_no: str,
    slip_date: date,
    amount: Decimal,
    slip_file_id: Any = None,
    request: Any = None,
) -> Payment:
    """A deposit slip waits PENDING until a tax officer verifies it. Nothing is paid yet."""
    bank, slip = bank_name.strip(), slip_no.strip()
    if not bank or not slip:
        raise _err("BANK_SLIP_INCOMPLETE")
    with transaction.atomic():
        invoice = _open_invoice(invoice_id)
        if Decimal(amount) != invoice.balance:
            raise _err("PAYMENT_AMOUNT_MISMATCH", expected=str(invoice.balance))
        if Payment.objects.filter(
            invoice=invoice, channel=PayChannel.BANK, status=PaymentStatus.PENDING
        ).exists():
            raise _err("BANK_DEPOSIT_PENDING")
        txn = f"{bank.upper()}:{slip}"[:100]
        if Payment.objects.filter(channel=PayChannel.BANK, gateway_txn_id=txn).exists():
            raise _err("BANK_SLIP_DUPLICATE")
        slip_file_id = _own_slip_file(actor, slip_file_id)
        payment = _new_payment(
            invoice=invoice,
            channel=PayChannel.BANK,
            amount=Decimal(amount),
            actor=actor,
            status=PaymentStatus.PENDING,
            gateway_txn_id=txn,
            reference=slip[:60],
            bank_name=bank[:100],
            bank_branch=bank_branch.strip()[:100],
            slip_no=slip[:60],
            slip_date=slip_date,
            slip_file_id=slip_file_id,
        )
        _audit(
            actor,
            AuditAction.CREATE,
            payment,
            None,
            {"amount": str(payment.amount), "slip": slip},
            request,
        )
    return payment


def _own_slip_file(actor: Any, file_id: Any) -> Any:
    """A slip image must be a file the person recording it uploaded (never someone else's)."""
    if file_id is None:
        return None
    from apps.core.models import File

    if not File.objects.filter(pk=file_id, uploaded_by=actor).exists():
        raise _err("FILE_NOT_FOUND")
    return file_id


def verify_bank_deposit(
    *, actor: Any, payment_id: Any, approve: bool, reason: str = "", request: Any = None
) -> Payment:
    """A tax officer checks the slip against the bank: SUCCESS (the invoice is paid) or FAILED."""
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update().select_related("invoice__payee").get(pk=payment_id)
        )
        if payment.channel != PayChannel.BANK or payment.status != PaymentStatus.PENDING:
            raise _err("BANK_DEPOSIT_NOT_PENDING")
        payees.assert_may_record(actor, payment.invoice)  # only the payee's people verify its slips
        if payment.created_by_id is not None and payment.created_by_id == getattr(
            actor, "pk", None
        ):
            raise _err("BANK_SAME_PERSON")  # maker-checker: another person verifies the slip
        if approve:
            invoice = _open_invoice(payment.invoice_id)
            if Decimal(payment.amount) != invoice.balance:
                raise _err("PAYMENT_AMOUNT_MISMATCH", expected=str(invoice.balance))
            return apply_success(
                payment, txn_id=None, paid_at=None, actor=actor, request=request, verified_by=actor
            )
        if not reason.strip():
            raise _err("REASON_REQUIRED")
        payment.verified_by = actor
        payment.verified_at = timezone.now()
        # free the slip number so a corrected slip can be submitted again
        payment.gateway_txn_id = f"{payment.gateway_txn_id or ''}#R{payment.payment_no}"[:100]
        return _fail_locked(payment, code="SLIP_REJECTED", reason=reason.strip())


# ------------------------------------------------------------------ reversal


def reverse_payment(*, actor: Any, payment_id: Any, reason: str, request: Any = None) -> Payment:
    """Reverse a SUCCESS payment (``payment.reverse``): the invoice returns to UNPAID/PARTIAL, the
    paid hooks recompute (a renewal's cycle is no longer compliant) and the Mushak-6.3 is
    cancelled with the reason. The payment and its receipt stay, marked reversed."""
    if not reason.strip():
        raise _err("REASON_REQUIRED")
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if payment.status != PaymentStatus.SUCCESS:
            raise _err("PAYMENT_NOT_REVERSIBLE")
        if payment.refunds.filter(
            status__in=("REQUESTED", "APPROVED", "PAID_OUT")
        ).exists():  # a refund asked, approved or paid: settle that first (W3.2)
            raise _err("PAYMENT_NOT_REVERSIBLE")
        invoice = (
            Invoice.objects.select_for_update().select_related("payee").get(pk=payment.invoice_id)
        )
        payees.assert_may_record(actor, invoice)  # only the payee's people reverse its money
        before = {"status": payment.status}
        if payment.failure_code != "OVERPAYMENT":  # an overpayment never touched the invoice
            invoice_services.unsettle(
                invoice, amount=Decimal(payment.amount), actor=actor, request=request
            )
        payment.status = PaymentStatus.REVERSED
        payment.reversed_by = actor
        payment.reversed_at = timezone.now()
        payment.reverse_reason = reason.strip()[:300]
        payment.stamp(actor)
        payment.save()
        _audit(
            actor,
            AuditAction.UPDATE,
            payment,
            before,
            {"status": "REVERSED", "reason": reason.strip()},
            request,
        )
        events.emit(
            "payment.reversed",
            payload={"payment_id": payment.pk, "invoice_id": payment.invoice_id},
            actor=actor,
        )
    return payment


# ------------------------------------------------------------------ poller


def poll_pending(*, now: datetime | None = None) -> dict[str, int]:
    """Every 5 minutes: online payments still INITIATED/PENDING after 2 minutes are queried; those
    still without a result after 60 minutes are CANCELLED. Idempotent."""
    now = now or timezone.now()
    stats = {"queried": 0, "paid": 0, "cancelled": 0, "late": 0}
    open_ = Payment.objects.filter(
        status__in=OPEN_PAYMENT_STATUSES,
        channel__in=ONLINE_CHANNELS,
        created_at__lte=now - POLL_AFTER,
    )
    for pk in list(open_.values_list("pk", flat=True)):
        result = confirm_with_query(pk)
        stats["queried"] += 1
        if result.status == PaymentStatus.SUCCESS:
            stats["paid"] += 1
        elif result.status in OPEN_PAYMENT_STATUSES and result.created_at <= now - EXPIRE_AFTER:
            _expire(result.pk)
            stats["cancelled"] += 1
    given_up = Payment.objects.filter(
        status__in=[PaymentStatus.FAILED, PaymentStatus.CANCELLED],
        channel__in=ONLINE_CHANNELS,
        failure_code__in=POLL_LATE_CODES,
        updated_at__gte=now - LATE_WINDOW,
    ).exclude(channel=PayChannel.MOCK)
    for pk in list(given_up.values_list("pk", flat=True)):
        if confirm_with_query(pk, late=True).status == PaymentStatus.SUCCESS:
            stats["late"] += 1
    return stats


def _expire(payment_id: Any) -> None:
    with transaction.atomic():
        p = Payment.objects.select_for_update().get(pk=payment_id)
        if p.status in OPEN_PAYMENT_STATUSES:
            _fail_locked(
                p,
                code="EXPIRED",
                reason="No result from the provider within 60 minutes.",
                status=PaymentStatus.CANCELLED,
            )


# ------------------------------------------------------------------ mock gateway page


def mock_checkout_action(*, payment_no: str, outcome: str) -> Payment:
    """The mock checkout page's button: record the outcome like a provider would, and (except for
    "Delay", which the poller finds later) deliver the signed callback to ourselves."""
    from integrations.payments.mock import OUTCOMES, sign

    if settings.PAYMENT_MODE != "mock":
        raise _err("PAYMENT_CALLBACK_INVALID")
    outcome = outcome.upper()
    if outcome not in OUTCOMES:
        raise _err("PAYMENT_CALLBACK_INVALID")
    payment = Payment.objects.get(payment_no=payment_no)
    if payment.status in _TERMINAL:
        return payment
    txn = f"MOCKTXN-{payment.payment_no}"
    state = {
        "outcome": outcome,
        "txn": txn,
        "at": timezone.now().isoformat(),
        "amount": str(payment.amount),
        "currency": CURRENCY,
    }
    Payment.objects.filter(pk=payment.pk).update(
        raw_response={**(payment.raw_response or {}), "mock": state}
    )
    payment.refresh_from_db()
    if outcome != "DELAY":
        body = {"ref": payment.payment_no, "outcome": outcome, "txn": txn}
        body["sig"] = sign(payment.payment_no, outcome, txn)
        handle_callback(channel=payment.channel, body=body, headers={})
        payment.refresh_from_db()
    return payment
