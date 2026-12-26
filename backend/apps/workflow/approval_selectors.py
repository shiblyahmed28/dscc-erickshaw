"""What an officer may see in the approval inbox (docs/RBAC.md §5, §6).

* ``mine``: tasks given to me, or claimed by me.
* ``unclaimed``: role tasks I could take (I hold the role in the application's zone) that nobody
  has claimed.
* ``all``: every task in my ``approval.view_all`` scope.

Zone scope applies to all three; a task outside it is simply not found (404).
"""

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.geo.models import Ward
from apps.iam.enums import OrganisationKind, ScopeType
from apps.iam.models import organisation_kind_of
from apps.iam.selectors import effective_access

from . import engine
from .enums import OPEN_TASK_STATUSES
from .models import Application, ApprovalTask


def task_queryset() -> QuerySet[ApprovalTask]:
    return ApprovalTask.objects.select_related(
        "application__op_zone",
        "application__vehicle",
        "application__applicant_person",
        "step__role",
        "assignee_user",
        "claimed_by",
    ).order_by("due_on", "created_at")


def _zones_of(scope_type: str, ids: Any) -> list[Any] | None:
    """Zone ids a scope reaches (None = every zone)."""
    if scope_type == ScopeType.ALL:
        return None
    if scope_type == ScopeType.OP_ZONE:
        return list(ids)
    if scope_type == ScopeType.WARD:
        return list(Ward.objects.filter(pk__in=ids).values_list("op_zone_id", flat=True))
    return []


def _scope_q(scope_type: str, ids: Any) -> Q | None:
    """The application filter a scope gives (None = everything): zones for OP_ZONE and WARD, the
    routed police division for POLICE_DIVISION (W6.2)."""
    if scope_type == ScopeType.POLICE_DIVISION:
        return Q(application__police_division_id__in=list(ids))
    zones = _zones_of(scope_type, ids)
    return None if zones is None else Q(application__op_zone_id__in=zones)


def _role_q(user: Any) -> Q:
    """Role tasks the user could take: their role, in the zones their assignment reaches. An
    administrator can take any task (assigned to someone else or not)."""
    if engine.is_admin(user):
        return ~Q(excluded_user=user)
    q = Q(pk__in=[])
    for a in engine.role_assignments(user=user):
        where = _scope_q(a.scope_type, a.scope_ids)
        cond = Q(step__role=a.role, assignee_user__isnull=True) & ~Q(excluded_user=user)
        if where is not None:
            cond &= where
        q |= cond
    return q


def _view_all_q(user: Any) -> Q:
    q = Q(pk__in=[])
    for scope in effective_access(user).scopes_for("approval.view_all"):
        where = _scope_q(scope.type, scope.ids)
        q |= Q(pk__isnull=False) if where is None else where
    return q


def visible_tasks(user: Any, view: str = "mine") -> QuerySet[ApprovalTask]:
    """Tasks for the inbox tab ``view`` (mine / unclaimed / all)."""
    now = timezone.now()
    qs = task_queryset()
    access = effective_access(user)
    if view == "all":
        if not access.has("approval.view_all"):
            return qs.none()
        return qs.filter(_view_all_q(user))
    if not access.has("approval.act"):
        return qs.none()
    open_ = qs.filter(status__in=OPEN_TASK_STATUSES)
    if view == "unclaimed":
        free = Q(claimed_by__isnull=True) | Q(claimed_until__lte=now)
        return open_.filter(_role_q(user) & free)
    return open_.filter(Q(assignee_user=user) | Q(claimed_by=user, claimed_until__gt=now))


def get_task(user: Any, pk: Any) -> ApprovalTask | None:
    """A task the user may see in any tab (so detail pages work from every list), else None."""
    qs = visible_tasks(user, "mine") | visible_tasks(user, "unclaimed") | visible_tasks(user, "all")
    try:
        return qs.filter(pk=pk).distinct().first()
    except ValueError, TypeError, DjangoValidationError:  # a malformed id
        return None


def counts(user: Any) -> dict[str, int]:
    return {
        "mine": visible_tasks(user, "mine").count(),
        "unclaimed": visible_tasks(user, "unclaimed").count(),
        "overdue": visible_tasks(user, "mine").filter(sla_state="RED").count(),
    }


def acting_task_for(user: Any, app: Application) -> ApprovalTask | None:
    """An open task on ``app`` the user may act on (the right to verify documents, NID, link)."""
    for task in app.approval_tasks.filter(status__in=OPEN_TASK_STATUSES).select_related(
        "step__role", "application"
    ):
        if engine.can_act(user, task):
            return task
    return None


def waiting_for(app: Application) -> list[dict[str, str]]:
    """The open steps of ``app`` and the role each one waits for."""
    tasks = app.approval_tasks.filter(status__in=OPEN_TASK_STATUSES).select_related("step__role")
    return [
        {
            "step_bn": t.step.name_bn,
            "step_en": t.step.name_en,
            "role_bn": t.step.role.name_bn if t.step.role else "",
            "role_en": t.step.role.name_en if t.step.role else "",
        }
        for t in tasks.order_by("created_at")
    ]


def verifying_task_for(user: Any, app: Application) -> ApprovalTask | None:
    """``acting_task_for`` for DSCC's own checks. The documents, the NID, the citizen link, the
    garage and the area are DSCC's to verify: a police user's task (fitness, countersign) gives no
    right to them (ADR-X88)."""
    if organisation_kind_of(user) == OrganisationKind.POLICE:
        return None
    return acting_task_for(user, app)


def progress(app: Application) -> dict[str, Any]:
    """The workflow of one application for its progress view: steps with their tasks, the
    clarifications asked and the escalations made."""
    steps = []
    for st in app.workflow_steps.select_related("role").order_by("step_no", "created_at"):
        tasks = [
            {
                "id": str(t.pk),
                "status": t.status,
                "sla_state": t.sla_state,
                "due_on": t.due_on,
                "decided_at": t.decided_at,
                "decided_by": _person(t.decided_by),
                "assignee": _person(t.assignee_user),
                "comment": t.comment,
            }
            for t in st.tasks.select_related("decided_by", "assignee_user").order_by("created_at")
        ]
        steps.append(
            {
                "step_no": st.step_no,
                "name_bn": st.name_bn,
                "name_en": st.name_en,
                "role_code": st.role.code if st.role else "",
                "role_name_bn": st.role.name_bn if st.role else "",
                "role_name_en": st.role.name_en if st.role else "",
                "code": st.code,
                "stage_kind": st.stage_kind,
                "mode": st.mode,
                "status": st.status,
                "is_final": st.is_final,
                "gates": list(st.gates),
                "tasks": tasks,
            }
        )
    return {
        "steps": steps,
        "clarifications": [
            {
                "id": str(c.pk),
                "question": c.question,
                "asked_at": c.created_at,
                "answer": c.answer,
                "answered_at": c.answered_at,
                "answer_files": [str(f) for f in c.answer_files],
            }
            for c in app.clarifications.all()
        ],
        "restart_step_no": app.restart_step_no,
    }


def _person(user: Any) -> dict[str, str] | None:
    if user is None:
        return None
    return {
        "id": str(user.pk),
        "name_bn": user.full_name_bn or user.full_name_en or user.email,
        "name_en": user.full_name_en or user.full_name_bn or user.email,
    }
