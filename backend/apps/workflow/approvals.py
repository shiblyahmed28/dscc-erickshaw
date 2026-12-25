"""Task actions (P3.2): claim, release, approve, reject, return, clarify, escalate, reassign, and
the applicant's side (answer a clarification, resubmit a returned application).

Every action locks the application row first (``select_for_update``) so two officers acting at the
same moment are serialised and only one wins; each writes an audit row and its domain event.
"""

from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, photos, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.core.permissions import user_has_permission
from apps.fleet import chassis_services
from apps.fleet.enums import ChassisSource
from apps.iam.models import User

from . import engine, flags, gates, letters, limits, sla, transitions
from .enums import (
    IN_PROGRESS_STATES,
    ISSUING_TYPES,
    LICENCE_IN_PROGRESS_STATES,
    LICENCE_TYPES,
    OPEN_TASK_STATUSES,
    ApplicationState,
    ApplicationType,
    ChassisDecision,
    Decision,
    EventType,
    Flag,
    StepStatus,
    TaskStatus,
)
from .models import (
    Application,
    ApplicationDocument,
    ApplicationStep,
    ApprovalTask,
    Clarification,
    Escalation,
)
from .services import record_event

CLAIM_HOURS = 2
REJECT_MIN_SETTING = "REJECT_REASON_MIN_CHARS"
# an officer acts on an application while it is on the way (W5.1: every stage status)
REVIEWABLE = (
    *IN_PROGRESS_STATES,
    ApplicationState.READY_FOR_COLLECTION,
    *LICENCE_IN_PROGRESS_STATES,  # X3.2: a licence application on its way
)


# ------------------------------------------------------------------ shared checks


def _locked(task: ApprovalTask) -> tuple[Application, ApprovalTask]:
    """Lock the application, then re-read the task: the first caller through wins."""
    app = Application.objects.select_for_update().get(pk=task.application_id)
    fresh = ApprovalTask.objects.select_related("step__role", "application").get(pk=task.pk)
    return app, fresh


def _open(
    actor: User, task: ApprovalTask, *, require_claim_free: bool = True
) -> tuple[Application, ApprovalTask]:
    app, task = _locked(task)
    if task.status not in OPEN_TASK_STATUSES or app.state not in REVIEWABLE:
        raise BusinessRuleError.from_code("TASK_NOT_OPEN")
    if not engine.can_act(actor, task):
        raise BusinessRuleError.from_code("TASK_NOT_ELIGIBLE")
    if require_claim_free and _claimed_by_other(task, actor):
        raise ConflictError.from_code("TASK_CLAIMED_BY_OTHER")
    return app, task


def _claimed_by_other(task: ApprovalTask, actor: User) -> bool:
    return bool(
        task.claimed_by_id
        and task.claimed_by_id != actor.pk
        and task.claimed_until
        and task.claimed_until > timezone.now()
    )


def _enter_review(app: Application, actor: User) -> None:
    """The first officer action on an application tells the applicant it is being reviewed (the
    status itself is the open stage's since W5.1, so this only sends the notice, once)."""
    # the conditional update claims the notice, so two officers acting at once send it once
    if Application.objects.filter(pk=app.pk, review_notified=False).update(review_notified=True):
        app.review_notified = True
        events.emit("application.in_review", payload={"application_id": app.pk}, actor=actor)


def _audit(
    actor: User,
    action: str,
    task: ApprovalTask,
    before: dict[str, Any],
    after: dict[str, Any],
    request: Any,
) -> None:
    audit.record(
        actor=actor,
        action=action,
        entity="workflow.approval_task",
        entity_id=task.pk,
        before=before,
        after={"application_id": str(task.application_id), **after},
        request=request,
    )


def gate_failures(app: Application, step: ApplicationStep) -> list[dict[str, Any]]:
    """The gates of ``step`` that do not hold yet, with bn/en text (shown before the click too)."""
    out = []
    names = list(dict.fromkeys([*step.gates, *gates.implicit_gates(app, step)]))
    for gate in gates.failed(app, names):
        bn, en = message_pair(gate.message_code)
        out.append({"gate": gate.name, "message_bn": bn, "message_en": en})
    return out


