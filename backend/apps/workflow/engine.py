"""The approval engine (P3.2, stages W5.1): policy snapshot, activation, eligibility, completion,
SLA refresh.

Rules in one place:

* On submit the active policy for ``(type, zone)`` (else ``(type, all zones)``) is copied onto
  the application as ``ApplicationStep`` rows; later policy edits never touch running work.
* The lowest unfinished step number opens; every step with that number opens together (parallel).
  The next number opens when all of them are done. When none is left the application is APPROVED.
* ANY_ONE: one task, one approval finishes the step. MIN_N: N tasks, N approvals by N different
  people. ALL: one task per eligible person at opening time (snapshot), all must approve.
* A task belongs to a role (any holder covering the application's zone with ``approval.act`` may
  take it) or, for ALL / escalated / reassigned tasks, to one person.

Stages (W5.1, ADR-W-023): a step is a TASK (an officer decides, or the applicant acts: a step of
organisation CITIZEN has no officer task), a PAYMENT (its fee is invoiced when the step opens and
the step finishes once, when that invoice is paid; no active fee = skipped), a BOOKING (finished by
``confirm_booking``) or SYSTEM (a registered action runs; it finishes now or reports back later).
Opening a step sets its ``entry_state``, finishing it its ``done_state``. A step whose done state
is REGISTERED is the decision: the application is approved there (``application.approved``).

Callers hold the application row lock (``select_for_update``); nothing here commits.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Case, Q, Value, When
from django.utils import timezone

from apps.core import audit, calendar, events, rules, settings_store
from apps.core.enums import AuditAction
from apps.geo.models import OpZone, Ward
from apps.iam.enums import ScopeType, UserType
from apps.iam.models import Role, User, UserRole
from apps.iam.selectors import effective_access

from . import gates, sla, transitions
from .enums import (
    LICENCE_IN_PROGRESS_STATES,
    LICENCE_TYPES,
    OPEN_TASK_STATUSES,
    ApplicationKind,
    ApplicationState,
    ApplicationType,
    CheckStatus,
    Decision,
    EventType,
    SlaState,
    StageKind,
    StageOrganisation,
    StepMode,
    StepStatus,
    TaskStatus,
)
from .models import (
    Application,
    ApplicationStep,
    ApprovalPolicy,
    ApprovalTask,
    FormPurchase,
)
from .services import record_event

ACT = "approval.act"
# stages somebody decides: an officer's task, or a committee (X3.4)
DECIDING_KINDS = (StageKind.TASK, StageKind.COMMITTEE)
# the stage columns a policy step hands on to the application's copy
STAGE_FIELDS = (
    "code",
    "stage_kind",
    "organisation_kind",
    "fee_code",
    "auto_skip_rule",
    "system_action",
    "entry_state",
    "done_state",
    "reject_state",
)
REG_BY_SEATS = "REG_BY_SEATS"  # a payment step's fee code: REG_2P or REG_4P by the chassis seats

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ who is eligible


def _valid_today(today: date) -> Q:
    return (Q(valid_from__isnull=True) | Q(valid_from__lte=today)) & (
        Q(valid_to__isnull=True) | Q(valid_to__gte=today)
    )


def assignment_covers(assignment: UserRole, zone: OpZone | None, division: Any = None) -> bool:
    """Does this role assignment reach the zone? ALL always; OP_ZONE by id; WARD when one of its
    wards lies in the zone; POLICE_DIVISION when the application is routed to one of its divisions
    (W6.2); OFFICE never (an office has no zone)."""
    if assignment.scope_type == ScopeType.ALL:
        return True
    if assignment.scope_type == ScopeType.POLICE_DIVISION:
        return division is not None and str(division) in {str(i) for i in assignment.scope_ids}
    if zone is None:
        return False
    if assignment.scope_type == ScopeType.OP_ZONE:
        return zone.pk in assignment.scope_ids
    if assignment.scope_type == ScopeType.WARD:
        return Ward.objects.filter(pk__in=assignment.scope_ids, op_zone=zone).exists()
    return False


def _active_staff(user: User) -> bool:
    return bool(user.is_active and user.user_type == UserType.STAFF)


def holds_act(user: User) -> bool:
    return effective_access(user).has(ACT)


def role_assignments(role: Role | None = None, *, user: User | None = None) -> list[UserRole]:
    today = timezone.localdate()
    qs = (
        UserRole.objects.filter(_valid_today(today), user__is_active=True, role__is_active=True)
        .filter(user__user_type=UserType.STAFF)
        .select_related("user", "role")
    )
    if role is not None:
        qs = qs.filter(role=role)
    if user is not None:
        qs = qs.filter(user=user)
    return list(qs)


def eligible_users(role: Role | None, zone: OpZone | None, division: Any = None) -> list[User]:
    """Holders of ``role`` whose scope covers ``zone`` and who may act on approval tasks (a step
    without a role, e.g. a payment stage, has nobody)."""
    if role is None:
        return []
    seen: dict[Any, User] = {}
    for a in role_assignments(role):
        if a.user_id not in seen and assignment_covers(a, zone, division) and holds_act(a.user):
            seen[a.user_id] = a.user
    return sorted(seen.values(), key=lambda u: u.email)


def highest_rank(user: User) -> int:
    ranks = [a.role.rank for a in role_assignments(user=user)]
    return max(ranks, default=-1)


ADMIN_ROLE_CODES = ("dscc_admin", "super_admin")


def is_admin(user: User) -> bool:
    """An active administrator or super administrator: acts on every task of every step (the
    human's decision of 2026-11-24), whatever its role, zone or named assignee."""
    return any(a.role.code in ADMIN_ROLE_CODES for a in role_assignments(user=user))


def can_act(user: User, task: ApprovalTask) -> bool:
    """May ``user`` decide this task: an administrator, the named person, or a holder of the step
    role in the zone."""
    if not _active_staff(user) or not holds_act(user):
        return False
    if task.excluded_user_id == user.pk:  # e.g. the approver whose rejection was overturned
        return False
    if is_admin(user):
        return True
    if task.assignee_user_id is not None:
        return bool(task.assignee_user_id == user.pk)
    zone = task.application.op_zone
    division = task.application.police_division_id
    if task.step.role_id is None:
        return False
    return any(
        a.role_id == task.step.role_id and assignment_covers(a, zone, division)
        for a in role_assignments(user=user)
    )


# ------------------------------------------------------------------ opening a workflow


def select_policy(app: Application) -> ApprovalPolicy | None:
    active = ApprovalPolicy.objects.filter(application_type=app.type, is_active=True)
    if app.op_zone_id:
        zone_policy = active.filter(op_zone_id=app.op_zone_id).first()
        if zone_policy is not None:
            return zone_policy
    return active.filter(op_zone__isnull=True).first()


def start_workflow(*, app: Application, actor: Any, request: Any = None) -> bool:
    """Copy the policy onto the application and open its first step(s). Returns False when no
    policy is active for its type (the caller then leaves it UNDER_DSCC_VERIFICATION for manual
    handling)."""
    policy = select_policy(app)
    if policy is None:
        return False
    steps = list(policy.steps.select_related("role").order_by("step_no", "created_at"))
    if not steps:
        return False
    # the decision step: the one that ends in REGISTERED, else (older policies) the last one; a
    # licence chain (X3.2) decides at its last DSCC officer task (licence fee and issue follow)
    deciding = [s.step_no for s in steps if s.done_state == ApplicationState.REGISTERED]
    if not deciding and app.type in LICENCE_TYPES:
        deciding = [
            max(
                (
                    s.step_no
                    for s in steps
                    if (s.stage_kind or StageKind.TASK) in DECIDING_KINDS
                    and s.organisation_kind not in (StageOrganisation.CITIZEN,)
                ),
                default=max(s.step_no for s in steps),
            )
        ]
    last = deciding[0] if deciding else max(s.step_no for s in steps)
    for s in steps:
        snap = ApplicationStep(
            application=app,
            step_no=s.step_no,
            name_bn=s.name_bn,
            name_en=s.name_en,
            role=s.role,
            mode=s.mode,
            min_approvals=s.min_approvals,
            sla_working_days=s.sla_working_days,
            gates=list(s.gates),
            allow_reject=s.allow_reject,
            is_final=s.step_no == last,
            **{f: getattr(s, f) for f in STAGE_FIELDS},
        )
        snap.stamp(actor)
        snap.save()
    app.policy = policy
    app.restart_step_no = None
    app.save(update_fields=["policy", "restart_step_no", "updated_at"])
    activate_next_steps(app=app, actor=actor)
    return True


def new_task(
    app: Application,
    step: ApplicationStep,
    *,
    actor: Any,
    user: User | None = None,
    due_on: date | None = None,
    excluded_user: User | None = None,
) -> ApprovalTask:
    today = timezone.localdate()
    task = ApprovalTask(
        application=app,
        step=step,
        assignee_user=user,
        excluded_user=excluded_user,
        assignee_role=None if user else step.role,
        activated_on=today,
        due_on=due_on or sla.due_on_for(today, step.sla_working_days),
    )
    task.sla_state = sla.state_for(task.due_on, step.sla_working_days, today)
    task.stamp(actor)
    task.save()
    events.emit(
        "task.assigned",
        payload={
            "application_id": app.pk,
            "task_id": task.pk,
            "step_no": step.step_no,
            "role": step.role.code if step.role else "",
            "user_id": user.pk if user else None,
        },
        actor=actor,
    )
    return task


def activate_next_steps(*, app: Application, actor: Any) -> None:
    """Open the lowest unfinished step number (all steps sharing it). A step that is finished as
    soon as it opens (a fee already paid or not due, an applicant step already done, a system
    action, an auto-skip) lets the next number open at once; the chain ends when none is left."""
    while True:
        pending = list(app.workflow_steps.filter(status=StepStatus.PENDING).order_by("step_no"))
        if not pending:
            complete_application(app=app, actor=actor)
            return
        number = pending[0].step_no
        today = timezone.localdate()
        for step in (s for s in pending if s.step_no == number):
            step.status = StepStatus.ACTIVE
            step.activated_on = today
            step.stamp(actor)
            step.save()
            _open(app, step, actor)
        if app.workflow_steps.filter(step_no=number, status=StepStatus.ACTIVE).exists():
            return  # something to wait for
        if app.state in (ApplicationState.REJECTED, ApplicationState.RETURNED):
            return


def default_entry_state(step: ApplicationStep) -> str:
    """A step of a policy made before W5.1 (no stage code, no entry state): an officer step is DSCC
    verification, the last one the final approval. A W5.1 stage without an entry state keeps the
    status the previous stage left."""
    if step.code or (step.stage_kind or StageKind.TASK) != StageKind.TASK:
        return ""
    if step.organisation_kind in (StageOrganisation.CITIZEN, StageOrganisation.SYSTEM):
        return ""
    if step.is_final:
        return ApplicationState.AWAITING_FINAL_APPROVAL
    return ApplicationState.UNDER_DSCC_VERIFICATION


def _enter(app: Application, step: ApplicationStep, actor: Any) -> None:
    """The status of a step that really opens (a skipped one never shows its status)."""
    entry = step.entry_state or default_entry_state(step)
    if entry:
        transitions.set_state(app, entry, actor=actor, step=step)


def _open(app: Application, step: ApplicationStep, actor: Any) -> None:
    """What an opened step does at once, by its stage kind."""
    kind = step.stage_kind or StageKind.TASK
    if kind == StageKind.PAYMENT and step.fee_code == "FORM":
        # W5.2: the form is bought before the chain starts (paid, no fee active, or a legacy paper
        # form with no invoice): this stage only records it
        purchase = FormPurchase.objects.filter(application=app).first()
        if purchase is not None:
            note = purchase.source
            if purchase.invoice_id:
                step.invoice_id = purchase.invoice_id
                step.save(update_fields=["invoice", "updated_at"])
            finish_step(
                app,
                step,
                actor=actor,
                paid_on=timezone.localdate(purchase.bought_at),
                note=note,
            )
            return
    if kind == StageKind.PAYMENT:
        invoice = payment_invoice(app, step, actor)
        if invoice is None:
            finish_step(app, step, actor=actor, skipped=True, note="no fee is due")
            return
        _enter(app, step, actor)
        if invoice.status == "PAID":  # paid earlier (e.g. with the form at the counter)
            finish_step(app, step, actor=actor, paid_on=_paid_on(invoice))
        return
    if step.auto_skip_rule and auto_skip_applies(app, step):
        finish_step(app, step, actor=actor, skipped=True, note=step.auto_skip_rule)
        return
    _enter(app, step, actor)
    if kind == StageKind.BOOKING:
        from apps.police import services as police_services

        police_services.route(app, actor)  # W6.1: the division of the garage's ward
        return  # waits for confirm_booking (the police confirm the citizen's booking)
    if kind == StageKind.SYSTEM:
        if run_system_action(app, step, actor):
            finish_step(app, step, actor=actor)
        return
    if kind == StageKind.COMMITTEE:
        from apps.licensing import committees

        if not step.entry_state:
            transitions.set_state(
                app, ApplicationState.UNDER_COMMITTEE_REVIEW, actor=actor, step=step
            )
        committees.open_round(app, step, actor=actor)  # X3.4: waits for the chair's decision
        return
    if step.organisation_kind == StageOrganisation.CITIZEN:
        if applicant_step_done(app, step):
            finish_step(app, step, actor=actor)
        return
    if step.mode == StepMode.ALL:
        people = eligible_users(step.role, app.op_zone, app.police_division_id) if step.role else []
        if people:
            for person in people:
                new_task(app, step, actor=actor, user=person)
            return
        new_task(app, step, actor=actor)  # nobody to snapshot: leave it to the role
    elif step.mode == StepMode.MIN_N:
        for _ in range(max(step.min_approvals, 1)):
            new_task(app, step, actor=actor)
    else:
        new_task(app, step, actor=actor)


# ------------------------------------------------------------------ stages (W5.1)


def fee_code_of(app: Application, step: ApplicationStep) -> str:
    if step.fee_code == REG_BY_SEATS:
        from apps.finance import invoices

        from .billing import capacity_of

        return invoices.registration_code(capacity_of(app))
    return step.fee_code


# X7.2: a payment step may carry **more than one** fee line. A module whose application asks for
# more than one thing (a garage **and/or** a charging point) registers its own line list here and
# the engine asks the module; a step with no rule keeps its single ``fee_code``.
_FeeLines = Callable[[Application, ApplicationStep], list[tuple[str, int]]]
_fee_lines: dict[str, _FeeLines] = {}


def register_fee_lines(application_type: str, lines: _FeeLines) -> None:
    """A module says which fee lines its payment step raises. The callback gets the application
    and the step and answers with the lines (code, quantity), in order."""
    _fee_lines[str(application_type)] = lines


def fee_lines_of(app: Application, step: ApplicationStep) -> list[tuple[str, int]]:
    """The fee lines a payment step raises: the module's own list when it registered one, else
    the single line of the step's ``fee_code``."""
    rule = _fee_lines.get(str(app.type))
    if rule is not None:
        return [(code, qty) for code, qty in rule(app, step) if code]
    code = fee_code_of(app, step)
    return [(code, 1)] if code else []


def payment_invoice(app: Application, step: ApplicationStep, actor: Any) -> Any:
    """The invoice a payment step waits for: one already raised for this application with a line
    of that fee (it may be paid already, e.g. at the counter), else a new one. None when the fee
    is not active (nothing to pay)."""
    from apps.finance import invoices
    from apps.finance.enums import InvoiceKind, InvoiceStatus
    from apps.finance.models import Invoice

    lines = fee_lines_of(app, step)
    if not lines:
        return None
    code = lines[0][0]
    live = (InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL, InvoiceStatus.PAID)
    existing: Any = (
        Invoice.objects.filter(application=app, status__in=live, lines__code=code)
        .annotate(paid_first=Case(When(status=InvoiceStatus.PAID, then=Value(0)), default=Value(1)))
        .order_by("paid_first", "-created_at")  # a paid one first, else the newest
        .first()
    )
    if existing is None:
        if not invoices.billable(code):
            return None
        due: date | None = None
        if code.startswith("REG_"):  # W7.1: the registration-fee deadline (DSCC setting)
            from . import regfee

            due = regfee.due_date_for()
        existing = invoices.create_invoice(
            actor=actor,
            kind=InvoiceKind.FITNESS if code == "FITNESS" else InvoiceKind.APPLICATION,
            lines=lines,
            payer_person=app.applicant_person,
            application=app,
            due_date=due,
        )
    step.invoice = existing
    step.save(update_fields=["invoice", "updated_at"])
    return existing


def on_invoice_paid(invoice: Any) -> None:
    """Finance paid hook: the payment step waiting for this invoice finishes, once (the step must
    still be open; a second call finds it done and does nothing).

    It runs inside the payment's transaction, so a failure here must never undo the payment: the
    work runs in a savepoint; on an error the step stays ACTIVE (``resume_payment_step`` retries
    it) and ``application.stage_resume_failed`` is logged."""
    if invoice.status != "PAID" or invoice.application_id is None:
        return
    step = (
        ApplicationStep.objects.filter(
            invoice=invoice, status=StepStatus.ACTIVE, stage_kind=StageKind.PAYMENT
        )
        .only("pk", "application_id")
        .first()
    )
    if step is None:
        return
    try:
        with transaction.atomic():  # a savepoint: only the stage work is rolled back
            resume_payment_step(step_id=step.pk, paid_on=_paid_on(invoice))
    except Exception as exc:
        logger.exception(
            "payment step %s of application %s not resumed", step.pk, invoice.application_id
        )
        events.emit(
            "application.stage_resume_failed",
            payload={
                "application_id": str(invoice.application_id),
                "invoice_id": str(invoice.pk),
                "code": getattr(exc, "code", type(exc).__name__),
            },
            actor=None,
        )


def _paid_on(invoice: Any) -> date:
    """The local day the invoice was paid (the Rule 4(3) clock counts from it)."""
    paid_at = getattr(invoice, "paid_at", None)
    return timezone.localdate(paid_at) if paid_at else timezone.localdate()


def resume_payment_step(*, step_id: Any, paid_on: date | None = None) -> bool:
    """Finish an open payment step whose invoice is paid and open what follows. False when the
    step is no longer open or its invoice is not paid (idempotent; also the retry after
    ``application.stage_resume_failed``)."""
    first = ApplicationStep.objects.only("application_id").get(pk=step_id)
    app = Application.objects.select_for_update().get(pk=first.application_id)
    step = (
        ApplicationStep.objects.select_for_update(of=("self",))
        .select_related("invoice")
        .get(pk=step_id)
    )
    if step.status != StepStatus.ACTIVE or step.invoice is None or step.invoice.status != "PAID":
        return False
    finish_step(app, step, actor=None, paid_on=paid_on or _paid_on(step.invoice))
    _continue(app, step, actor=None)
    return True


def resume_stalled_payments() -> dict[str, int]:
    """Retry every open payment step whose invoice is already paid (the paid hook failed after
    the money was taken: event ``application.stage_resume_failed``). Idempotent; run by the beat
    job ``workflow.resume_stalled_payments`` and by hand."""
    done = failed = 0
    stalled = ApplicationStep.objects.filter(
        stage_kind=StageKind.PAYMENT, status=StepStatus.ACTIVE, invoice__status="PAID"
    ).values_list("pk", "application_id")
    for step_id, application_id in list(stalled):
        try:
            with transaction.atomic():
                if resume_payment_step(step_id=step_id):
                    done += 1
        except Exception:
            logger.exception("stalled payment step %s of %s still fails", step_id, application_id)
            failed += 1
    # X3.2: a licence application whose paid fee did not open the form
    from . import licence_apps

    done += licence_apps.retry_stalled()
    return {"resumed": done, "failed": failed}


def _active_step(app: Application, kind: str, code: str = "") -> ApplicationStep | None:
    qs = app.workflow_steps.filter(status=StepStatus.ACTIVE, stage_kind=kind)
    if code:
        qs = qs.filter(code=code)
    return qs.select_for_update().order_by("step_no").first()


def confirm_booking(*, app: Application, actor: Any, note: str = "") -> bool:
    """The police confirmed the inspection booking: the booking step finishes.
    False when no booking step is open."""
    step = _active_step(app, StageKind.BOOKING)
    if step is None:
        return False
    finish_step(app, step, actor=actor, note=note)
    _continue(app, step, actor=actor)
    return True


def applicant_step_done(app: Application, step: ApplicationStep) -> bool:
    """Has the applicant already done what this step waits for? The submit step is done once the
    application is submitted; other applicant steps wait for ``applicant_done``."""
    return step.code == "SUBMIT" and app.submitted_at is not None


def applicant_done(*, app: Application, code: str, actor: Any) -> bool:
    step = (
        app.workflow_steps.filter(
            status=StepStatus.ACTIVE, organisation_kind=StageOrganisation.CITIZEN, code=code
        )
        .select_for_update()
        .first()
    )
    if step is None:
        return False
    finish_step(app, step, actor=actor)
    _continue(app, step, actor=actor)
    return True


# SYSTEM actions: name -> function(app, step, actor) -> finished now? (later sub-phases add theirs)
SYSTEM_ACTIONS: dict[str, Any] = {}


def system_action(name: str) -> Any:
    def register(fn: Any) -> Any:
        SYSTEM_ACTIONS[name] = fn
        return fn

    return register


@system_action("FITNESS_DOCUMENTS")
def _fitness_documents(app: Application, step: ApplicationStep, actor: Any) -> bool:
    """The countersigned certificate is made again as the final Form-4, and Form-1 is regenerated
    with the certificate (item 17); the registration fee stage follows. A PDF that cannot be made
    now never blocks the chain: both are made again on request."""
    from apps.compliance import selectors as compliance
    from apps.compliance.documents import render_certificate

    from . import form1

    cert = compliance.application_certificate(app.vehicle_id, app.pk) if app.vehicle_id else None
    made = {"system": step.code, "form4": False, "form1": False}
    if cert is not None:
        try:
            with (
                transaction.atomic()
            ):  # a savepoint: a failure leaves the chain's transaction whole
                cert.file = render_certificate(cert, actor=actor)
                cert.save(update_fields=["file", "updated_at"])
            made["form4"] = True
        except Exception:
            logger.exception("Form-4 of %s could not be made", app.pk)
        try:
            with transaction.atomic():
                form1.render(app, actor=actor)
            made["form1"] = True
        except Exception:
            logger.exception("Form-1 of %s could not be regenerated", app.pk)
    record_event(application=app, event=EventType.COMMENT, actor=actor, data=made)
    return True


@system_action("ISSUANCE")
def _issuance(app: Application, step: ApplicationStep, actor: Any) -> bool:
    """Issuance runs after the commit (``application.approved``); it finishes this step."""
    return app.state in (ApplicationState.READY_FOR_COLLECTION, ApplicationState.COLLECTED)


def run_system_action(app: Application, step: ApplicationStep, actor: Any) -> bool:
    fn = SYSTEM_ACTIONS.get(step.system_action)
    if fn is None:  # an unknown action never blocks the chain
        return True
    return bool(fn(app, step, actor))


def complete_collection(*, app: Application, actor: Any) -> bool:
    """The documents were handed over (W7.2): the COLLECTION step finishes and the application is
    COLLECTED. An application whose chain has no such step ends in the same state. False when it
    was collected already."""
    step = app.workflow_steps.filter(code="COLLECTION").exclude(status=StepStatus.DONE).first()
    if step is not None and step.status in (StepStatus.ACTIVE, StepStatus.PENDING):
        step.status = StepStatus.ACTIVE
        finish_step(app, step, actor=actor, note="handover")
        _continue(app, step, actor=actor)
        return True
    if app.state == ApplicationState.READY_FOR_COLLECTION:
        transitions.set_state(app, ApplicationState.COLLECTED, actor=actor, note="handover")
        return True
    return False


def finish_committee_step(
    app: Application, step: ApplicationStep, *, actor: Any, note: str = ""
) -> None:
    """The chair approved a COMMITTEE stage (X3.4; the application row is locked)."""
    finish_step(app, step, actor=actor, note=note)
    _continue(app, step, actor=actor)


def complete_system_step(*, app: Application, code: str, actor: Any) -> bool:
    """A system step that finishes later (issuance) reports back here."""
    step = _active_step(app, StageKind.SYSTEM, code)
    if step is None:
        return False
    finish_step(app, step, actor=actor)
    _continue(app, step, actor=actor)
    return True


def auto_skip_applies(app: Application, step: ApplicationStep) -> bool:
    """STRAIGHT_THROUGH_TO_CRO: with the DSCC setting on and every automatic check green, the
    verification step is skipped."""
    if step.auto_skip_rule != "STRAIGHT_THROUGH_TO_CRO":
        return False
    if not settings_store.get_value("STRAIGHT_THROUGH_TO_CRO", default=False):
        return False
    # the checks stored at submit are stale by now (a fee, a chassis, the applicant's NID mark may
    # have changed): run them again before deciding to skip a human (W7.1)
    from . import checks

    results = {row.code: row.status for row in checks.run_all(app)}
    if not results:
        return False
    # a check that did not apply may stay SKIPPED, but the NID check must really have passed: a
    # skipped NID check means nobody looked at the applicant's identity
    if results.get("NID_MOCK") != CheckStatus.PASS:
        return False
    return all(r in (CheckStatus.PASS, CheckStatus.SKIPPED) for r in results.values())


def start_clock(app: Application, actor: Any, *, paid_on: date | None = None) -> None:
    """Rule 4(3): the decision is due ``DECISION_SLA_WD`` working days from the day the
    registration fee was paid (``paid_on``; today when unknown)."""
    if app.formally_received_on is not None:
        return
    received = paid_on or timezone.localdate()
    app.formally_received_on = received
    app.legal_due_on = calendar.add_working_days(received, rules.int_("DECISION_SLA_WD", received))
    app.save(update_fields=["formally_received_on", "legal_due_on", "updated_at"])
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=app.pk,
        before={"formally_received_on": None, "legal_due_on": None},
        after={
            "formally_received_on": app.formally_received_on.isoformat(),
            "legal_due_on": app.legal_due_on.isoformat(),
        },
    )


