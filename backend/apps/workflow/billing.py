"""Invoices of the application stage (P4.1): ``FORM`` + the one-time registration fee, paid with
the application (Rule 4(2)(c)), and the fee of a transfer or duplicate request.

Amounts are read by ``finance.invoices`` from the fee table on the invoice date; nothing here
knows a number. A fee that DSCC has not set yet is simply not billed (the request flag
``FEE_PENDING_DSCC`` says so)."""

from datetime import timedelta
from typing import Any

from django.utils import timezone

from apps.finance import invoices
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet.models import Registration

from .enums import ApplicationType
from .models import Application
from .requests import FEE_OF

APPLICATION_TYPES = (ApplicationType.NEW, ApplicationType.REGULARISE)
LIVE = (InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL, InvoiceStatus.PAID)


def application_invoice(app: Application) -> Invoice | None:
    """The live (not cancelled) invoice of the application stage, newest first."""
    return (
        Invoice.objects.filter(application=app, status__in=LIVE)
        .exclude(kind__in=(InvoiceKind.FITNESS, InvoiceKind.MANUAL, InvoiceKind.FINE))
        .order_by("-created_at")
        .first()
    )


def capacity_of(app: Application) -> int:
    """The passengers the registration fee is chosen by (the chassis seats)."""
    summary = ((app.form_data or {}).get("vehicle") or {}).get("summary") or {}
    capacity = summary.get("capacity")
    if capacity and int(capacity) > 0:
        return int(capacity)
    if app.vehicle is not None and app.vehicle.passenger_capacity > 0:
        return int(app.vehicle.passenger_capacity)
    return 4


def application_lines(app: Application) -> list[tuple[str, int]]:
    """Fee lines due now: the form fee and the registration fee, each only when it is active."""
    today = timezone.localdate()
    codes = ["FORM", invoices.registration_code(capacity_of(app))]
    # W0.2: the first plate, card and Blue Book are free; no print lines on the registration invoice
    return [(code, 1) for code in codes if invoices.billable(code, on=today)]


def fee_due(app: Application) -> bool:
    """Is there anything to pay with this application?"""
    return bool(application_lines(app))


def ensure_application_invoice(
    *, actor: Any, app: Application, payer: Any = None, request: Any = None
) -> Invoice | None:
    """The invoice of a new or regularisation application (created once). None when no fee is
    active."""
    if app.type not in APPLICATION_TYPES:
        return None
    existing = application_invoice(app)
    if existing is not None:
        return existing
    lines = application_lines(app)
    if not lines:
        return None
    return invoices.create_invoice(
        actor=actor,
        kind=InvoiceKind.APPLICATION,
        lines=lines,
        payer_person=payer or app.applicant_person,
        application=app,
        due_date=timezone.localdate() + timedelta(days=7),
        request=request,
    )


def ensure_request_invoice(
    *, actor: Any, app: Application, receipt_no: str = "", request: Any = None
) -> Invoice | None:
    """Transfer and duplicate requests: an invoice when the fee is active, else nothing (the
    application carries ``FEE_PENDING_DSCC``). A counter receipt number marks it paid."""
    code = FEE_OF.get(app.type)
    if code is None or not invoices.billable(code):
        return None
    invoice = invoices.create_invoice(
        actor=actor,
        kind=InvoiceKind.REQUEST,
        lines=[(code, 1)],
        payer_person=app.applicant_person,
        application=app,
        registration=(
            Registration.objects.filter(pk=app.registration_id).first()
            if app.registration_id
            else None
        ),
        request=request,
    )
    if receipt_no.strip():
        invoice = invoices.record_counter_payment(
            actor=actor, invoice=invoice, receipt_no=receipt_no, request=request
        )
    return invoice


def awaiting_form_fee(app: Application) -> bool:
    """An online draft the applicant confirmed: it waits for its fee (W5.1: no separate status;
    before W5.1 this was AWAITING_PAYMENT). Its invoice exists and it is still a DRAFT."""
    return app.state == "DRAFT" and application_invoice(app) is not None


def fee_cleared(app: Application) -> bool:
    """Gate ``FEE_PAID``: the application-stage invoice is paid. Nothing to pay (no active fee
    when it was submitted, so no invoice) counts as cleared."""
    invoice = application_invoice(app)
    return invoice is None or invoice.status == InvoiceStatus.PAID


def cancel_unpaid(*, actor: Any, app: Application, reason: str, request: Any = None) -> None:
    """A withdrawn application: its unpaid invoices are cancelled (paid ones stay for P4.3)."""
    for invoice in Invoice.objects.filter(application=app, status=InvoiceStatus.UNPAID):
        invoices.cancel_invoice(actor=actor, invoice=invoice, reason=reason, request=request)