# ------------------------------------------------------------------ claim / release


def claim(*, actor: User, task: ApprovalTask, request: Any = None) -> ApprovalTask:
    """Lock the task for two hours so nobody else works on it."""
    with transaction.atomic():
        app, task = _open(actor, task)
        _enter_review(app, actor)
        task.claimed_by = actor
        task.claimed_until = timezone.now() + timedelta(hours=CLAIM_HOURS)
        task.stamp(actor)
        task.save()
        _audit(actor, AuditAction.UPDATE, task, {}, {"claimed_by": str(actor.pk)}, request)
        events.emit(
            "task.claimed",
            payload={"application_id": app.pk, "task_id": task.pk},
            actor=actor,
        )
    return task


def release(*, actor: User, task: ApprovalTask, request: Any = None) -> ApprovalTask:
    """Give a claimed task back (the claimer, or someone allowed to reassign)."""
    with transaction.atomic():
        _, task = _locked(task)
        if task.status not in OPEN_TASK_STATUSES:
            raise BusinessRuleError.from_code("TASK_NOT_OPEN")
        mine = task.claimed_by_id == actor.pk
        if not mine and not user_has_permission(actor, "approval.reassign"):
            raise BusinessRuleError.from_code("TASK_NOT_ELIGIBLE")
        task.claimed_by = None
        task.claimed_until = None
        task.stamp(actor)
        task.save()
        _audit(actor, AuditAction.UPDATE, task, {"claimed": True}, {"claimed": False}, request)
    return task


# ------------------------------------------------------------------ decisions


def _needs_limit_ack(app: Any, step: Any) -> bool:
    """The final approval of a NEW/REGULARISE application whose owner is over the limit while the
    rule only warns: the approver must say they reviewed it (docs/BUSINESS_RULES.md §6)."""
    person = app.applicant_person
    if not step.is_final or app.type not in (ApplicationType.NEW, ApplicationType.REGULARISE):
        return False
    if person is None or not person.has_nid:
        return False
    return limits.check_nid(person, exclude_application=app).warns


def needs_chassis_decision(app: Any, step: Any) -> bool:
    """The final approval of an application whose chassis was typed by hand: the approver must say
    whether it joins the chassis master (R3.2)."""
    vehicle = app.vehicle
    return bool(
        step.is_final
        and app.type in ISSUING_TYPES  # W8 audit: a later request never re-asks it
        and not app.chassis_decision
        and vehicle is not None
        and vehicle.chassis_source == ChassisSource.MANUAL
        and vehicle.chassis_master_id is None
    )


def _decide_chassis(
    *, actor: User, app: Any, answer: dict[str, Any] | None, request: Any = None
) -> None:
    if not answer or "add_to_master" not in answer:
        raise BusinessRuleError.from_code("CHASSIS_DECISION_REQUIRED")
    if answer["add_to_master"]:
        chassis = chassis_services.add_manual_to_master(
            actor=actor,
            vehicle=app.vehicle,
            manufacturer_id=answer.get("manufacturer"),
            request=request,
        )
        app.chassis_decision = ChassisDecision.ADD_TO_MASTER
        detail = {"chassis_master_id": str(chassis.pk)}
    else:
        reason = str(answer.get("reason") or "").strip()
        if not reason:
            raise BusinessRuleError.from_code("CHASSIS_DECISION_REASON_REQUIRED")
        app.chassis_decision = ChassisDecision.KEEP_MANUAL
        app.chassis_decision_reason = reason
        detail = {"reason": reason}
    app.stamp(actor)
    app.save()
    record_event(
        application=app,
        event=EventType.COMMENT,
        actor=actor,
        data={"chassis_decision": app.chassis_decision, **detail},
    )
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="workflow.application",
        entity_id=app.pk,
        before={"chassis_decision": ""},
        after={"chassis_decision": app.chassis_decision, **detail},
        request=request,
    )


