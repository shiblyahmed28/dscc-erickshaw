"""The registration-fee stage's deadline (W7.1): the invoice's due date, one reminder and the
automatic cancellation, all from DSCC settings (``REG_FEE_DEADLINE_DAYS``,
``REG_FEE_REMINDER_DAYS``, ``REG_FEE_AUTO_CANCEL``). With a deadline of 0 days nothing here acts.
Paying starts the 30-working-day decision clock (``engine.start_clock``), a different thing.
"""

import logging
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, settings_store
from apps.core.enums import AuditAction
from apps.finance.enums import OPEN_PAYMENT_STATUSES, InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet import chassis_services

from . import billing, engine, transitions
from .enums import ApplicationState
from .models import Application

logger = logging.getLogger(__name__)


def deadline_days() -> int:
    return int(settings_store.get_value("REG_FEE_DEADLINE_DAYS", default=0) or 0)


def due_date_for(today: date | None = None) -> date | None:
    """The day the fee must be paid by when the stage opens today (None: no deadline)."""
    days = deadline_days()
    return (today or timezone.localdate()) + timedelta(days=days) if days > 0 else None


def waiting(app: Application) -> Invoice | None:
    """The unpaid registration-fee invoice of an application at the fee stage (with a due date)."""
    if app.state != ApplicationState.REGISTRATION_FEE_DUE:
        return None
    return (
        Invoice.objects.filter(
            application=app,
            status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL),
            lines__code__startswith="REG_",
            due_date__isnull=False,
        )
        .order_by("-created_at")
        .first()
    )


def _remind(app: Application, invoice: Invoice, today: date) -> None:
    claimed = Application.objects.filter(pk=app.pk, reg_fee_reminded_on__isnull=True).update(
        reg_fee_reminded_on=today
    )
    if not claimed:
        return
    try:  # one reminder per application, claimed with a conditional update
        events.emit(
            "application.reg_fee_due_soon",
            payload={
                "application_id": str(app.pk),
                "invoice_id": str(invoice.pk),
                "due_on": invoice.due_date.isoformat() if invoice.due_date else "",
                "days_left": (invoice.due_date - today).days if invoice.due_date else 0,
            },
        )
    except Exception:
        # the reminder was not sent: give the claim back so the next run tries again
        Application.objects.filter(pk=app.pk).update(reg_fee_reminded_on=None)
        raise


def cancel_for_deadline(app_id: Any, today: date) -> bool:
    """Cancel an application whose registration fee was not paid by its due date (history kept:
    the application, its steps and its invoices stay; the unpaid invoice is cancelled and the
    chassis is freed). False when it was paid or moved on in the meantime."""
    with transaction.atomic():
        # lock order of a payment: the invoice first, then the application (its paid hook)
        list(
            Invoice.objects.select_for_update()
            .filter(application_id=app_id, status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL))
            .values_list("pk", flat=True)
        )
        app = Application.objects.select_for_update().get(pk=app_id)
        invoice = waiting(app)
        # a part-paid invoice holds the applicant's money: an officer decides, never the job
        if (
            invoice is None
            or invoice.due_date is None
            or today <= invoice.due_date
            or invoice.status != InvoiceStatus.UNPAID
        ):
            return False
        # a payment still on its way (bank slip, pay order, online) must be settled first: a
        # cancelled invoice would turn its success into an unrefundable overpayment
        if invoice.payments.filter(status__in=OPEN_PAYMENT_STATUSES).exists():
            return False
        engine.cancel_workflow(app)
        transitions.set_state(
            app, ApplicationState.CANCELLED, note="registration fee not paid by the deadline"
        )
        billing.cancel_unpaid(actor=None, app=app, reason="registration fee deadline passed")
        chassis_services.release_for_application(actor=None, application_id=app.pk)
        audit.record(
            actor=None,
            action=AuditAction.CANCEL,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": ApplicationState.REGISTRATION_FEE_DUE},
            after={
                "state": ApplicationState.CANCELLED,
                "reason": "REG_FEE_DEADLINE",
                "due_on": invoice.due_date.isoformat(),
            },
        )
        events.emit(
            "application.reg_fee_cancelled",
            payload={"application_id": str(app.pk), "due_on": invoice.due_date.isoformat()},
        )
    return True


def run(today: date | None = None) -> dict[str, int]:
    """Daily: remind once ``REG_FEE_REMINDER_DAYS`` before the due date, cancel after it when
    ``REG_FEE_AUTO_CANCEL`` is on. Idempotent."""
    day = today or timezone.localdate()
    if deadline_days() <= 0:
        return {"reminded": 0, "cancelled": 0}
    lead = int(settings_store.get_value("REG_FEE_REMINDER_DAYS", default=0) or 0)
    auto = bool(settings_store.get_value("REG_FEE_AUTO_CANCEL", default=False))
    reminded = cancelled = 0
    candidates = Application.objects.filter(state=ApplicationState.REGISTRATION_FEE_DUE)
    for app in candidates:
        invoice = waiting(app)
        if invoice is None or invoice.due_date is None:
            continue
        if day > invoice.due_date:
            if auto:
                try:  # one application that cannot be cancelled never stops the rest
                    if cancel_for_deadline(app.pk, day):
                        cancelled += 1
                except Exception:
                    logger.exception("registration-fee cancel of %s failed", app.pk)
        elif lead > 0 and (invoice.due_date - day).days <= lead and app.reg_fee_reminded_on is None:
            _remind(app, invoice, day)
            reminded += 1
    return {"reminded": reminded, "cancelled": cancelled}
