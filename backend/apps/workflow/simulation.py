"""Drive an application through its stages without the screens (W5.1): for tests and the
``simulate_application`` dev command. Payments go through the mock gateway (PAYMENT_MODE=mock),
bookings are confirmed directly, inspections recorded as passed and every officer task approved by
the given officer. Never used by the running system."""

from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.db import transaction

from apps.core.exceptions import BusinessRuleError
from apps.fleet import selectors as fleet_selectors
from apps.geo import place_services
from apps.geo.enums import GarageStatus

from . import approvals, engine
from .enums import ISSUING_TYPES, StageKind, StepStatus, TaskStatus
from .models import Application, ApplicationDocument, ApprovalTask


def active_step(app: Application) -> Any:
    return app.workflow_steps.filter(status=StepStatus.ACTIVE).order_by("step_no").first()


def pay(app: Application, actor: Any) -> bool:
    """Pay the invoice the open payment step waits for (mock). False when nothing is due."""
    from apps.finance import invoices

    step = active_step(app)
    if step is None or step.stage_kind != StageKind.PAYMENT or step.invoice_id is None:
        return False
    if settings.PAYMENT_MODE != "mock":
        raise BusinessRuleError.from_code("MOCK_PAY_OFF")
    invoices.mock_pay(actor=actor, invoice_id=step.invoice_id)
    return True


def buy_form(app: Application, actor: Any) -> Application:
    """Pay the form fee of a draft by the mock channel: the paid hook issues the application number
    and the form is bought (a draft with no fee active is already bought)."""
    from apps.finance import invoices

    from . import billing

    app.refresh_from_db()
    invoice = billing.form_invoice(app)
    if app.state == "DRAFT" and invoice is not None and invoice.status != "PAID":
        if settings.PAYMENT_MODE != "mock":
            raise BusinessRuleError.from_code("MOCK_PAY_OFF")
        invoices.mock_pay(actor=actor, invoice_id=invoice.pk)
    app.refresh_from_db()
    return app


def book(app: Application, actor: Any) -> bool:
    with transaction.atomic():
        locked = Application.objects.select_for_update().get(pk=app.pk)
        return engine.confirm_booking(app=locked, actor=actor)


def advance(app: Application, actor: Any, *, limit: int = 20) -> Application:
    """Pay and book until an officer task (or the end) is reached."""
    for _ in range(limit):
        app.refresh_from_db()
        step = active_step(app)
        if step is None:
            break
        if step.stage_kind == StageKind.PAYMENT:
            pay(app, actor)
        elif step.stage_kind == StageKind.BOOKING:
            book(app, actor)
        else:
            break
    app.refresh_from_db()
    return app


def verify_documents(app: Application) -> None:
    ApplicationDocument.objects.filter(application=app, file__isnull=False).update(
        status="VERIFIED"
    )


def pass_inspection(app: Application, inspector: Any, countersigner: Any = None) -> Any:
    """A passing inspection linked to ``app`` (and its countersign): what the INSPECTION_PASSED and
    FITNESS_COUNTERSIGNED gates read."""
    from apps.compliance import serials
    from apps.compliance import services as fitness
    from apps.finance import invoices

    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    if app.vehicle is None:  # an application past submit always has its vehicle
        raise BusinessRuleError.from_code("APPLICATION_NOT_OPEN")
    insp = fitness.start_inspection(actor=inspector, vehicle=app.vehicle, application_id=app.pk)
    if insp.invoice is not None and insp.invoice.status != "PAID":
        invoices.mock_pay(actor=inspector, invoice_id=insp.invoice_id)
    fitness.record_results(
        actor=inspector,
        inspection=insp,
        results=[
            {
                "item": i.code,
                "passed": True,
                "measured_value": {"HORN": 38, "SPEED_CONTROLLER": 24}.get(i.code),
            }
            for i in insp.checklist.items.all()
        ],
    )
    fitness.record_verification(
        actor=inspector,
        inspection=insp,
        verification={"documents": True, "nid": True, "chassis": True},
        # X5.4: every recorded part number matches
        serial_matches={row["key"]: True for row in serials.checks(insp)},
    )
    insp = fitness.complete_inspection(actor=inspector, inspection=insp)
    cert = insp.certificate
    if countersigner is not None:
        with fitness.simulated_countersign():  # one administrator may play both parts here
            cert = fitness.countersign_certificate(actor=countersigner, certificate=cert)
    return cert


def open_task(app: Application) -> ApprovalTask | None:
    return (
        ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING)
        .select_related("step")
        .order_by("step__step_no")
        .first()
    )


def approve_garage_of(app: Application, officer: Any) -> None:
    """DSCC's approval of the garage typed on the form, before the final approval (X1.2)."""
    link = fleet_selectors.current_garage(app.vehicle) if app.vehicle else None
    if link is not None and link.garage.status != GarageStatus.APPROVED:
        place_services.set_place_status(
            actor=officer, obj=link.garage, kind="garage", status=GarageStatus.APPROVED
        )


def approve_open_task(app: Application, officer: Any) -> bool:
    task = open_task(app)
    if task is None:
        return False
    if task.step.is_final and app.type in ISSUING_TYPES:
        approve_garage_of(app, officer)  # the gate GARAGE_APPROVED
    approvals.approve(actor=officer, task=task, comment="simulated")
    return True


def run_to_end(
    app: Application,
    *,
    payer: Any,
    officer: Any,
    inspector: Any = None,
    countersigner: Any = None,
    on_step: Any = None,
    stop_at: tuple[str, ...] = (),
    limit: int = 40,
) -> Application:
    """Everything an application waits for, in order, until it is COLLECTED (or stuck). An
    administrator ``officer`` acts on every task; ``on_step(app)`` is called after each move."""
    from apps.compliance import services as fitness_services

    from . import issuance

    inspected = False
    for _ in range(limit):
        app = advance(app, payer)
        if on_step is not None:
            on_step(app)
        step = active_step(app)
        if step is None or step.code in stop_at:
            break
        if step.stage_kind == StageKind.SYSTEM and step.code == "ISSUANCE":
            issuance.issue_for_application(app.pk, actor=officer)  # what the subscriber does
            continue
        if step.code == "INSPECTION" and not inspected:
            pass_inspection(app, inspector or officer, countersigner or officer)
            inspected = True
        if step.stage_kind == StageKind.TASK and step.code == "COLLECTION":
            from apps.fleet.models import Registration

            from . import handover

            reg = Registration.objects.filter(pk=str(app.registration_id)).first()
            if reg is not None:
                handover.complete_simulated(registration=reg, actor=officer)  # no code: dev only
                continue
        if step.code == "VERIFICATION":
            verify_documents(app)
        with fitness_services.simulated_countersign():
            moved = approve_open_task(app, officer)
        if not moved:
            break
    app.refresh_from_db()
    return app