def approve(
    *,
    actor: User,
    task: ApprovalTask,
    comment: str = "",
    limit_acknowledged: bool = False,
    chassis_decision: dict[str, Any] | None = None,
    request: Any = None,
) -> ApprovalTask:
    with transaction.atomic():
        app, task = _open(actor, task)
        step = task.step
        failing = gate_failures(app, step)
        if failing:
            first = failing[0]
            raise BusinessRuleError(
                "GATE_FAILED",
                first["message_bn"],
                first["message_en"],
                data={"gates": [g["gate"] for g in failing], "details": failing},
            )
        if (
            step.mode == "MIN_N"
            and step.tasks.filter(status=TaskStatus.APPROVED, decided_by=actor).exists()
        ):
            raise BusinessRuleError.from_code("STEP_ALREADY_APPROVED_BY_YOU")
        if _needs_limit_ack(app, step):
            if not limit_acknowledged or not comment.strip():
                raise BusinessRuleError.from_code("NID_LIMIT_ACK_REQUIRED")
            task.limit_warning_acknowledged = True
            task.save(update_fields=["limit_warning_acknowledged", "updated_at"])
        decide_chassis = needs_chassis_decision(app, step)
        if decide_chassis and not chassis_decision:
            raise BusinessRuleError.from_code("CHASSIS_DECISION_REQUIRED")
        _enter_review(app, actor)
        before = {"status": task.status}
        engine.complete_task(task=task, actor=actor, comment=comment.strip())
        if decide_chassis:
            # the engine saved its own copy of the application: answer on a fresh one
            fresh = Application.objects.select_for_update().get(pk=app.pk)
            _decide_chassis(actor=actor, app=fresh, answer=chassis_decision, request=request)
        _audit(actor, AuditAction.APPROVE, task, before, {"status": TaskStatus.APPROVED}, request)
    return ApprovalTask.objects.get(pk=task.pk)


def reject_min_chars() -> int:
    """The shortest reason a rejection may carry (an officer's or a committee's)."""
    return int(settings_store.get_value(REJECT_MIN_SETTING))


def reject(
    *, actor: User, task: ApprovalTask, reason_bn: str, reason_en: str, request: Any = None
) -> Application:
    """Refuse the application: only at the final step, unless the step allows it."""
    shortest = reject_min_chars()
    if min(len(reason_bn.strip()), len(reason_en.strip())) < shortest:
        raise BusinessRuleError.from_code("REJECT_REASON_REQUIRED", min=shortest)
    with transaction.atomic():
        app, task = _open(actor, task)
        if not (task.step.is_final or task.step.allow_reject):
            raise BusinessRuleError.from_code("REJECT_NOT_ALLOWED")
        _enter_review(app, actor)
        fitness_failed = task.step.reject_state == ApplicationState.FITNESS_FAILED
        engine.close_open_work(
            app,
            task_status=TaskStatus.CANCELLED,
            # a failed inspection is not the end: this step and the later ones wait, so a
            # re-inspection (W6.2, by Police setting) reopens the chain here
            step_status=StepStatus.PENDING if fitness_failed else StepStatus.CANCELLED,
            actor=actor,
        )
        task.status = TaskStatus.REJECTED
        task.decided_by = actor
        task.decided_at = timezone.now()
        task.comment = reason_en.strip()
        task.stamp(actor)
        task.save()
        if fitness_failed:
            # a failed inspection is not the DSCC decision: no rejection letter, no appeal here
            return _fail_fitness(actor, app, task, reason_bn, reason_en, request)
        _audit(actor, AuditAction.REJECT, task, {}, {"reason": reason_en.strip()}, request)
        _refuse(
            actor=actor,
            app=app,
            step=task.step,
            reason_bn=reason_bn.strip(),
            reason_en=reason_en.strip(),
            task_id=task.pk,
            request=request,
        )
    return app


