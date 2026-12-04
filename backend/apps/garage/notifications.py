"""What the garage and charging point licence module tells the applicant (X7.1).

Three SMS events: the application fee is due, the officer returned the application and the
application was approved (the site visit comes next; the licence itself is X7.2's event). The
events are emitted from the module's own places, so the generic workflow events keep their own
meaning.

The context values hold the application number, the fee and the reason — never a NID, a mobile
number or an address (the notify catalogue's rule).
"""

from typing import Any

from apps.core import events

FEE_DUE = "garage.fee_due"
RETURNED = "garage.returned"
APPROVED = "garage.approved"

# the fee code of the application (paid before the form opens)
FEE_CODE = "GAR_APP"
# the policy step that verifies the application (X7.1: its approval is what the applicant is told)
VERIFICATION_STEP = "VERIFICATION"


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
    comes next. Only the verification step of a garage application counts — the site visit's own
    decision is X7.2's business.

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