def reset_clock(app: Application, actor: Any, *, reason: str) -> None:
    """Stop the 30-working-day clock and forget what it warned about. The next payment of the
    registration fee starts it again from that day (the human, 2026-12-22: the clock restarts after
    a reversed registration-fee payment)."""
    if app.formally_received_on is None and app.legal_due_on is None:
        return
    before = {
        "formally_received_on": app.formally_received_on.isoformat()
        if app.formally_received_on
        else None,
        "legal_due_on": app.legal_due_on.isoformat() if app.legal_due_on else None,
    }
    app.formally_received_on = None
    app.legal_due_on = None
    app.decision_warned_days = None
    app.decision_overdue_notified = False
    app.save(
        update_fields=[
            "formally_received_on",
            "legal_due_on",
            "decision_warned_days",
            "decision_overdue_notified",
            "updated_at",
        ]
    )
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=app.pk,
        before=before,
        after={"formally_received_on": None, "legal_due_on": None, "reason": reason},
    )


def restart_clock(
    app: Application, actor: Any, *, reason: str, from_day: date | None = None
) -> None:
    """Start the 30-working-day clock again from ``from_day`` (today by default): after an appeal
    is overturned the application is decided afresh, with a full period (the human, 2026-12-22)."""
    reset_clock(app, actor, reason=reason)
    start_clock(app, actor, paid_on=from_day)


