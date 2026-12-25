"""The step tracker of an application (W5.1): its stages, the statuses it went through and the
next action, for the citizen (only what they may see: no officer names, no internal notes) and
for officers (also who changed it and why, and the automatic checks)."""

from typing import Any

from apps.core import rules

from . import checks, clock, transitions
from .enums import TERMINAL_STATES, StageKind, StepStatus
from .models import Application


def is_decided(app: Any) -> bool:
    """The decision has been taken, or the application ended without one."""
    return bool(app.decision) or app.state in TERMINAL_STATES


def _state_text(app: Any, *, for_citizen: bool = False) -> dict[str, dict[str, str]]:
    """The state's words. A submitted request in DRAFT is waiting for its fee, not being typed.
    A citizen never reads the words of a hidden status (X18): the last visible one stands in."""
    if for_citizen and not transitions.citizen_visible(app.state):
        shown = transitions.citizen_state(app)
        return {"label": transitions.label(shown), "next_action": transitions.next_action(shown)}
    if app.state == "DRAFT" and app.submitted_at is not None:
        return {
            "label": {"bn": "ফি বাকি", "en": "Fee due"},
            "next_action": {"bn": "সেবা ফি পরিশোধ করুন।", "en": "Pay the service fee."},
        }
    from apps.citizen.next_actions import next_action as next_step
    from apps.citizen.next_actions import state_label

    step = next_step(app)
    return {
        "label": state_label(app, app.state),
        "next_action": {"bn": step["text_bn"], "en": step["text_en"]},
    }


def citizen_label(app: Any) -> dict[str, str]:
    """The status in the words a citizen reads."""
    return _state_text(app, for_citizen=True)["label"]


# X9.4: one progress word per step for the screens: DONE, CURRENT, PENDING, SKIPPED or FAILED
_PROGRESS = {
    StepStatus.DONE: "DONE",
    StepStatus.ACTIVE: "CURRENT",
    StepStatus.PENDING: "PENDING",
    StepStatus.SKIPPED: "SKIPPED",
    StepStatus.CANCELLED: "SKIPPED",
}
_FAILED_STATES = ("FITNESS_FAILED", "EXAM_FAILED", "REJECTED")


def _step(st: Any, *, for_citizen: bool, app_state: str = "") -> dict[str, Any]:
    progress = _PROGRESS.get(st.status, "PENDING")
    if progress == "CURRENT" and app_state in _FAILED_STATES:
        progress = "FAILED"
    out: dict[str, Any] = {
        "progress": progress,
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
        _step(st, for_citizen=for_citizen, app_state=str(app.state))
        for st in app.workflow_steps.select_related("role").order_by("step_no", "created_at")
        if st.status != StepStatus.CANCELLED or not for_citizen
    ]
    from apps.citizen.next_actions import history_labels

    history = []
    rows = list(app.status_history.select_related("actor").order_by("at", "id"))
    for row, words in zip(rows, history_labels(app, [r.state for r in rows]), strict=True):
        if for_citizen and not transitions.citizen_visible(row.state):
            continue
        item: dict[str, Any] = {
            "state": row.state,
            "label": words,
            "at": row.at,
        }
        if not for_citizen:
            item["previous_state"] = row.previous_state
            item["actor"] = row.actor.full_name_en if row.actor else ""
            item["actor_bn"] = (
                (row.actor.full_name_bn or row.actor.full_name_en) if row.actor else ""
            )
            item["note"] = row.note
        history.append(item)
    from apps.citizen.next_actions import next_action as next_step

    step = next_step(app)
    last = app.status_history.order_by("-at", "-id").first()
    out: dict[str, Any] = {
        "application_no": app.application_no,
        "kind": app.kind,
        "root_application_no": app.root_application.application_no
        if app.root_application
        else None,
        "state": transitions.citizen_state(app) if for_citizen else app.state,
        **_state_text(app, for_citizen=for_citizen),
        # X9.4: the same next-step answer as the list, the dashboard and the notifications, and who
        # is being waited for since when (never a name)
        "next_step": step,
        "waiting_for": {"party": step["blocking_party"], "since": last.at if last else None},
        "steps": steps,
        "history": history,
        "clock": {
            "formally_received_on": app.formally_received_on,
            # a citizen is not told to expect a decision that has been taken (X11, I-37)
            "legal_due_on": None if for_citizen and is_decided(app) else app.legal_due_on,
            "days_left": clock.days_left(app),
            "sla_days": rules.int_("DECISION_SLA_WD", app.formally_received_on),
        },
    }
    if not for_citizen:
        out["checks"] = checks.results_of(app)
    return out
