"""What the driving licence module tells the applicant (X6.1, X6.2, X6.3; REVISION_X §9).

Six SMS events: the learner fee is due, the officer returned the application, the learner permit
was issued, the exam result (X6.2), the driving licence fee is due and the driving licence issued
(X6.3). The events are emitted from the module's own places (the payment stage of the chain, the
officer's return, the issue and the exam), so the generic workflow events keep their own meaning.

The context values hold the application number, the fee, the permit number, the reason and the
exam result — never a NID, a mobile number or an address (the notify catalogue's rule).
"""

from typing import Any

from apps.core import events

FEE_DUE = "driving.fee_due"
RETURNED = "driving.returned"
APPROVED = "driving.approved"
EXAM_RESULT = "driving.exam_result"
LICENCE_FEE_DUE = "driving.licence_fee_due"
LICENCE_ISSUED = "driving.licence_issued"

# the fee code of the learner permit (the chain's payment stage)
FEE_CODE = "DL_LEARNER"
# the fee code of the driving licence (the chain's second payment stage, X6.3)
LICENCE_FEE_CODE = "DL_LIC"


def emit_fee_due(*, application: Any, amount: Any = "", actor: Any = None) -> None:
    """The learner fee has been invoiced: the applicant is told what to pay."""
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
    """The learner permit is issued: the applicant is told the number and the validity."""
    events.emit(APPROVED, payload={"application_id": application.pk}, actor=actor)


def emit_exam_result(*, application: Any, attempt: Any, actor: Any = None) -> None:
    """The exam is over: the applicant is told how it went and when they may come again.

    The exam result is an SMS key event (REVISION_X §9). The values hold the outcome, the attempt
    number and the day the next attempt may be taken — never a NID, a mobile number or an address.
    """
    events.emit(
        EXAM_RESULT,
        payload={
            "application_id": application.pk,
            "attempt_id": str(attempt.pk),
            "outcome": str(attempt.outcome),
            "attempt_no": attempt.attempt_no,
        },
        actor=actor,
    )


def emit_licence_issued(*, application: Any, licence: Any, actor: Any = None) -> None:
    """The driving licence is issued: the applicant is told the number and the validity.

    The driving licence issued is an SMS key event (REVISION_X §9 lists "licence issued"). The
    values hold the licence number and the day it is valid until — never a NID, a mobile number
    or an address.
    """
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


def emit_licence_fee_due(*, application: Any, amount: Any = "", actor: Any = None) -> None:
    """The driving licence fee has been invoiced: the applicant is told what to pay."""
    events.emit(
        LICENCE_FEE_DUE,
        payload={
            "application_id": application.pk,
            "fee_code": LICENCE_FEE_CODE,
            "amount": str(amount or ""),
        },
        actor=actor,
    )


@events.subscriber("invoice.created", asynchronous=True)
def on_invoice_created(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """A fee of the driving chain has been raised: the applicant is told what to pay. The
    invoice of any other fee, and of any other application, is left alone.

    X6.3 adds the driving licence fee (``DL_LIC``), invoiced by the chain's second payment
    stage once the exam is passed.
    """
    from apps.finance.models import Invoice
    from apps.workflow.models import Application

    invoice_id = payload.get("invoice_id")
    if not invoice_id:
        return
    invoice = Invoice.objects.filter(pk=invoice_id).first()
    if invoice is None or not invoice.lines.filter(code__in=(FEE_CODE, LICENCE_FEE_CODE)).exists():
        return
    if not invoice.application_id:
        return
    app = Application.objects.filter(pk=invoice.application_id).first()
    if app is None or app.type != "DRIVING_LICENCE":
        return
    if invoice.lines.filter(code=LICENCE_FEE_CODE).exists():
        emit_licence_fee_due(application=app, amount=invoice.total)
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
    if app is None or app.type != "DRIVING_LICENCE":
        return
    history = app.status_history.order_by("-at", "-id").first()
    emit_returned(application=app, reason=(history.note if history else "") or "")