def finish_step(
    app: Application,
    step: ApplicationStep,
    *,
    actor: Any,
    skipped: bool = False,
    note: str = "",
    paid_on: date | None = None,
) -> None:
    """Close a step (done or skipped) and apply its done state. The caller opens what follows.
    ``paid_on``: for a payment step, the day its invoice was paid (starts the clock)."""
    step.status = StepStatus.SKIPPED if skipped else StepStatus.DONE
    step.completed_at = timezone.now()
    step.stamp(actor)
    step.save()
    if step.stage_kind != StageKind.TASK or step.organisation_kind == StageOrganisation.CITIZEN:
        # officer tasks are audited by their decision (approvals); these steps have no person
        audit.record(
            actor=actor if getattr(actor, "pk", None) else None,
            action=AuditAction.UPDATE,
            entity="workflow.application_step",
            entity_id=step.pk,
            after={
                "application_id": str(app.pk),
                "code": step.code,
                "stage_kind": step.stage_kind,
                "status": step.status,
            }
            | ({"note": note} if note else {}),
        )
    step.tasks.filter(status__in=OPEN_TASK_STATUSES).update(
        status=TaskStatus.SKIPPED, updated_at=timezone.now()
    )
    record_event(
        application=app,
        event=EventType.STEP_SKIPPED if skipped else EventType.STEP_APPROVED,
        actor=actor,
        data={"step_no": step.step_no, "step_bn": step.name_bn, "step_en": step.name_en}
        | ({"reason": note} if note else {}),
    )
    # a payment with nothing due counts as paid: its done state applies (the clock starts too)
    settled = not skipped or step.stage_kind == StageKind.PAYMENT
    if step.done_state and settled:
        transitions.set_state(app, step.done_state, actor=actor, step=step)
    if step.done_state == ApplicationState.REGISTRATION_FEE_PAID and settled:
        start_clock(app, actor, paid_on=paid_on)
    if (
        app.type in LICENCE_TYPES
        and step.is_final
        and not skipped
        and (step.stage_kind or StageKind.TASK) in DECIDING_KINDS
    ):
        _approve(app, actor)  # X3.2: the licence decision (the fee and the issue follow)
    if (
        step.done_state == ApplicationState.REGISTERED
        and not skipped
        and app.type
        not in (
            ApplicationType.OWNER_CHANGE,
            ApplicationType.VEHICLE_CHANGE,
            ApplicationType.DRIVER_CHANGE,
        )
    ):
        _approve(app, actor)


