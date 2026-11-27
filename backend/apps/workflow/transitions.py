"""Application status changes (W5.1): the allowed-transition table and the one function that
changes a status and writes the status history the tracker reads.

Every state change goes through ``set_state``; a move the table does not allow is refused with
``STATE_TRANSITION_INVALID`` (a bug, not a user error). A policy decides the order of its stages,
so moves between the "in progress" statuses are all allowed; what is guarded is leaving a final
status, skipping the decision and going back to a draft.
"""

from typing import Any

from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from .enums import IN_PROGRESS_STATES, STATE_INFO, ApplicationState
from .models import Application, ApplicationStatus

S = ApplicationState
_ON_THE_WAY = frozenset(IN_PROGRESS_STATES)
_LEAVE = frozenset({S.WITHDRAWN, S.CANCELLED})
# the decision is taken only by the officer who decides: the CRO, or the verification officer in
# a chain that ends there (requests, older policies); every other status must pass through them
_DECIDING = frozenset({S.AWAITING_FINAL_APPROVAL, S.UNDER_DSCC_VERIFICATION})

ALLOWED: dict[str, frozenset[str]] = {
    S.DRAFT: _ON_THE_WAY | _LEAVE,
    **{
        s: _ON_THE_WAY
        | _LEAVE
        | {S.RETURNED, S.REJECTED, S.FITNESS_FAILED}
        | ({S.REGISTERED} if s in _DECIDING else set())
        # a fitness renewal registers nothing: its chain ends with the countersigned Form-4 (W6.3)
        | ({S.COLLECTED} if s == S.FITNESS_COMPLETED else set())
        for s in IN_PROGRESS_STATES
    },
    # a failed fitness: re-inspection (by setting), a new fee, or the end
    S.FITNESS_FAILED: frozenset(
        {S.FITNESS_FEE_DUE, S.FITNESS_FEE_PAID, S.INSPECTION_SCHEDULED, S.REJECTED} | _LEAVE
    ),
    # corrected and sent back to the step that returned it
    S.RETURNED: _ON_THE_WAY | _LEAVE | {S.REJECTED},
    S.REJECTED: frozenset({S.APPEALED}),
    # upheld (rejected again) or overturned (the decision step opens again)
    S.APPEALED: _ON_THE_WAY | {S.REJECTED},
    # approved: issuance follows (a request without a registration of its own ends here too)
    S.REGISTERED: frozenset({S.READY_FOR_COLLECTION, S.COLLECTED, S.CANCELLED}),
    S.READY_FOR_COLLECTION: frozenset({S.COLLECTED, S.CANCELLED}),
    S.COLLECTED: frozenset(),
    S.CANCELLED: frozenset(),
    S.WITHDRAWN: frozenset(),
}


def can_move(current: str, to: str) -> bool:
    return to == current or to in ALLOWED.get(current, frozenset())


def set_state(
    app: Application,
    to: str,
    *,
    actor: Any = None,
    step: Any = None,
    note: str = "",
) -> Application:
    """Move ``app`` to ``to`` (saved) and record it in the status history. The caller holds the
    application row lock. Moving to the status it already has does nothing."""
    current = app.state
    if to == current:
        return app
    if not can_move(current, to):
        raise BusinessRuleError.from_code("STATE_TRANSITION_INVALID", current=current, to=to)
    ApplicationStatus.objects.create(
        application=app,
        state=to,
        previous_state=current,
        step=step,
        actor=actor if getattr(actor, "pk", None) else None,
        note=note[:500],
        at=timezone.now(),
    )
    app.state = to
    app.save(update_fields=["state", "updated_at"])
    audit.record(  # every status change, also those no person made (payment, booking, system)
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity="workflow.application_status",
        entity_id=app.pk,
        before={"state": current},
        after={"state": to, "step": getattr(step, "code", "") or ""},
    )
    return app


def label(state: str) -> dict[str, str]:
    bn, en, *_ = STATE_INFO.get(state, (state, state, True, "", ""))
    return {"bn": bn, "en": en}


def next_action(state: str) -> dict[str, str]:
    *_, bn, en = STATE_INFO.get(state, ("", "", True, "", ""))
    return {"bn": bn, "en": en}


def citizen_visible(state: str) -> bool:
    return bool(STATE_INFO.get(state, ("", "", True, "", ""))[2])
