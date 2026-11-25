"""The approval engine (P3.2): policy snapshot, activation, eligibility, completion, SLA refresh.

Rules in one place:

* On submit the active policy for ``(type, zone)`` (else ``(type, all zones)``) is copied onto
  the application as ``ApplicationStep`` rows; later policy edits never touch running work.
* The lowest unfinished step number opens; every step with that number opens together (parallel).
  The next number opens when all of them are done. When none is left the application is APPROVED.
* ANY_ONE: one task, one approval finishes the step. MIN_N: N tasks, N approvals by N different
  people. ALL: one task per eligible person at opening time (snapshot), all must approve.
* A task belongs to a role (any holder covering the application's zone with ``approval.act`` may
  take it) or, for ALL / escalated / reassigned tasks, to one person.

Callers hold the application row lock (``select_for_update``); nothing here commits.
"""

import uuid
from datetime import date
from typing import Any

from django.db.models import Q
from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.geo.models import OpZone, Ward
from apps.iam.enums import ScopeType, UserType
from apps.iam.models import Role, User, UserRole
from apps.iam.selectors import effective_access

from . import gates, sla
from .enums import (
    OPEN_TASK_STATUSES,
    ApplicationState,
    Decision,
    EventType,
    SlaState,
    StepMode,
    StepStatus,
    TaskStatus,
)
from .models import (
    Application,
    ApplicationStep,
    ApprovalPolicy,
    ApprovalTask,
)
from .services import record_event

ACT = "approval.act"


# ------------------------------------------------------------------ who is eligible


def _valid_today(today: date) -> Q:
    return (Q(valid_from__isnull=True) | Q(valid_from__lte=today)) & (
        Q(valid_to__isnull=True) | Q(valid_to__gte=today)
    )


def assignment_covers(assignment: UserRole, zone: OpZone | None) -> bool:
    """Does this role assignment reach the zone? ALL always; OP_ZONE by id; WARD when one of its
    wards lies in the zone; OFFICE never (an office has no zone)."""
    if assignment.scope_type == ScopeType.ALL:
        return True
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


def eligible_users(role: Role, zone: OpZone | None) -> list[User]:
    """Holders of ``role`` whose scope covers ``zone`` and who may act on approval tasks."""
    seen: dict[Any, User] = {}
    for a in role_assignments(role):
        if a.user_id not in seen and assignment_covers(a, zone) and holds_act(a.user):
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
    return any(
        a.role_id == task.step.role_id and assignment_covers(a, zone)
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
    """Copy the policy onto the application and open its first step(s). Returns False (and leaves
    the application SUBMITTED for manual handling) when no policy is active for its type."""
    policy = select_policy(app)
    if policy is None:
        return False
    steps = list(policy.steps.select_related("role").order_by("step_no", "created_at"))
    if not steps:
        return False
    last = max(s.step_no for s in steps)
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
            "role": step.role.code,
            "user_id": user.pk if user else None,
        },
        actor=actor,
    )
    return task


def activate_next_steps(*, app: Application, actor: Any) -> None:
    """Open the lowest unfinished step number (all steps sharing it); finish when none is left."""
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
        if step.mode == StepMode.ALL:
            people = eligible_users(step.role, app.op_zone)
            if people:
                for person in people:
                    new_task(app, step, actor=actor, user=person)
                continue
            new_task(app, step, actor=actor)  # nobody to snapshot: leave it to the role
        elif step.mode == StepMode.MIN_N:
            for _ in range(max(step.min_approvals, 1)):
                new_task(app, step, actor=actor)
        else:
            new_task(app, step, actor=actor)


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
    step.status = StepStatus.DONE
    step.completed_at = timezone.now()
    step.stamp(actor)
    step.save()
    step.tasks.filter(status__in=OPEN_TASK_STATUSES).update(
        status=TaskStatus.SKIPPED, updated_at=timezone.now()
    )
    record_event(
        application=app,
        event=EventType.STEP_APPROVED,
        actor=actor,
        data={"step_no": step.step_no, "step_bn": step.name_bn, "step_en": step.name_en},
    )
    siblings_open = app.workflow_steps.filter(
        step_no=step.step_no, status__in=[StepStatus.ACTIVE, StepStatus.PENDING]
    ).exists()
    if not siblings_open:
        activate_next_steps(app=app, actor=actor)


def complete_application(*, app: Application, actor: Any) -> None:
    app.state = ApplicationState.APPROVED
    app.decision = Decision.APPROVED
    app.decided_at = timezone.now()
    app.stamp(actor)
    app.save()
    record_event(application=app, event=EventType.APPROVED, actor=actor, data={})
    audit.record(
        actor=actor,
        action=AuditAction.APPROVE,
        entity="workflow.application",
        entity_id=app.pk,
        before={"state": ApplicationState.IN_REVIEW},
        after={"state": ApplicationState.APPROVED, "decision": Decision.APPROVED},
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


def close_open_work(app: Application, *, task_status: str, step_status: str) -> None:
    """Cancel every open task and step (reject, withdraw)."""
    now = timezone.now()
    app.approval_tasks.filter(status__in=OPEN_TASK_STATUSES).update(
        status=task_status, updated_at=now
    )
    app.workflow_steps.filter(status__in=[StepStatus.ACTIVE, StepStatus.PENDING]).update(
        status=step_status, updated_at=now
    )


def cancel_workflow(app: Application) -> None:
    """The application was withdrawn: its open tasks and steps are cancelled."""
    close_open_work(app, task_status=TaskStatus.CANCELLED, step_status=StepStatus.CANCELLED)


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


def validate_policy_steps(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
    for i, s in enumerate(steps):
        role = role_of(s.get("role"))
        if role is None or not role.is_active:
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