def _continue(app: Application, step: ApplicationStep, actor: Any) -> None:
    siblings_open = app.workflow_steps.filter(
        step_no=step.step_no, status__in=[StepStatus.ACTIVE, StepStatus.PENDING]
    ).exists()
    if not siblings_open:
        activate_next_steps(app=app, actor=actor)


# ------------------------------------------------------------------ finishing


def required_approvals(step: ApplicationStep) -> int:
    if step.mode == StepMode.ANY_ONE:
        return 1
    if step.mode == StepMode.MIN_N:
        return max(step.min_approvals, 1)
    return step.tasks.filter(status__in=[TaskStatus.PENDING, TaskStatus.APPROVED]).count()


def step_is_done(step: ApplicationStep) -> bool:
    approved = step.tasks.filter(status=TaskStatus.APPROVED)
    if step.mode == StepMode.MIN_N:
        return approved.values("decided_by").distinct().count() >= required_approvals(step)
    return approved.count() >= required_approvals(step) > 0


def complete_task(*, task: ApprovalTask, actor: Any, comment: str = "") -> None:
    """Record one approval; finish the step and open the next when the rules say so."""
    app = task.application
    step = task.step
    task.status = TaskStatus.APPROVED
    task.decided_by = actor
    task.decided_at = timezone.now()
    task.comment = comment
    task.claimed_until = None
    task.stamp(actor)
    task.save()
    events.emit(
        "task.approved",
        payload={"application_id": app.pk, "task_id": task.pk, "step_no": step.step_no},
        actor=actor,
    )
    if not step_is_done(step):
        return
    finish_step(app, step, actor=actor)
    _continue(app, step, actor=actor)


