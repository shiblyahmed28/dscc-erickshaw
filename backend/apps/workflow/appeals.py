"""Appeals against a rejection (Rule 4(7), docs/BUSINESS_RULES.md §4).

* filed by the applicant (citizen portal) or at the counter, only while ``today <= deadline`` (the
  deadline day itself is allowed), once per application;
* decided once, by a user holding ``appeal.decide`` whose highest role rank is **strictly greater**
  than the rank of the user who rejected;
* UPHELD is final; OVERTURNED returns the application to IN_REVIEW and reopens the **final** step as
  a new task that excludes the approver who rejected, when another eligible approver exists.
"""

import logging
from collections.abc import Sequence
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, numbering
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import File
from apps.core.permissions import user_has_permission
from apps.fleet import chassis_services
from apps.fleet import services as fleet_services

from . import engine, letters, licence_apps, transitions, typed_vehicles
from .enums import (
    ISSUING_TYPES,
    LICENCE_TYPES,
    AppealDecision,
    ApplicationState,
    EventType,
    Flag,
    StageKind,
    StepStatus,
    TaskStatus,
)
from .models import Appeal, Application, ApprovalTask
from .services import record_event

logger = logging.getLogger(__name__)


def _rejecting_task(app: Application) -> Any:
    return (
        app.approval_tasks.filter(status=TaskStatus.REJECTED)
        .select_related("step", "decided_by")
        .order_by("-decided_at")
        .first()
    )


def _committee_refusal(app: Application) -> Any:
    """The committee round that refused the application (X3.4), if no officer refused it later."""
    from apps.licensing.models import CommitteeRound

    row = (
        CommitteeRound.objects.filter(application=app, decision="REJECT")
        .select_related("step", "decided_by")
        .order_by("-decided_at")
        .first()
    )
    if row is None or row.decided_at is None:
        return None
    task = _rejecting_task(app)
    if task is not None and task.decided_at is not None and task.decided_at > row.decided_at:
        return None
    return row


def rejecting_user(app: Application) -> Any:
    """The user who rejected the application: the chair of the refusing committee round, else
    the latest REJECTED task."""
    by_committee = _committee_refusal(app)
    if by_committee is not None:
        return by_committee.decided_by
    task = _rejecting_task(app)
    return task.decided_by if task else None


def can_decide(user: Any, appeal: Appeal) -> bool:
    """Permission and rank: the decider must outrank whoever rejected."""
    if not user_has_permission(user, "appeal.decide"):
        return False
    rejecter = appeal.rejected_by
    return rejecter is None or engine.highest_rank(user) > engine.highest_rank(rejecter)


def file_appeal(
    *,
    actor: Any,
    application: Application,
    grounds: str,
    file_ids: Sequence[Any] = (),
    request: Any = None,
) -> Appeal:
    if not grounds.strip():
        raise BusinessRuleError.from_code("APPEAL_GROUNDS_REQUIRED")
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        if Appeal.objects.filter(application=app).exists():
            raise ConflictError.from_code("APPEAL_EXISTS")
        if app.state != ApplicationState.REJECTED:
            raise BusinessRuleError.from_code("APPEAL_NOT_REJECTED")
        deadline = letters.appeal_deadline(app)
        today = timezone.localdate()
        if today > deadline:
            raise BusinessRuleError.from_code("APPEAL_WINDOW_CLOSED", deadline=deadline.isoformat())
        files = list(File.objects.filter(pk__in=list(file_ids), uploaded_by=actor))
        if len(files) != len(set(map(str, file_ids))):
            raise BusinessRuleError.from_code("APPEAL_FILE_INVALID")
        counter = getattr(actor, "user_type", "") == "STAFF"
        appeal = Appeal(
            appeal_no=numbering.appeal_no(today.year),
            subject_id=app.pk,
            application=app,
            filed_by_person=app.applicant_person,
            filed_by_user=actor if counter else None,
            rejected_by=rejecting_user(app),
            filed_on=today,
            deadline_on=deadline,
            grounds=grounds.strip(),
            file_ids=[str(f.pk) for f in files],
        )
        appeal.stamp(actor)
        appeal.save()
        transitions.set_state(app, ApplicationState.APPEALED, actor=actor, note=appeal.appeal_no)
        app.stamp(actor)
        app.save()
        record_event(
            application=app,
            event=EventType.APPEALED,
            actor=actor,
            data={"appeal_no": appeal.appeal_no},
        )
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="workflow.appeal",
            entity_id=appeal.pk,
            after={"appeal_no": appeal.appeal_no, "application": str(app.pk)},
            request=request,
        )
        events.emit(
            "application.appealed",
            payload={"application_id": app.pk, "appeal_id": appeal.pk},
            actor=actor,
        )
    return appeal


