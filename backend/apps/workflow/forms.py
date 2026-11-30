"""Buy Form (W5.2): the form fee, the application number and the receipt.

An application starts as a DRAFT with its basic details and an invoice for the form fee (``FORM``).
The application number (``APP-YYYY-NNNNNN``) is issued only when that fee is paid, or marked paid
by the permission ``form.mark_legacy_paid`` for a paper form sold before the system, and the
application becomes FORM_BOUGHT: from then on the applicant fills in Form-1 (W5.3) and submits it.

* Online: the citizen pays the invoice on the payment page; the paid hook issues the number.
* Counter and pay order: an operator of DSCC records the money (``finance.payments``), the same
  hook issues the number.
* Legacy: no money in the system, a zero-amount ``FormPurchase`` with source LEGACY, a required
  remark and the flag ``FORM_FEE_OUTSIDE_SYSTEM`` (reported).

Amounts are never written here: the invoice takes them from the fee table.
"""

import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core import audit, events, language, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.finance import payments
from apps.finance.enums import FeeCode, InvoiceStatus, PayChannel, PaymentStatus
from apps.finance.models import Invoice, Payment, Receipt
from apps.iam.contact import ContactError, normalise_mobile

from . import billing, transitions
from .enums import (
    DRAFT_STATES,
    STICKY_FLAGS,
    ApplicationKind,
    ApplicationState,
    Channel,
    EventType,
    Flag,
    FormSource,
)
from .models import Application, FormPurchase

logger = logging.getLogger(__name__)

BASIC_KEYS = ("name_bn", "name_en", "mobile", "email")
LEGACY_PERMISSION = "form.mark_legacy_paid"


# ------------------------------------------------------------------ basic details


def clean_basic(data: dict[str, Any] | None) -> dict[str, str]:
    """The basic details saved with a draft: the buyer's name (at least one language), a mobile
    number and an optional email. No NID here: the owner is entered in Form-1 (W5.3)."""
    raw = {k: str((data or {}).get(k) or "").strip() for k in BASIC_KEYS}
    if not raw["name_bn"] and not raw["name_en"]:
        raise BusinessRuleError.from_code("FORM_BASIC_NAME_REQUIRED")
    if language.violates(raw["name_bn"]):  # the Bangla rule (W5.3)
        raise BusinessRuleError.from_code("BANGLA_ONLY", data={"field": "name_bn"})
    try:
        raw["mobile"] = normalise_mobile(raw["mobile"])
    except ContactError:
        raise BusinessRuleError.from_code("FORM_BASIC_MOBILE_INVALID") from None
    if raw["email"] and ("@" not in raw["email"] or len(raw["email"]) > 254):
        raise BusinessRuleError.from_code("FORM_BASIC_EMAIL_INVALID")
    return raw


def basic_of(app: Application) -> dict[str, str]:
    return dict((app.form_data or {}).get("basic") or {})


def _store_basic(app: Application, basic: dict[str, str]) -> None:
    form = dict(app.form_data or {})
    form["basic"] = basic
    app.form_data = form


# ------------------------------------------------------------------ start


def _kind_of(type: str) -> str:
    from .enums import KIND_OF_TYPE

    return KIND_OF_TYPE.get(type, ApplicationKind.NEW_REGISTRATION)