def _approve(app: Application, actor: Any) -> None:
    """The decision: approved (REGISTERED). Issuance listens to ``application.approved``."""
    if app.decision == Decision.APPROVED:
        return
    app.decision = Decision.APPROVED
    app.decided_at = timezone.now()
    app.stamp(actor)
    app.save()
    record_event(application=app, event=EventType.APPROVED, actor=actor, data={})
    arrived = (
        app.status_history.filter(state=ApplicationState.REGISTERED).order_by("-at", "-id").first()
        or app.status_history.order_by("-at", "-id").first()  # X3.2: a licence's decision
    )
    audit.record(
        actor=actor,
        action=AuditAction.APPROVE,
        entity="workflow.application",
        entity_id=app.pk,
        before={
            "state": arrived.previous_state if arrived else ApplicationState.AWAITING_FINAL_APPROVAL
        },
        after={"state": app.state, "decision": Decision.APPROVED},
    )
    events.emit(
        "application.approved",
        payload={
            "application_id": app.pk,
            "type": app.type,
            "vehicle_id": app.vehicle_id,
            "applicant_person_id": app.applicant_person_id,
        },
        actor=actor,
    )


def complete_application(*, app: Application, actor: Any) -> None:
    """Every step is finished. A chain without a decision step of its own (no step ends in
    REGISTERED) is approved here, as before W5.1."""
    # W8.1: services after registration (apply → pay → DSCC verification → done). The verification
    # task's done state is REGISTERED; apply the service effect and end at COLLECTED.
    if app.type in (
        ApplicationType.OWNER_CHANGE,
        ApplicationType.VEHICLE_CHANGE,
        ApplicationType.DRIVER_CHANGE,
    ):
        from . import service_requests

        service_requests.apply_service_effect(application_id=app.pk, actor=actor)
        return
    if app.type == ApplicationType.DRIVER_CARD and app.kind == ApplicationKind.DRIVER_LICENCE:
        from apps.person import licences

        if app.decision != Decision.APPROVED:
            transitions.set_state(app, ApplicationState.REGISTERED, actor=actor)
            _approve(app, actor)
        licences.issue_driver_licence(application_id=app.pk, actor=actor)
        app.refresh_from_db()
        return
    if app.type in LICENCE_TYPES:
        # X3.2: the chain ends with ISSUE_LICENCE (ISSUED); nothing is registered.
        # X6.2: the driving chain ends with the exam instead (EXAM_PASSED, or REJECTED when the
        # attempts ran out); the permit was issued on the way.
        ended = {ApplicationState.ISSUED}
        if app.type == ApplicationType.DRIVING_LICENCE:
            ended |= {
                ApplicationState.EXAM_PASSED,
                ApplicationState.EXAM_FAILED,
                ApplicationState.REJECTED,
            }
        if app.state not in ended:
            logger.warning("licence application %s ended in %s, not ISSUED", app.pk, app.state)
        return
    if app.decision == Decision.APPROVED:
        return
    if app.type == ApplicationType.FITNESS_RENEWAL:
        _complete_renewal(app, actor)
        return
    transitions.set_state(app, ApplicationState.REGISTERED, actor=actor)
    _approve(app, actor)