def _refuse(
    *,
    actor: User,
    app: Application,
    step: ApplicationStep,
    reason_bn: str,
    reason_en: str,
    task_id: Any,
    request: Any,
) -> None:
    """The refusal itself, however it was decided (an officer's task or a committee): the status,
    the decision and reasons, the timeline, what is given back, and the event. The caller holds
    the application row lock and has closed the open work."""
    transitions.set_state(app, ApplicationState.REJECTED, actor=actor, step=step, note=reason_en)
    app.decision = Decision.REJECTED
    app.decided_at = timezone.now()
    app.decision_reason_bn = reason_bn
    app.decision_reason_en = reason_en
    app.rejection_notice_due_on = letters.notice_due_on(app)
    app.stamp(actor)
    app.save()
    record_event(
        application=app,
        event=EventType.REJECTED,
        actor=actor,
        data={"reason_bn": reason_bn, "reason_en": reason_en},
    )
    chassis_services.release_for_application(actor=actor, application_id=app.pk, request=request)
    from apps.finance import refunds

    refunds.request_for_rejection(actor=actor, application=app, request=request)
    events.emit(
        "application.rejected",
        payload={"application_id": app.pk, "type": app.type, "task_id": task_id},
        actor=actor,
    )


def reject_by_committee(
    *,
    actor: User,
    application: Application,
    step: ApplicationStep,
    reason: str,
    request: Any = None,
) -> None:
    """The chair's refusal (X3.4; the caller holds the application row lock and audits the
    decision). The chair writes one reason; it is shown in both languages."""
    engine.close_open_work(
        application,
        task_status=TaskStatus.CANCELLED,
        step_status=StepStatus.CANCELLED,
        actor=actor,
    )
    _refuse(
        actor=actor,
        app=application,
        step=step,
        reason_bn=reason,
        reason_en=reason,
        task_id=None,
        request=request,
    )


def _fail_fitness(
    actor: User, app: Application, task: ApprovalTask, reason_bn: str, reason_en: str, request: Any
) -> Application:
    transitions.set_state(
        app, ApplicationState.FITNESS_FAILED, actor=actor, step=task.step, note=reason_en.strip()
    )
    app.decision_reason_bn = reason_bn.strip()
    app.decision_reason_en = reason_en.strip()
    app.restart_step_no = task.step.step_no  # where a re-inspection picks the chain up again
    app.stamp(actor)
    app.save()
    record_event(
        application=app,
        event=EventType.REJECTED,
        actor=actor,
        data={
            "fitness_failed": True,
            "reason_bn": reason_bn.strip(),
            "reason_en": reason_en.strip(),
        },
    )
    _audit(
        actor,
        AuditAction.REJECT,
        task,
        {},
        {"fitness_failed": True, "reason": reason_en.strip()},
        request,
    )
    events.emit(
        "application.fitness_failed",
        payload={"application_id": app.pk, "task_id": task.pk},
        actor=actor,
    )
    return app


def return_for_correction(
    *, actor: User, task: ApprovalTask, reason: str, request: Any = None
) -> Application:
    """Send the application back to the applicant; work restarts at this step after resubmission."""
    if not reason.strip():
        raise BusinessRuleError.from_code("RETURN_REASON_REQUIRED")
    with transaction.atomic():
        app, task = _open(actor, task)
        engine.close_open_work(
            app, task_status=TaskStatus.CANCELLED, step_status=StepStatus.PENDING, actor=actor
        )
        # steps already finished before this number stay done; this number and later ones wait
        task.status = TaskStatus.RETURNED
        task.decided_by = actor
        task.decided_at = timezone.now()
        task.comment = reason.strip()
        task.stamp(actor)
        task.save()
        _audit(actor, AuditAction.RETURN, task, {}, {"reason": reason.strip()}, request)
        _send_back(actor=actor, app=app, step=task.step, reason=reason.strip(), task_id=task.pk)
    return app