def _reserve_chassis_again(app: Application, actor: Any, request: Any) -> None:
    """The rejection freed the application's chassis (R3.2); an overturned appeal takes it back if
    nobody else has. If somebody has, the application is flagged and issuance will refuse it."""
    vehicle = app.vehicle
    chassis = vehicle.chassis_master if vehicle is not None else None
    if vehicle is None or vehicle.chassis_source != "MASTER" or chassis is None:
        return
    try:
        chassis_services.reserve_chassis(
            actor=actor, chassis=chassis, application_id=app.pk, request=request
        )
    except BusinessRuleError:
        if Flag.CHASSIS_UNAVAILABLE not in app.flags:
            app.flags = [*app.flags, Flag.CHASSIS_UNAVAILABLE]


def _take_garage_again(app: Application, appeal: Appeal, actor: Any) -> None:
    """The rejection freed the garage place (X1.2); an overturned appeal takes it back. If the
    garage is full by now the note says so, and the final approval waits for another garage."""
    vehicle = app.vehicle
    if vehicle is None or app.type not in ISSUING_TYPES:
        return
    if not fleet_services.restore_garage_link(
        actor=actor, vehicle=vehicle, reason="APPLICATION_REJECTED"
    ):
        appeal.decision_note = (
            f"{appeal.decision_note}\nThe garage can no longer take this vehicle: "
            "assign another garage on the vehicle page before the final approval."
        )


def decide_appeal(
    *, actor: Any, appeal: Appeal, decision: str, note: str, request: Any = None
) -> Appeal:
    if decision not in AppealDecision.values:
        raise BusinessRuleError.from_code("APPEAL_DECISION_INVALID")
    if not note.strip():
        raise BusinessRuleError.from_code("APPEAL_NOTE_REQUIRED")
    with transaction.atomic():
        refused = appeal.application
        overturned = decision == AppealDecision.OVERTURNED
        if overturned and refused is not None and refused.type in LICENCE_TYPES:
            licence_apps.reserve_again(refused, actor=actor)  # audit X3
        row = (
            Appeal.objects.select_for_update(of=("self",))
            .select_related("rejected_by")
            .get(pk=appeal.pk)
        )
        app = Application.objects.select_for_update().get(pk=str(row.application_id))
        if row.decision:
            raise ConflictError.from_code("APPEAL_DECIDED")
        if app.state != ApplicationState.APPEALED:
            raise BusinessRuleError.from_code("APPEAL_NOT_OPEN")
        if not user_has_permission(actor, "appeal.decide"):
            raise BusinessRuleError.from_code("APPEAL_NOT_ALLOWED")
        if not can_decide(actor, row):
            raise BusinessRuleError.from_code("APPEAL_RANK_TOO_LOW")
        row.decision = decision
        row.decided_by = actor
        row.decided_at = timezone.now()
        row.decision_note = note.strip()
        if decision == AppealDecision.UPHELD:
            # final: the application stays rejected
            transitions.set_state(app, ApplicationState.REJECTED, actor=actor, note="appeal upheld")
            typed_vehicles.void(app, actor)
        else:
            row.decision_note, reopened_state = _reopen_rejected_step(app, row, actor)
            transitions.set_state(app, reopened_state, actor=actor, note="appeal overturned")
            app.decision = ""  # undecided again; the earlier reasons stay in the history
            if app.legal_due_on is not None:  # a registration: a full new period (2026-12-22)
                engine.restart_clock(app, actor, reason="APPEAL_OVERTURNED")
            from apps.finance import refunds

            refunds.deny_open_for_application(
                actor=actor, application=app, note="The rejection was overturned on appeal."
            )
            _reserve_chassis_again(app, actor, request)
            _take_garage_again(app, row, actor)
        row.stamp(actor)
        row.save()
        app.stamp(actor)
        app.save()
        record_event(
            application=app,
            event=EventType.APPEAL_DECIDED,
            actor=actor,
            data={"appeal_no": row.appeal_no, "decision": decision},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.appeal",
            entity_id=row.pk,
            before={"decision": ""},
            after={"decision": decision, "application": str(app.pk)},
            request=request,
        )
        events.emit(
            "appeal.decided",
            payload={
                "appeal_id": row.pk,
                "application_id": app.pk,
                "decision": decision,
            },
            actor=actor,
        )
    return row