def _complete_renewal(app: Application, actor: Any) -> None:
    """A fitness renewal ends when the new Form-4 is made: there is no decision step, no issuance
    and nothing to collect (W6.3). The countersigned certificate is the result."""
    transitions.set_state(app, ApplicationState.COLLECTED, actor=actor)
    app.decision = Decision.APPROVED
    app.decided_at = timezone.now()
    app.stamp(actor)
    app.save()
    record_event(application=app, event=EventType.APPROVED, actor=actor, data={"type": app.type})
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=app.pk,
        before={"state": ApplicationState.FITNESS_COMPLETED},
        after={"state": ApplicationState.COLLECTED, "decision": Decision.APPROVED},
    )
    # the owner is told by the ``fitness.countersigned`` event; no separate message


def close_open_work(
    app: Application, *, task_status: str, step_status: str, actor: Any = None
) -> None:
    """Cancel every open task and step (reject, withdraw)."""
    now = timezone.now()
    app.approval_tasks.filter(status__in=OPEN_TASK_STATUSES).update(
        status=task_status, updated_at=now
    )
    app.workflow_steps.filter(status__in=[StepStatus.ACTIVE, StepStatus.PENDING]).update(
        status=step_status, updated_at=now
    )
    from apps.licensing import committees

    committees.cancel_open_rounds(app, actor=actor)  # X3.4: a closed stage takes no more votes