def start_form(
    *,
    actor: Any,
    type: str,
    channel: str,
    basic: dict[str, Any],
    applicant: Any = None,
    request: Any = None,
) -> Application:
    """A DRAFT with its basic details and the invoice of the form fee. When no form fee is active
    (DSCC has not set it, or it is zero) nothing is to be paid and the number is issued at once."""
    if type not in billing.APPLICATION_TYPES:
        raise BusinessRuleError.from_code("APPLICATION_TYPE_INVALID")
    details = clean_basic(basic)
    with transaction.atomic():
        app = Application(
            application_no="",
            type=type,
            kind=_kind_of(type),
            channel=Channel(channel),
            state=ApplicationState.DRAFT,
            applicant_person=applicant,
            assisted_by=actor
            if getattr(actor, "pk", None) and channel == Channel.COUNTER
            else None,
            form_data={"schema_version": 1, "valid": {}, "basic": details},
        )
        app.stamp(actor)
        app.save()
        from .services import record_event

        record_event(application=app, event=EventType.CREATED, actor=actor, data={"type": type})
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="workflow.application",
            entity_id=app.pk,
            after={"type": type, "channel": channel, "state": app.state},
            request=request,
        )
        invoice = billing.ensure_form_invoice(actor=actor, app=app, request=request)
        if invoice is None:  # no fee is active: nothing to wait for
            _issue(
                app,
                source=FormSource.ONLINE if channel == Channel.ONLINE else FormSource.COUNTER,
                actor=actor,
            )
    return app


def update_basic(
    *, actor: Any, application: Application, basic: dict[str, Any], request: Any = None
) -> Application:
    """Change the basic details of a draft or a bought form (until Form-1 is submitted)."""
    details = clean_basic(basic)
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        # a submitted request waiting for its fee is DRAFT too, but it cannot be edited
        if app.state not in DRAFT_STATES or app.submitted_at is not None:
            raise BusinessRuleError.from_code("APPLICATION_NOT_DRAFT")
        before = basic_of(app)
        _store_basic(app, details)
        app.stamp(actor)
        app.save(update_fields=["form_data", "updated_at", "updated_by"])
        _refresh_receipt(billing.form_invoice(app))  # the payer name on the receipt
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application_basic",
            entity_id=app.pk,
            before={k: bool(v) for k, v in before.items()},  # only which fields were set
            after={k: bool(v) for k, v in details.items()},
            request=request,
        )
    return app


# ------------------------------------------------------------------ number on payment


def _source_of(invoice: Invoice) -> str:
    """How the invoice was paid: the channel of its last successful payment."""
    payment = (
        Payment.objects.filter(invoice=invoice, status=PaymentStatus.SUCCESS)
        .order_by("-created_at")
        .first()
    )
    if payment is None:
        return FormSource.ONLINE
    if payment.channel in (PayChannel.COUNTER, PayChannel.BANK):  # a bank deposit is a counter
        return FormSource.COUNTER
    if payment.channel == PayChannel.PAY_ORDER:
        return FormSource.PAY_ORDER
    return FormSource.ONLINE


def valid_until(today: date) -> date | None:
    days = int(settings_store.get_value("FORM_EXPIRY_DAYS", default=0) or 0)
    return today + timedelta(days=days) if days > 0 else None


def _issue(
    app: Application,
    *,
    source: str,
    actor: Any,
    invoice: Invoice | None = None,
    remark: str = "",
) -> Application:
    """Issue the application number, record how the form was bought and open Form-1. The caller
    holds the application row lock."""
    from .services import number_for, record_event

    if app.application_no or FormPurchase.objects.filter(application=app).exists():
        return app  # issued already: a second payment event never gives a second number
    now = timezone.now()
    app.application_no = number_for(app.kind)
    app.stamp(actor)
    app.save(update_fields=["application_no", "updated_at", "updated_by"])
    purchase = FormPurchase(
        application=app,
        source=source,
        amount=invoice.total if invoice is not None else Decimal("0"),
        invoice=invoice,
        remark=remark,
        bought_at=now,
        valid_until=valid_until(timezone.localdate(now)),
    )
    purchase.stamp(actor)
    purchase.save()
    if source == FormSource.LEGACY and Flag.FORM_FEE_OUTSIDE_SYSTEM not in app.flags:
        app.flags = [*app.flags, Flag.FORM_FEE_OUTSIDE_SYSTEM]
        app.save(update_fields=["flags", "updated_at"])
    transitions.set_state(app, ApplicationState.FORM_BOUGHT, actor=actor, note=source)
    record_event(
        application=app,
        event=EventType.FORM_BOUGHT,
        actor=actor,
        data={"source": source, "application_no": app.application_no},
    )
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="workflow.form_purchase",
        entity_id=purchase.pk,
        after={
            "application_no": app.application_no,
            "source": source,
            "amount": str(purchase.amount),
            "legacy_remark": bool(remark),
        },
    )
    _refresh_receipt(invoice)  # made before the number existed
    _prepare_form1(app)
    events.emit(
        "form.bought",
        payload={"application_id": app.pk, "source": source},
        actor=actor if getattr(actor, "pk", None) else None,
    )
    return app