def _send_back(
    *, actor: User, app: Application, step: ApplicationStep, reason: str, task_id: Any
) -> None:
    """The return itself (an officer's task or a committee): work restarts at this step number
    after the resubmission. The caller holds the lock and has closed the open work."""
    number = step.step_no
    transitions.set_state(app, ApplicationState.RETURNED, actor=actor, step=step, note=reason)
    app.restart_step_no = number
    app.stamp(actor)
    app.save()
    record_event(
        application=app,
        event=EventType.RETURNED,
        actor=actor,
        data={"reason": reason, "step_no": number},
    )
    events.emit(
        "application.returned",
        payload={"application_id": app.pk, "step_no": number, "task_id": task_id},
        actor=actor,
    )


def return_by_committee(
    *, actor: User, application: Application, step: ApplicationStep, reason: str
) -> None:
    """The chair sends the application back (X3.4; the caller holds the application row lock
    and audits the decision)."""
    engine.close_open_work(
        application,
        task_status=TaskStatus.CANCELLED,
        step_status=StepStatus.PENDING,
        actor=actor,
    )
    _send_back(actor=actor, app=application, step=step, reason=reason, task_id=None)


# ------------------------------------------------------------------ clarification


def request_clarification(
    *, actor: User, task: ApprovalTask, question: str, request: Any = None
) -> Clarification:
    """Ask the applicant something; this task's SLA clock stops until the answer arrives."""
    if not question.strip():
        raise BusinessRuleError.from_code("CLARIFY_QUESTION_REQUIRED")
    with transaction.atomic():
        app, task = _open(actor, task)
        if app.type in LICENCE_TYPES:  # its pages have no place for the answer
            raise BusinessRuleError.from_code("CLARIFY_NOT_FOR_LICENCE")
        if task.paused_at is not None:
            raise BusinessRuleError.from_code("CLARIFICATION_OPEN")
        _enter_review(app, actor)
        item = Clarification(application=app, task=task, asked_by=actor, question=question.strip())
        item.stamp(actor)
        item.save()
        task.paused_at = timezone.now()
        task.stamp(actor)
        task.save()
        record_event(
            application=app,
            event=EventType.CLARIFICATION_REQUESTED,
            actor=actor,
            data={"clarification_id": str(item.pk), "question": question.strip()},
        )
        _audit(actor, AuditAction.UPDATE, task, {}, {"clarification": str(item.pk)}, request)
        events.emit(
            "application.clarification_requested",
            payload={"application_id": app.pk, "clarification_id": item.pk, "task_id": task.pk},
            actor=actor,
        )
    return item


def answer_clarification(
    *,
    actor: User,
    clarification: Clarification,
    answer: str,
    file_ids: list[Any] | None = None,
    request: Any = None,
) -> Clarification:
    """The applicant's (or the counter's) answer; the task's clock restarts, pushed back by the days
    spent waiting."""
    if not answer.strip():
        raise BusinessRuleError.from_code("CLARIFICATION_ANSWER_REQUIRED")
    with transaction.atomic():
        item = Clarification.objects.select_for_update().get(pk=clarification.pk)
        if item.answered_at is not None:
            raise BusinessRuleError.from_code("CLARIFICATION_NOT_FOUND")
        app = Application.objects.select_for_update().get(pk=item.application_id)
        item.answer = answer.strip()
        item.answered_at = timezone.now()
        item.answered_by = actor
        item.answer_files = list(file_ids or [])
        item.stamp(actor)
        item.save()
        task = item.task
        if task is not None and task.paused_at is not None and task.due_on is not None:
            task.due_on, waited = sla.extend_for_pause(
                task.due_on, task.paused_at, timezone.localdate()
            )
            task.paused_days += waited
            task.paused_at = None
            task.sla_state = sla.state_for(
                task.due_on, task.step.sla_working_days, timezone.localdate()
            )
            task.save()
        record_event(
            application=app,
            event=EventType.CLARIFIED,
            actor=actor,
            data={"clarification_id": str(item.pk)},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.clarification",
            entity_id=item.pk,
            after={"answered": True, "files": len(item.answer_files)},
            request=request,
        )
        events.emit(
            "application.clarified",
            payload={"application_id": app.pk, "clarification_id": item.pk},
            actor=actor,
        )
    return item