def cancel_workflow(app: Application, *, actor: Any = None) -> None:
    """The application was withdrawn: its open tasks and steps are cancelled."""
    close_open_work(
        app, task_status=TaskStatus.CANCELLED, step_status=StepStatus.CANCELLED, actor=actor
    )


# ------------------------------------------------------------------ SLA job


def refresh_sla(today: date | None = None) -> dict[str, int]:
    """Recompute every open, unpaused task's SLA state; emit one event per transition."""
    today = today or timezone.localdate()
    changed = {"amber": 0, "red": 0}
    tasks = ApprovalTask.objects.filter(
        status__in=OPEN_TASK_STATUSES, paused_at__isnull=True
    ).select_related("step", "application")
    for task in tasks:
        new = sla.state_for(task.due_on, task.step.sla_working_days, today)
        if new == task.sla_state:
            continue
        old = task.sla_state
        task.sla_state = new
        task.save(update_fields=["sla_state", "updated_at"])
        code = {"AMBER": "task.sla_amber", "RED": "task.sla_breached"}.get(new)
        if code and _worse(new, old):
            events.emit(
                code,
                payload={
                    "application_id": task.application_id,
                    "task_id": task.pk,
                    "step_no": task.step.step_no,
                    "due_on": task.due_on,
                },
            )
            changed["amber" if new == SlaState.AMBER else "red"] += 1
    return changed


_ORDER = {"GREEN": 0, "AMBER": 1, "RED": 2}


def _worse(new: str, old: str) -> bool:
    return _ORDER[new] > _ORDER[old]


# ------------------------------------------------------------------ policy validation


def validate_policy_steps(
    steps: list[dict[str, Any]], application_type: str | None = None
) -> list[dict[str, Any]]:
    """Problems in a proposed chain (empty list = valid). Each step dict has ``step_no``, ``role``
    (code or id), ``mode``, ``min_approvals``, ``sla_working_days``, ``gates``."""
    from apps.core.messages import message_pair

    issues: list[dict[str, Any]] = []

    def add(code: str, index: int | None, **fmt: Any) -> None:
        bn, en = message_pair(code, **fmt)
        issues.append({"code": code, "step": index, "message_bn": bn, "message_en": en})

    if not steps:
        add("POLICY_STEPS_EMPTY", None)
        return issues
    staged = any(
        s.get("stage_kind", StageKind.TASK) != StageKind.TASK
        or s.get("organisation_kind", StageOrganisation.DSCC)
        in (StageOrganisation.CITIZEN, StageOrganisation.SYSTEM)
        for s in steps
    )
    if application_type in LICENCE_TYPES:
        _check_licence_chain(steps, application_type, add)
    elif staged and not any(s.get("done_state") == ApplicationState.REGISTERED for s in steps):
        # a staged chain must end its decision in REGISTERED (the status is reachable only from the
        # deciding step): without it the paid hook would fail on the last stage
        add("POLICY_NO_DECISION", None)
    for i, s in enumerate(steps):
        role = role_of(s.get("role"))
        if s.get("stage_kind") == StageKind.COMMITTEE:
            from apps.licensing.enums import ROUND_OF_STEP

            if s.get("code") not in ROUND_OF_STEP or role is not None:
                add("POLICY_COMMITTEE_STEP", i)
        officer_task = s.get("stage_kind", StageKind.TASK) == StageKind.TASK and s.get(
            "organisation_kind", StageOrganisation.DSCC
        ) not in (StageOrganisation.CITIZEN, StageOrganisation.SYSTEM)
        if officer_task and (role is None or not role.is_active):
            add("POLICY_ROLE_UNKNOWN", i)
        number = s.get("step_no")
        if not isinstance(number, int) or number < 1:
            add("POLICY_STEP_NO_INVALID", i)
        if s.get("mode") not in StepMode.values:
            add("POLICY_MODE_INVALID", i)
        if int(s.get("sla_working_days") or 0) < 1:
            add("POLICY_SLA_INVALID", i)
        for g in s.get("gates") or []:
            if not gates.is_known(g):
                add("POLICY_GATE_UNKNOWN", i, gate=g)
        if s.get("mode") == StepMode.MIN_N:
            n = int(s.get("min_approvals") or 0)
            holders = {a.user_id for a in role_assignments(role)} if role else set()
            if n < 1 or (role is not None and n > len(holders)):
                add("POLICY_MIN_N_INVALID", i, n=n, holders=len(holders))
    return issues


