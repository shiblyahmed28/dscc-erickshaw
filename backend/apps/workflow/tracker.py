"""The step tracker of an application (W5.1): its stages, the statuses it went through and the
next action, for the citizen (only what they may see: no officer names, no internal notes) and
for officers (also who changed it and why, and the automatic checks)."""

from typing import Any

from apps.core import rules

from . import checks, clock, transitions
from .enums import StageKind, StepStatus
from .models import Application


def _state_text(app: Any) -> dict[str, dict[str, str]]:
    """The state's words. A submitted request in DRAFT is waiting for its fee, not being typed."""
    if app.state == "DRAFT" and app.submitted_at is not None:
        return {
            "label": {"bn": "ফি বাকি", "en": "Fee due"},
            "next_action": {"bn": "সেবা ফি পরিশোধ করুন।", "en": "Pay the service fee."},
        }
    return {
        "label": transitions.label(app.state),
        "next_action": transitions.next_action(app.state),
    }


def _step(st: Any, *, for_citizen: bool) -> dict[str, Any]:
    out: dict[str, Any] = {
        "step_no": st.step_no,
        "code": st.code,
        "name_bn": st.name_bn,
        "name_en": st.name_en,
        "stage_kind": st.stage_kind,
        "organisation_kind": st.organisation_kind,
        "status": st.status,
        "activated_on": st.activated_on,
        "completed_at": st.completed_at,
    }
    if st.stage_kind == StageKind.PAYMENT and st.invoice_id and st.status == StepStatus.ACTIVE:
        out["invoice_id"] = str(st.invoice_id)  # the citizen pays it from the tracker
    if not for_citizen:
        out["role_code"] = st.role.code if st.role else ""
    return out


def build(app: Application, *, for_citizen: bool) -> dict[str, Any]:
    steps = [
        _step(st, for_citizen=for_citizen)
        for st in app.workflow_steps.select_related("role").order_by("step_no", "created_at")
        if st.status != StepStatus.CANCELLED or not for_citizen
    ]
    history = []
    for row in app.status_history.select_related("actor").order_by("at", "id"):
        if for_citizen and not transitions.citizen_visible(row.state):
            continue
        item: dict[str, Any] = {
            "state": row.state,
            "label": transitions.label(row.state),
            "at": row.at,
        }
        if not for_citizen:
            item["previous_state"] = row.previous_state
            item["actor"] = row.actor.full_name_en if row.actor else ""
            item["note"] = row.note
        history.append(item)
    out: dict[str, Any] = {
        "application_no": app.application_no,
        "kind": app.kind,
        "root_application_no": app.root_application.application_no
        if app.root_application
        else None,
        "state": app.state,
        **_state_text(app),
        "steps": steps,
        "history": history,
        "clock": {
            "formally_received_on": app.formally_received_on,
            "legal_due_on": app.legal_due_on,
            "days_left": clock.days_left(app),
            "sla_days": rules.int_("DECISION_SLA_WD", app.formally_received_on),
        },
    }
    if not for_citizen:
        out["checks"] = checks.results_of(app)
    return out