# ------------------------------------------------------------------ escalate / reassign


def escalation_targets(actor: User, task: ApprovalTask) -> list[dict[str, Any]]:
    """People the actor may hand the task to: a role ranked higher than the actor's own that covers
    the application's zone, and the right to act on approval tasks."""
    zone = task.application.op_zone
    division = task.application.police_division_id
    mine = engine.highest_rank(actor)
    best: dict[Any, dict[str, Any]] = {}
    for a in engine.role_assignments():
        if (
            a.user_id == actor.pk
            or a.role.rank <= mine
            or not engine.assignment_covers(a, zone, division)
        ):
            continue
        if not engine.holds_act(a.user):
            continue
        current = best.get(a.user_id)
        if current is None or a.role.rank > current["rank"]:
            best[a.user_id] = {
                "user_id": str(a.user_id),
                "name_bn": a.user.full_name_bn or a.user.email,
                "name_en": a.user.full_name_en or a.user.email,
                "role_code": a.role.code,
                "role_name_bn": a.role.name_bn,
                "role_name_en": a.role.name_en,
                "rank": a.role.rank,
            }
    return sorted(best.values(), key=lambda t: (t["rank"], t["name_en"]))


def reassign_targets(task: ApprovalTask) -> list[dict[str, Any]]:
    """Other holders of the step's role in the application's zone (who may take the task over)."""
    people = engine.eligible_users(
        task.step.role, task.application.op_zone, task.application.police_division_id
    )
    return [
        {
            "user_id": str(u.pk),
            "name_bn": u.full_name_bn or u.email,
            "name_en": u.full_name_en or u.email,
        }
        for u in people
        if u.pk != task.assignee_user_id
    ]


def escalate(
    *, actor: User, task: ApprovalTask, to_user: User, reason: str, request: Any = None
) -> ApprovalTask:
    """Hand the task to someone of higher rank. The old task is closed (ESCALATED) and a new one,
    with the same deadline, opens for the target; the move is logged."""
    if not reason.strip():
        raise BusinessRuleError.from_code("RETURN_REASON_REQUIRED")
    with transaction.atomic():
        app, task = _open(actor, task)
        if task.paused_at is not None:
            raise BusinessRuleError.from_code("CLARIFICATION_OPEN")
        if str(to_user.pk) not in {t["user_id"] for t in escalation_targets(actor, task)}:
            raise BusinessRuleError.from_code("ESCALATE_TARGET_INVALID")
        _enter_review(app, actor)
        task.status = TaskStatus.ESCALATED
        task.decided_by = actor
        task.decided_at = timezone.now()
        task.comment = reason.strip()
        task.claimed_until = None
        task.stamp(actor)
        task.save()
        new = engine.new_task(app, task.step, actor=actor, user=to_user, due_on=task.due_on)
        row = Escalation(
            application=app, task=task, from_user=actor, to_user=to_user, reason=reason.strip()
        )
        row.stamp(actor)
        row.save()
        record_event(
            application=app,
            event=EventType.ESCALATED,
            actor=actor,
            data={"to_user_id": str(to_user.pk), "reason": reason.strip()},
        )
        _audit(
            actor,
            AuditAction.ESCALATE,
            task,
            {"holder": str(actor.pk)},
            {"to_user_id": str(to_user.pk), "new_task_id": str(new.pk)},
            request,
        )
        events.emit(
            "task.escalated",
            payload={
                "application_id": app.pk,
                "task_id": task.pk,
                "new_task_id": new.pk,
                "from_user_id": actor.pk,
                "to_user_id": to_user.pk,
            },
            actor=actor,
        )
    return new


