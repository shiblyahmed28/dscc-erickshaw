"""What a reversed payment does to the application it paid for (finance reversed hook).

* **Registration fee** reversed while the application waits for DSCC (verification or final
  approval): the fee stage opens again and the later steps wait; the application is "Registration
  fee due" and its open tasks are closed, so nobody decides on a fee that was taken back. Paying
  again continues the chain; the 30-working-day clock is stopped and starts again from the day of
  the new payment (the human, 2026-12-22).
* **Licence application, renewal or licence fee** reversed (X10.3 audit, X3.2): the
  application is flagged ``APP_FEE_REVERSED`` for the officers and the licence is not issued or
  renewed until the fee is paid again (``licence_apps.assert_fees_stand``). The steps are not
  wound back: the officers see the flag and the issue refuses.
* **Form fee** reversed: a bought form that was not submitted yet is cancelled (the number is
  not kept); a submitted application keeps going but is flagged ``FORM_FEE_REVERSED`` for the
  officers.

It runs inside the reversal transaction (invoice lock first, then the application), like the paid
hooks, and never raises: a failure is logged and announced, the reversal itself stands.
"""

import logging

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.finance.enums import FeeCode, InvoiceStatus
from apps.finance.models import Invoice

from . import engine, transitions
from .enums import (
    LICENCE_TYPES,
    OPEN_TASK_STATUSES,
    ApplicationState,
    Flag,
    StageKind,
    StepStatus,
    TaskStatus,
)
from .models import Application

logger = logging.getLogger(__name__)

REG_FEE_RUNNING = (
    ApplicationState.REGISTRATION_FEE_PAID,
    ApplicationState.UNDER_DSCC_VERIFICATION,
    ApplicationState.AWAITING_FINAL_APPROVAL,
)


def on_invoice_reversed(invoice: Invoice) -> None:
    if invoice.application_id is None or invoice.status == InvoiceStatus.PAID:
        return
    try:
        with transaction.atomic():  # a savepoint: the reversal never fails because of this
            app = Application.objects.select_for_update().get(pk=invoice.application_id)
            if invoice.lines.filter(code__startswith="REG_").exists():
                _registration_fee(app, invoice)
            elif invoice.lines.filter(code=FeeCode.FORM).exists():
                _form_fee(app, invoice)
            elif app.type in LICENCE_TYPES:
                _licence_fee(app, invoice)
    except Exception:
        logger.exception("reversal of invoice %s not applied to its application", invoice.pk)
        events.emit(
            "application.stage_resume_failed",
            payload={
                "application_id": str(invoice.application_id),
                "invoice_id": str(invoice.pk),
                "code": "REVERSAL_NOT_APPLIED",
            },
            actor=None,
        )


def _registration_fee(app: Application, invoice: Invoice) -> None:
    if app.state not in REG_FEE_RUNNING:
        return
    step = app.workflow_steps.filter(
        stage_kind=StageKind.PAYMENT, invoice=invoice, status=StepStatus.DONE
    ).first()
    if step is None:
        return
    now = timezone.now()
    later = app.workflow_steps.filter(step_no__gt=step.step_no, status=StepStatus.ACTIVE)
    for row in later:
        row.tasks.filter(status__in=OPEN_TASK_STATUSES).update(
            status=TaskStatus.CANCELLED, updated_at=now
        )
        row.status = StepStatus.PENDING
        row.save(update_fields=["status", "updated_at"])
    step.status = StepStatus.ACTIVE
    step.completed_at = None
    step.save(update_fields=["status", "completed_at", "updated_at"])
    transitions.set_state(
        app,
        ApplicationState.REGISTRATION_FEE_DUE,
        step=step,
        note="registration fee payment reversed",
    )
    engine.reset_clock(app, None, reason="REG_FEE_REVERSED")  # paying again starts a new period
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=app.pk,
        after={
            "state": ApplicationState.REGISTRATION_FEE_DUE,
            "reason": "REG_FEE_REVERSED",
            "invoice": str(invoice.pk),
        },
    )
    events.emit(
        "application.reg_fee_reversed",
        payload={"application_id": str(app.pk), "invoice_id": str(invoice.pk)},
        actor=None,
    )


def _form_fee(app: Application, invoice: Invoice) -> None:
    if app.state == ApplicationState.FORM_BOUGHT and app.submitted_at is None:
        transitions.set_state(app, ApplicationState.CANCELLED, note="form fee payment reversed")
        engine.cancel_workflow(app)
        audit.record(
            actor=None,
            action=AuditAction.CANCEL,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": ApplicationState.FORM_BOUGHT},
            after={"state": ApplicationState.CANCELLED, "reason": "FORM_FEE_REVERSED"},
        )
        return
    if app.submitted_at is not None and Flag.FORM_FEE_REVERSED not in app.flags:
        app.flags = [*app.flags, Flag.FORM_FEE_REVERSED]
        app.save(update_fields=["flags", "updated_at"])
        audit.record(
            actor=None,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            after={"flag": Flag.FORM_FEE_REVERSED, "invoice": str(invoice.pk)},
        )


def _licence_fee(app: Application, invoice: Invoice) -> None:
    from . import licence_apps

    codes = licence_apps.fees_before_issue(app)
    if not codes or not invoice.lines.filter(code__in=codes).exists():
        return
    if Flag.APP_FEE_REVERSED in app.flags:
        return
    app.flags = [*app.flags, Flag.APP_FEE_REVERSED]
    app.save(update_fields=["flags", "updated_at"])
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=app.pk,
        after={"flag": Flag.APP_FEE_REVERSED, "invoice": str(invoice.pk)},
    )