def _check_licence_chain(steps: list[dict[str, Any]], application_type: str, add: Any) -> None:
    """A licence chain (X3.2) registers nothing, and the engine can run only one shape: the
    applicant submits, somebody decides, the licence fee is paid where the type has one, and the
    system issues. Statuses are the licence words, so a stage never fails at run time."""
    from .licence_apps import LICENCE_FEE

    def number(s: dict[str, Any]) -> int:
        return int(s.get("step_no") or 0)

    def kind(s: dict[str, Any]) -> str:
        return str(s.get("stage_kind") or StageKind.TASK)

    ordered = sorted(steps, key=number)
    first = [s for s in ordered if number(s) == number(ordered[0])]
    if any(
        s.get("code") != "SUBMIT"
        or s.get("organisation_kind") != StageOrganisation.CITIZEN
        or s.get("done_state") != ApplicationState.SUBMITTED
        for s in first
    ):
        add("POLICY_LICENCE_SUBMIT", None)

    deciding = [
        number(s)
        for s in ordered
        if kind(s) in DECIDING_KINDS and s.get("organisation_kind") != StageOrganisation.CITIZEN
    ]
    if not deciding:
        add("POLICY_NO_DECISION", None)

    issuing = [s for s in ordered if s.get("system_action") == "ISSUE_LICENCE"]
    last = [s for s in ordered if number(s) == number(ordered[-1])]
    # X6.2: the driving chain is the one licence chain that goes on after the licence exists: the
    # learner permit is issued and the driving exam follows (ADR-X53 — the permit must be valid
    # while the applicant sits the exam). Every other licence chain ends with the issue.
    after_issue = (
        [s for s in ordered if number(s) > number(issuing[0])] if len(issuing) == 1 else []
    )
    follows_permit = application_type == ApplicationType.DRIVING_LICENCE and all(
        s.get("code") == "EXAM" and kind(s) == StageKind.TASK for s in after_issue
    )
    # X6.3: the driving chain issues **twice** — the learner permit first, the DRIVING licence at
    # the end. Between the two issues sit the exam, the licence fee and the issuing officer's
    # decision. Every other licence chain issues once and ends there.
    driving = application_type == ApplicationType.DRIVING_LICENCE
    two_issues = driving and len(issuing) == 2
    if two_issues:
        between = [s for s in ordered if number(issuing[0]) < number(s) < number(issuing[1])]
        follows_permit = [s.get("code") for s in between] == ["EXAM", "LICENCE_FEE", "DECISION"]
    # X7.1: the garage chain reaches the **site visit**; the licences themselves (the fee, the
    # CRO's decision and the issue) are X7.2's business. The chain therefore has no issuing step
    # yet and ends at the visit, which the garage inspector does.
    garage = application_type == ApplicationType.GARAGE_LICENCE
    ends_at_visit = garage and len(issuing) == 0 and [s.get("code") for s in last] == ["SITE_VISIT"]
    # the stage before the **first** issue is the one that leaves the application awaiting issue
    before_issue = [s for s in ordered if number(s) < number(issuing[0])] if issuing else []
    ready = [s for s in before_issue if number(s) == max(map(number, before_issue), default=0)]
    if (
        (len(issuing) != 1 and not two_issues and not ends_at_visit)
        or (last != issuing and not follows_permit and not ends_at_visit)
        or any(kind(s) != StageKind.SYSTEM for s in issuing)
        or any(s.get("done_state") != ApplicationState.ISSUED for s in issuing)
        or (
            not ends_at_visit
            and not any(s.get("done_state") == ApplicationState.AWAITING_ISSUE for s in ready)
        )
    ):
        add("POLICY_LICENCE_ISSUE", None)

    # X5.3: a company's model approval takes its quota from the committee's chair
    if application_type == ApplicationType.MODEL_APPROVAL and not any(
        kind(s) == StageKind.COMMITTEE for s in ordered
    ):
        add("POLICY_MODEL_COMMITTEE", None)

    fee = LICENCE_FEE.get(application_type)
    # X7.1: the garage chain ends at the site visit; its licence fee (``GAR_LIC``) is X7.2's
    # business, so the fee is not due in this chain yet.
    if fee and deciding and not ends_at_visit:
        paid = [
            s
            for s in ordered
            if kind(s) == StageKind.PAYMENT
            and s.get("fee_code") == fee
            and number(s) > max(deciding)
        ]
        if not paid:
            add("POLICY_LICENCE_FEE", None, fee=fee)

    allowed = {"", None, *LICENCE_IN_PROGRESS_STATES}
    for i, s in enumerate(steps):
        done = s.get("done_state")
        if (
            s.get("entry_state") not in allowed
            or (done not in allowed and not (done == ApplicationState.ISSUED and s in issuing))
            or s.get("reject_state") not in ("", None, ApplicationState.REJECTED)
        ):
            add("POLICY_LICENCE_STATE", i)


def role_of(value: Any) -> Role | None:
    """A role by object, code or id (a policy form may send either)."""
    if isinstance(value, Role):
        return value
    if not value:
        return None
    text = str(value)
    by_code = Role.objects.filter(code=text).first()
    if by_code is not None:
        return by_code
    try:
        return Role.objects.filter(pk=uuid.UUID(text)).first()
    except ValueError:
        return None