def reassign(
    *, actor: User, task: ApprovalTask, to_user: User, request: Any = None
) -> ApprovalTask:
    """Give the task to another holder of the step role in the zone (``approval.reassign``)."""
    with transaction.atomic():
        app, task = _locked(task)
        if task.status not in OPEN_TASK_STATUSES or app.state not in REVIEWABLE:
            raise BusinessRuleError.from_code("TASK_NOT_OPEN")
        if not user_has_permission(actor, "approval.reassign"):
            raise BusinessRuleError.from_code("TASK_NOT_ELIGIBLE")
        eligible = {
            u.pk for u in engine.eligible_users(task.step.role, app.op_zone, app.police_division_id)
        }
        if to_user.pk not in eligible:
            raise BusinessRuleError.from_code("REASSIGN_TARGET_INVALID")
        before = {"assignee": str(task.assignee_user_id) if task.assignee_user_id else None}
        task.assignee_user = to_user
        task.assignee_role = None
        task.claimed_by = None
        task.claimed_until = None
        task.stamp(actor)
        task.save()
        _audit(actor, AuditAction.UPDATE, task, before, {"assignee": str(to_user.pk)}, request)
        events.emit(
            "task.reassigned",
            payload={"application_id": app.pk, "task_id": task.pk, "to_user_id": to_user.pk},
            actor=actor,
        )
    return task


# ------------------------------------------------------------------ the applicant's side


