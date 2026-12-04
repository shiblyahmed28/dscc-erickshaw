"""What the garage and charging point licence module tells the applicant (X7.1, X7.2).

Five SMS events: the application fee is due, the officer returned the application, the
application was approved (the site visit comes next), the **licence fee** is due (after the CRO's
decision) and the **licence was issued** (REVISION_X §9 lists "licence issued" as a key event).
The events are emitted from the module's own places, so the generic workflow events keep their own
meaning.

The context values hold the application number, the fee, the licence number and the reason —
never a NID, a mobile number or an address (the notify catalogue's rule).
"""

from typing import Any

from apps.core import events

FEE_DUE = "garage.fee_due"
RETURNED = "garage.returned"
APPROVED = "garage.approved"
# X7.2: the licence fee (after the CRO's decision) and the licence itself
LICENCE_FEE_DUE = "garage.licence_fee_due"
LICENCE_ISSUED = "garage.licence_issued"

# the fee code of the application (paid before the form opens)
FEE_CODE = "GAR_APP"
# the policy step that verifies the application (X7.1: its approval is what the applicant is told)
VERIFICATION_STEP = "VERIFICATION"
# the policy step of the CRO's decision (X7.2: after it the licence fee is due)
DECISION_STEP = "DECISION"
# the fee codes of the licence fee (the invoice carries ``GAR_LIC`` and/or ``CHG_LIC``)
LICENCE_FEE_CODES = ("GAR_LIC", "CHG_LIC")


def emit_fee_due(*, application: Any, amount: Any = "", actor: Any = None) -> None:
    """The application fee has been invoiced: the applicant is told what to pay."""
    events.emit(
        FEE_DUE,
        payload={
            "application_id": application.pk,
            "fee_code": FEE_CODE,
            "amount": str(amount or ""),
        },
        actor=actor,
    )


def emit_returned(*, application: Any, reason: str, actor: Any = None) -> None:
    """The officer returned the application: the applicant is told why."""
    events.emit(
        RETURNED,
        payload={"application_id": application.pk, "reason": reason.strip()},
        actor=actor,
    )


def emit_approved(*, application: Any, actor: Any = None) -> None:
    """The application passed the verification: the site visit comes next."""
    events.emit(APPROVED, payload={"application_id": application.pk}, actor=actor)


def emit_licence_fee_due(*, application: Any, amount: Any = "", actor: Any = None) -> None:
    """The CRO approved the application: the licence fee is due. The applicant is told what to
    pay and for which licence."""
    from . import kinds

    codes = kinds.fee_codes(application)
    events.emit(
        LICENCE_FEE_DUE,
        payload={
            "application_id": application.pk,
            "fee_code": ",".join(codes),
            "amount": str(amount or ""),
        },
        actor=actor,
    )


def emit_licence_issued(*, application: Any, licence: Any, actor: Any = None) -> None:
    """The licence is issued: the applicant is told the number and the last valid day.

    The values hold the licence number and the day it is valid until — never a NID, a mobile
    number or an address (the notify catalogue's rule)."""
    events.emit(
        LICENCE_ISSUED,
        payload={
            "application_id": application.pk,
            "licence_id": str(licence.pk),
            "licence_no": licence.licence_no,
            "valid_until": licence.valid_until.isoformat() if licence.valid_until else "",
        },
        actor=actor,
    )


@events.subscriber("invoice.created", asynchronous=True)
def on_invoice_created(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """The application fee has been raised: the applicant is told what to pay. The invoice of
    any other fee, and of any other application, is left alone."""
    from apps.finance.models import Invoice
    from apps.workflow.models import Application

    invoice_id = payload.get("invoice_id")
    if not invoice_id:
        return
    invoice = Invoice.objects.filter(pk=invoice_id).first()
    if invoice is None or not invoice.lines.filter(code=FEE_CODE).exists():
        return
    if not invoice.application_id:
        return
    app = Application.objects.filter(pk=invoice.application_id).first()
    if app is None or app.type != "GARAGE_LICENCE":
        return
    emit_fee_due(application=app, amount=invoice.total)


@events.subscriber("application.returned", asynchronous=True)
def on_application_returned(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """The officer returned the application: the applicant is told why. The reason is the note of
    the last state change (the workflow's own event carries none)."""
    from apps.workflow.models import Application

    application_id = payload.get("application_id")
    if not application_id:
        return
    app = Application.objects.filter(pk=application_id).first()
    if app is None or app.type != "GARAGE_LICENCE":
        return
    history = app.status_history.order_by("-at", "-id").first()
    emit_returned(application=app, reason=(history.note if history else "") or "")


@events.subscriber("task.approved", asynchronous=True)
def on_task_approved(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """The verification is done: the applicant is told the application passed and the site visit
    comes next. Only the verification step of a garage application counts.

    The workflow's event carries the step number, not its code, so the step is read back from the
    application.
    """
    from apps.workflow.models import Application

    application_id = payload.get("application_id")
    step_no = payload.get("step_no")
    if not application_id or step_no is None:
        return
    app = Application.objects.filter(pk=application_id).first()
    if app is None or app.type != "GARAGE_LICENCE":
        return
    step = app.workflow_steps.filter(step_no=step_no).first()
    if step is None or step.code != VERIFICATION_STEP:
        return
    emit_approved(application=app)


@events.subscriber("invoice.created", asynchronous=True)
def on_licence_fee_invoiced(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """The licence fee has been invoiced (after the CRO's decision): the applicant is told what to
    pay. The invoice of any other fee, and of any other application, is left alone."""
    from apps.finance.models import Invoice
    from apps.workflow.models import Application

    invoice_id = payload.get("invoice_id")
    if not invoice_id:
        return
    invoice = Invoice.objects.filter(pk=invoice_id).first()
    if invoice is None or not invoice.lines.filter(code__in=LICENCE_FEE_CODES).exists():
        return
    if not invoice.application_id:
        return
    app = Application.objects.filter(pk=invoice.application_id).first()
    if app is None or app.type != "GARAGE_LICENCE":
        return
    emit_licence_fee_due(application=app, amount=invoice.total)