def _reopen_rejected_step(app: Application, appeal: Appeal, actor: Any) -> tuple[str, str]:
    """Reopen the step whose officer rejected the application (the CRO's, or the verification
    officer's) as a new task that excludes that officer, and make what followed it wait again.
    Returns the decision note (with a remark when nobody else could be assigned) and the status
    the reopened step shows. Every change is audited (W7.1)."""
    note = appeal.decision_note
    rejected = (
        ApprovalTask.objects.filter(application=app, status=TaskStatus.REJECTED)
        .select_related("step")
        .order_by("-decided_at")
        .first()
    )
    step = rejected.step if rejected is not None else None
    by_committee = _committee_refusal(app)
    if by_committee is not None:
        step = by_committee.step  # X3.4: a committee refused it
    if step is None:  # an older record without the rejecting task: the final step, as before
        step = app.workflow_steps.filter(is_final=True).order_by("-step_no").first()
    if step is None:  # pragma: no cover - every application has a final step
        return note, ApplicationState.AWAITING_FINAL_APPROVAL
    before = {"step": step.step_no, "status": step.status}
    step.status = StepStatus.ACTIVE
    step.activated_on = timezone.localdate()
    step.completed_at = None
    step.stamp(actor)
    step.save()
    # what follows (the final approval, issuance, collection) was cancelled with the rejection
    later = list(
        app.workflow_steps.filter(step_no__gte=step.step_no, status=StepStatus.CANCELLED).exclude(
            pk=step.pk
        )
    )
    for row in later:
        row.status = StepStatus.PENDING
        row.completed_at = None
        row.stamp(actor)
        row.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="workflow.application_step",
        entity_id=step.pk,
        before=before,
        after={
            "application_id": str(app.pk),
            "reopened": True,
            "step": step.step_no,
            "waiting_again": [r.step_no for r in later],
        },
    )
    if step.stage_kind == StageKind.COMMITTEE:
        # the committee decides again, in a new round; there is no officer to exclude
        from apps.licensing import committees

        committees.open_round(app, step, actor=actor)
        return note, step.entry_state or ApplicationState.UNDER_COMMITTEE_REVIEW
    excluded = appeal.rejected_by
    others = [
        u
        for u in engine.eligible_users(step.role, app.op_zone, app.police_division_id)
        if u != excluded
    ]
    if excluded is not None and not others:
        excluded = None  # nobody else: the same approver must be allowed (recorded for DSCC)
        note = f"{note}\n[No other eligible approver in this zone: reopened without exclusion.]"
    engine.new_task(app, step, actor=actor, excluded_user=excluded)
    state = (
        step.entry_state
        or engine.default_entry_state(step)
        or (ApplicationState.AWAITING_FINAL_APPROVAL)
    )
    return note, state


@events.subscriber("appeal.decided", asynchronous=True)
def on_appeal_decided(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """The decision letter PDF is made after the decision committed; failure is logged only."""
    try:
        generate_letter(payload["appeal_id"])
    except Exception:
        logger.exception("appeal letter failed for appeal %s", payload["appeal_id"])
        events.emit("appeal.letter_failed", payload={"appeal_id": payload["appeal_id"]})


def generate_letter(appeal_id: Any, *, actor: Any = None) -> Appeal:
    appeal = Appeal.objects.select_related("application__applicant_person").get(pk=appeal_id)
    if not appeal.decision:
        raise BusinessRuleError.from_code("APPEAL_NOT_OPEN")
    appeal.letter_file = letters.render_appeal_letter(appeal, actor=actor)
    appeal.save(update_fields=["letter_file", "updated_at"])
    return appeal