def resubmit(
    *, actor: User, application: Application, note: str = "", request: Any = None
) -> Application:
    """After a return: the documents are updated (see ``add_document``), the applicant adds a note,
    and the work restarts at the step that returned it."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        if app.state != ApplicationState.RETURNED:
            raise BusinessRuleError.from_code("APPLICATION_NOT_RETURNED")
        from . import checks, licence_apps

        licence = app.type in LICENCE_TYPES
        if licence:  # whoever resubmits, the applicant or an office, under the row lock
            licence_apps.assert_complete(app)
        app.stamp(actor)
        app.save()
        record_event(
            application=app,
            event=EventType.SUBMITTED,
            actor=actor,
            data={
                "resubmitted": True,
                "note": note.strip(),
                "restart_step_no": app.restart_step_no,
            },
        )
        audit.record(
            actor=actor,
            action=AuditAction.SUBMIT,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": ApplicationState.RETURNED},
            after={"resubmitted": True, "restart_step_no": app.restart_step_no},
            request=request,
        )
        if not licence:  # the registration checks (chassis, age, quota) are not a licence's
            checks.run_all(
                app
            )  # the corrected documents and data: an auto-skip must not use old results
        engine.activate_next_steps(app=app, actor=actor)  # the reopened step sets the status
        if app.state == ApplicationState.RETURNED:  # a chain with nothing left to reopen
            transitions.set_state(
                app,
                ApplicationState.UNDER_VERIFICATION
                if licence
                else ApplicationState.UNDER_DSCC_VERIFICATION,
                actor=actor,
            )
        events.emit(
            "application.submitted",
            payload={"application_id": app.pk, "resubmitted": True},
            actor=actor,
        )
    return app


def reopen_inspection(*, actor: User, application: Application, request: Any = None) -> Application:
    """Police settings allow it: after a failed inspection the chain opens the inspection step
    again (called when the police confirm the citizen's new booking). The number of
    re-inspections is limited (``REINSPECTION_MAX``) and the fee may be charged again."""
    from apps.compliance import services as compliance_services

    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        if app.state != ApplicationState.FITNESS_FAILED:
            raise BusinessRuleError.from_code("APPLICATION_NOT_FAILED")
        compliance_services.check_reinspection_allowed(app.vehicle_id, app.pk)
        app.restart_step_no = None
        app.stamp(actor)
        app.save()
        record_event(
            application=app,
            event=EventType.COMMENT,
            actor=actor,
            data={"reinspection": True},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": ApplicationState.FITNESS_FAILED},
            after={"reinspection_opened": True},
            request=request,
        )
        engine.activate_next_steps(app=app, actor=actor)  # the inspection step sets the status
    return app


def add_document(
    *, actor: User, application: Application, doc_type: str, file_id: Any, subtype: str = ""
) -> ApplicationDocument:
    """Attach a new document to a RETURNED application (a replacement is a new row; the old one
    stays as history). The applicant may only do this while the application is returned."""
    from apps.core.models import File

    from . import form1, steps, upload_quality

    app = Application.objects.get(pk=application.pk)
    if app.state != ApplicationState.RETURNED:
        raise BusinessRuleError.from_code("APPLICATION_NOT_RETURNED")
    file = File.objects.filter(pk=file_id).first() if steps.may_attach(app, file_id) else None
    if file is None:  # unknown, of another kind, or a paper of another application
        raise BusinessRuleError.from_code("DOCUMENT_FILE_INVALID")
    if photos.is_photo_slot(doc_type, subtype):
        photos.prepare(actor=actor, file=file)  # X17
    key = upload_quality.key_of(doc_type, subtype)
    found = upload_quality.assess(key, file) if key else upload_quality.Findings()
    if found.not_image:  # the same picture rules as Form-1 (W5.3)
        raise BusinessRuleError.from_code("DOCUMENT_NOT_IMAGE")
    if found.too_small and found.quality is not None:
        min_w, min_h = upload_quality.minimum_size(key)
        raise BusinessRuleError.from_code(
            "DOCUMENT_TOO_SMALL",
            width=found.quality.width,
            height=found.quality.height,
            min_width=min_w,
            min_height=min_h,
        )
    with transaction.atomic():
        row = ApplicationDocument(application=app, doc_type=doc_type, subtype=subtype, file=file)
        row.stamp(actor)
        row.save()
        if found.blurred and Flag.DOCUMENT_BLURRY not in app.flags:
            app.flags = [*app.flags, Flag.DOCUMENT_BLURRY]
            app.save(update_fields=["flags", "updated_at"])
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="workflow.application_document",
            entity_id=row.pk,
            after={"application_id": str(app.pk), "doc_type": doc_type, "subtype": subtype},
        )
        if key == "signature":  # a new signature: the Form-1 PDF is made again
            transaction.on_commit(lambda: form1.render_after_commit(app.pk))
    return row


# ------------------------------------------------------------------ verification inside the review


def verify_document(
    *,
    actor: User,
    application: Application,
    document: ApplicationDocument,
    status: str,
    remarks: str = "",
    request: Any = None,
) -> ApplicationDocument:
    """The reviewer marks one document VERIFIED or REJECTED (the DOCS_VERIFIED gate reads these)."""
    if status not in ("VERIFIED", "REJECTED"):
        raise ValueError("status must be VERIFIED or REJECTED")
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        if app.state not in REVIEWABLE or document.application_id != app.pk:
            raise BusinessRuleError.from_code("TASK_NOT_OPEN")
        before = {"status": document.status}
        document.status = status
        document.remarks = remarks.strip()
        document.verified_by = actor
        document.verified_at = timezone.now()
        document.stamp(actor)
        document.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application_document",
            entity_id=document.pk,
            before=before,
            after={"status": status, "application_id": str(app.pk)},
            request=request,
        )
    return document


def verify_citizen_link(*, actor: User, application: Application, request: Any = None) -> User:
    """After checking the NID copy the reviewer confirms that the citizen account really belongs to
    the person it is linked to (``iam_user.person_link_verified``)."""
    person = application.applicant_person
    account = getattr(person, "user", None) if person else None
    if account is None:
        raise BusinessRuleError.from_code("TASK_NOT_OPEN")
    with transaction.atomic():
        account = User.objects.select_for_update().get(pk=account.pk)
        before = {"person_link_verified": account.person_link_verified}
        account.person_link_verified = True
        account.save(update_fields=["person_link_verified"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=account.pk,
            before=before,
            after={"person_link_verified": True, "application_id": str(application.pk)},
            request=request,
        )
        flags.settle_for_person(application.applicant_person_id, Flag.CITIZEN_LINK_UNVERIFIED)
    return account