def _refresh_receipt(invoice: Invoice | None) -> None:
    """The receipt PDF of the form fee carries the application number and the buyer: drop the
    stored copy so it is made again with the current data."""
    if invoice is not None:
        Receipt.objects.filter(payment__invoice=invoice).update(file=None)


def _prepare_form1(app: Application) -> None:
    """An online applicant is the owner of the form they bought: store that step now so the
    stepper shows it done (as the wizard always did). A failure here never blocks the purchase."""
    if app.channel != Channel.ONLINE or not app.applicant_person_id or app.created_by is None:
        return
    from .services import save_step

    try:
        with transaction.atomic():
            save_step(actor=app.created_by, application=app, step="owner", data={})
    except Exception:
        logger.exception("owner step not prepared for application %s", app.pk)


def on_invoice_paid(invoice: Invoice) -> None:
    """Finance paid hook: the form-fee invoice of a DRAFT was paid, so the number is issued. It
    runs inside the payment's transaction and must never undo the payment: the work is in a
    savepoint, and a failure logs ``application.form_number_failed`` for a retry
    (``retry_number``)."""
    if invoice.status != InvoiceStatus.PAID or invoice.application_id is None:
        return
    if not invoice.lines.filter(code=FeeCode.FORM).exists():
        return
    try:
        with transaction.atomic():
            app = Application.objects.select_for_update().get(pk=invoice.application_id)
            if app.state != ApplicationState.DRAFT:
                return
            _issue(app, source=_source_of(invoice), actor=None, invoice=invoice)
    except Exception as exc:
        logger.exception("form number not issued for invoice %s", invoice.pk)
        events.emit(
            "application.form_number_failed",
            payload={
                "application_id": str(invoice.application_id),
                "invoice_id": str(invoice.pk),
                "code": getattr(exc, "code", type(exc).__name__),
            },
            actor=None,
        )


def retry_number(*, actor: Any, application: Application) -> Application:
    """Issue the number of a draft whose form fee is paid but whose number failed (see the event
    above)."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        invoice = billing.form_invoice(app)
        if app.state != ApplicationState.DRAFT or invoice is None:
            raise BusinessRuleError.from_code("FORM_FEE_NOT_DUE")
        if invoice.status != InvoiceStatus.PAID:
            raise BusinessRuleError.from_code("FORM_FEE_NOT_PAID")
        return _issue(app, source=_source_of(invoice), actor=actor, invoice=invoice)


# ------------------------------------------------------------------ counter and pay order


def sell_at_counter(
    *,
    actor: Any,
    application: Application,
    method: str,
    receipt_no: str = "",
    pay_order: dict[str, Any] | None = None,
    request: Any = None,
) -> Application:
    """An operator of DSCC takes the form fee: cash with the paper receipt number, or a pay order
    (number, bank, branch, date). The payee rules, the open counter day and the permissions are
    those of ``finance.payments``; the paid hook then issues the number."""
    invoice = billing.form_invoice(application)
    if invoice is None or application.state != ApplicationState.DRAFT:
        raise BusinessRuleError.from_code("FORM_FEE_NOT_DUE")
    if invoice.status == InvoiceStatus.PAID:
        raise BusinessRuleError.from_code("FORM_ALREADY_BOUGHT")
    if method == FormSource.COUNTER:
        if not receipt_no.strip():
            raise BusinessRuleError.from_code("RECEIPT_REQUIRED")
        if Payment.objects.filter(
            channel=PayChannel.COUNTER,
            reference=receipt_no.strip()[:60],
            status=PaymentStatus.SUCCESS,
            invoice__lines__code=FeeCode.FORM,
        ).exists():  # one paper receipt, one form
            raise BusinessRuleError.from_code("RECEIPT_DUPLICATE")
        payments.record_cash(
            actor=actor,
            invoice_id=invoice.pk,
            amount=Decimal(invoice.balance),
            reference=receipt_no.strip(),
            request=request,
        )
    elif method == FormSource.PAY_ORDER:
        order = pay_order or {}
        payments.record_pay_order(
            actor=actor,
            invoice_id=invoice.pk,
            order_no=str(order.get("order_no", "")),
            bank_name=str(order.get("bank_name", "")),
            bank_branch=str(order.get("bank_branch", "")),
            order_date=order.get("order_date") or timezone.localdate(),
            amount=Decimal(invoice.balance),
            scan_file_id=order.get("scan_file_id"),
            request=request,
        )
    else:
        raise BusinessRuleError.from_code("FORM_METHOD_INVALID")
    return Application.objects.get(pk=application.pk)


# ------------------------------------------------------------------ legacy paper forms


def mark_legacy_paid(
    *,
    actor: Any,
    type: str,
    basic: dict[str, Any],
    remark: str,
    request: Any = None,
) -> Application:
    """A paper form sold before the system: the officer with ``form.mark_legacy_paid`` creates the
    application with its number, the required remark and the flag FORM_FEE_OUTSIDE_SYSTEM. No
    money is recorded (a zero-amount purchase with source LEGACY), so revenue is unaffected; the
    forms are listed in the report ``forms-outside-system``."""
    from apps.core.permissions import user_has_permission

    if not user_has_permission(actor, LEGACY_PERMISSION):
        raise BusinessRuleError(
            "PERMISSION_DENIED",
            "এই কাজের অনুমতি নেই।",
            "You do not have permission for this.",
            status=403,
        )
    text = (remark or "").strip()
    if len(text) < 5:
        raise BusinessRuleError.from_code("LEGACY_REMARK_REQUIRED")
    details = clean_basic(basic)
    if type not in billing.APPLICATION_TYPES:
        raise BusinessRuleError.from_code("APPLICATION_TYPE_INVALID")
    with transaction.atomic():
        app = Application(
            application_no="",
            type=type,
            kind=_kind_of(type),
            channel=Channel.COUNTER,
            state=ApplicationState.DRAFT,
            assisted_by=actor,
            form_data={"schema_version": 1, "valid": {}, "basic": details},
        )
        app.stamp(actor)
        app.save()
        from .services import record_event

        record_event(
            application=app,
            event=EventType.CREATED,
            actor=actor,
            data={"type": type, "legacy": True},
        )
        _issue(app, source=FormSource.LEGACY, actor=actor, remark=text[:1000])
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="workflow.application",
            entity_id=app.pk,
            after={"type": type, "channel": Channel.COUNTER, "legacy": True},
            request=request,
        )
    return app


# ------------------------------------------------------------------ expiry


def expire_forms(today: date | None = None) -> int:
    """Daily job: a bought form whose Form-1 was not submitted by ``valid_until`` is cancelled
    (history kept). Nothing happens while the setting ``FORM_EXPIRY_DAYS`` is 0."""
    today = today or timezone.localdate()
    expired = 0
    rows = (
        FormPurchase.objects.filter(
            application__state=ApplicationState.FORM_BOUGHT,
            application__submitted_at__isnull=True,
            valid_until__isnull=False,
            valid_until__lt=today,
        )
        .values_list("application_id", flat=True)
        .distinct()
    )
    for app_id in list(rows):
        with transaction.atomic():
            app = Application.objects.select_for_update().get(pk=app_id)
            if app.state != ApplicationState.FORM_BOUGHT or app.submitted_at is not None:
                continue
            transitions.set_state(app, ApplicationState.CANCELLED, note="form expired")
            audit.record(
                actor=None,
                action=AuditAction.CANCEL,
                entity="workflow.application",
                entity_id=app.pk,
                before={"state": ApplicationState.FORM_BOUGHT},
                after={"state": ApplicationState.CANCELLED, "reason": "FORM_EXPIRED"},
            )
            events.emit("form.expired", payload={"application_id": app.pk}, actor=None)
            expired += 1
    return expired


def purchase_summary(app: Application) -> dict[str, Any] | None:
    """How the form was bought, for the screens: source, amount, day, validity and the payment
    and receipt behind it (none for a legacy paper form)."""
    purchase = FormPurchase.objects.filter(application=app).select_related("invoice").first()
    if purchase is None:
        return None
    payment = None
    if purchase.invoice_id:
        payment = (
            Payment.objects.filter(invoice_id=purchase.invoice_id, status=PaymentStatus.SUCCESS)
            .select_related("receipt")
            .order_by("-created_at")
            .first()
        )
    receipt = getattr(payment, "receipt", None) if payment else None
    return {
        "source": purchase.source,
        "amount": f"{purchase.amount:.2f}",
        "bought_at": purchase.bought_at,
        "valid_until": purchase.valid_until,
        "invoice_id": str(purchase.invoice_id) if purchase.invoice_id else None,
        "payment_no": payment.payment_no if payment else None,
        "receipt_id": str(receipt.pk) if receipt else None,
        "receipt_no": receipt.receipt_no if receipt else None,
        "legacy": purchase.source == FormSource.LEGACY,
    }


def outside_system_rows(user: Any) -> Any:
    """The legacy purchases the user may see, newest first (the report ``forms-outside-system``):
    all of them for all-zone scope, otherwise the user's own and those in their zones."""
    from apps.iam.enums import ScopeType
    from apps.iam.selectors import effective_access

    # the report has its own rule: a legacy form has no zone until Form-1 is filled in
    access = effective_access(user)
    scopes = [
        s
        for code in ("report.operations", LEGACY_PERMISSION, "page.reports")
        for s in access.scopes_for(code)
    ]
    rows = FormPurchase.objects.filter(source=FormSource.LEGACY)
    if not any(s.type == ScopeType.ALL for s in scopes):
        zone_ids = [i for s in scopes if s.type == ScopeType.OP_ZONE for i in s.ids]
        rows = rows.filter(Q(created_by=user) | Q(application__op_zone_id__in=zone_ids))
    return rows.select_related("application", "created_by").order_by("-bought_at")


def outside_system_row(purchase: FormPurchase) -> dict[str, Any]:
    from apps.core import pii

    app = purchase.application
    basic = basic_of(app)
    by = purchase.created_by
    return {
        "application_id": str(app.pk),
        "application_no": app.application_no,
        "state": app.state,
        "type": app.type,
        "buyer_name_bn": basic.get("name_bn", ""),
        "buyer_name_en": basic.get("name_en", ""),
        "buyer_mobile": pii.mask_mobile(basic.get("mobile", "")),
        "remark": purchase.remark,
        "marked_at": purchase.bought_at,
        "marked_by": (by.full_name_en or by.full_name_bn) if by else "",
    }


def keeps_flags(existing: list[str], computed: list[str]) -> list[str]:
    """The flags after the wizard re-validates: the ones the form decides plus those an action set
    (``STICKY_FLAGS``) that the form never removes."""
    return [*computed, *(f for f in existing if f in STICKY_FLAGS and f not in computed)]
