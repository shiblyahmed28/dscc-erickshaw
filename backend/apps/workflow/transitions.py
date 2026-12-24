"""Application status changes (W5.1): the allowed-transition table and the one function that
changes a status and writes the status history the tracker reads.

Every state change goes through ``set_state``; a move the table does not allow is refused with
``STATE_TRANSITION_INVALID`` (a bug, not a user error). A policy decides the order of its stages,
so moves between the "in progress" statuses are all allowed; what is guarded is leaving a final
status, skipping the decision and going back to a draft.
"""

from typing import Any

from django.utils import timezone

from apps.core import audit, city
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.person import nid_limits

from .enums import (
    IN_PROGRESS_STATES,
    ISSUING_TYPES,
    LICENCE_IN_PROGRESS_STATES,
    STATE_INFO,
    TERMINAL_STATES,
    ApplicationState,
    Flag,
)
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

# X3.2: licence applications have their own neutral words. The fee is paid first (the form opens),
# the submit starts the policy, whose stages move freely among the in-progress words; the chain
# ends in ISSUED (the licence exists), REJECTED, WITHDRAWN or CANCELLED.
_LICENCE_WAY = frozenset(LICENCE_IN_PROGRESS_STATES)
ALLOWED.update(
    {
        S.APP_FEE_DUE: frozenset({S.FORM_OPEN}) | _LEAVE,
        # the submit opens the chain at its first stages, never past verification or decision
        S.FORM_OPEN: frozenset({S.SUBMITTED, S.UNDER_VERIFICATION}) | _LEAVE,
        **{
            s: _LICENCE_WAY
            | _LEAVE
            | {S.RETURNED, S.REJECTED}
            | ({S.ISSUED} if s == S.AWAITING_ISSUE else set())
            for s in LICENCE_IN_PROGRESS_STATES
        },
        S.ISSUED: frozenset(),
    }
)
# a returned or appealed licence application goes back to one of its own stages
ALLOWED[S.RETURNED] = ALLOWED[S.RETURNED] | _LICENCE_WAY
ALLOWED[S.APPEALED] = ALLOWED[S.APPEALED] | _LICENCE_WAY


# X6.2: the driving chain is the one licence chain that goes on after the licence exists: the
# learner permit is issued (ISSUED) and the driving exam follows, because the permit must be
# valid while the applicant sits it (ADR-X53). Only the driving licence may leave ISSUED this
# way; every other licence ends there.
_AFTER_ISSUE = frozenset({S.EXAM_SCHEDULED, S.EXAM_PASSED, S.EXAM_FAILED})
_TYPES_AFTER_ISSUE = ("DRIVING_LICENCE",)


def can_move(current: str, to: str) -> bool:
    return to == current or to in ALLOWED.get(current, frozenset())


def can_move_for(current: str, to: str, app_type: str) -> bool:
    """Whether an application of ``app_type`` may move from ``current`` to ``to``.

    The same as ``can_move``, except that the driving licence may leave ``ISSUED`` for the exam
    (X6.2, ADR-X53).
    """
    if current == S.ISSUED and to in _AFTER_ISSUE and app_type in _TYPES_AFTER_ISSUE:
        return True
    return can_move(current, to)


# X3.3: what other apps release when an application ends refused (appointments and their slots)
_END_HOOKS: list[Any] = []


def register_end_hook(fn: Any) -> None:
    """``fn(app, state, actor)`` runs inside the transaction that ends an application as
    REJECTED, WITHDRAWN or CANCELLED (the caller holds the application row lock)."""
    if fn not in _END_HOOKS:
        _END_HOOKS.append(fn)


# an application that ends gives its garage place back (X1.2, G4-2)
_FREES_THE_GARAGE: dict[str, str] = {
    S.REJECTED: "APPLICATION_REJECTED",
    S.WITHDRAWN: "APPLICATION_WITHDRAWN",
    S.CANCELLED: "APPLICATION_CANCELLED",
}


def _free_the_garage(app: Application, reason: str, actor: Any) -> None:
    """Only an application that brought the vehicle in: a refused service request on a
    registered vehicle leaves its garage alone."""
    from apps.fleet import services as fleet_services
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration

    if app.type not in ISSUING_TYPES or not app.vehicle_id:
        return
    if Registration.objects.filter(
        vehicle_id=app.vehicle_id, status__in=LIVE_REGISTRATION_STATUSES
    ).exists():
        return
    others = Application.objects.filter(vehicle_id=app.vehicle_id, type__in=ISSUING_TYPES)
    if others.exclude(pk=app.pk).exclude(state__in=TERMINAL_STATES).exists():
        return  # another application on this vehicle is still open: the place is its own
    fleet_services.close_garage_links(actor=actor, vehicle_id=app.vehicle_id, reason=reason)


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
    if not can_move_for(current, to, str(app.type)):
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
    fields = ["state", "updated_at"]
    if to == S.FITNESS_COMPLETED and Flag.MISSING_FITNESS in app.flags:
        # the certificate exists now: the flag of the submission is no longer true (I-34)
        app.flags = [f for f in app.flags if f != Flag.MISSING_FITNESS]
        fields.append("flags")
    app.save(update_fields=fields)
    if to in _FREES_THE_GARAGE:
        _free_the_garage(app, _FREES_THE_GARAGE[to], actor)
        for hook in _END_HOOKS:
            hook(app, to, actor)
    audit.record(  # every status change, also those no person made (payment, booking, system)
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity="workflow.application_status",
        entity_id=app.pk,
        before={"state": current},
        after={"state": to, "step": getattr(step, "code", "") or ""},
    )
    # X2.6: the counts the national hub holds for this city change with the state (after commit;
    # nothing happens while the hub is off)
    form = app.form_data or {}
    new_owner = (form.get("request") or {}).get("new_owner_id")
    # a request's owner at the time (the seller of a transfer) loses a vehicle too
    nid_limits.report_later(app.applicant_person_id, new_owner, form.get("requested_by"))
    return app


def label(state: str) -> dict[str, str]:
    bn, en, *_ = STATE_INFO.get(state, (state, state, True, "", ""))
    return {"bn": city.fill(bn), "en": city.fill(en)}


def next_action(state: str) -> dict[str, str]:
    *_, bn, en = STATE_INFO.get(state, ("", "", True, "", ""))
    return {"bn": city.fill(bn), "en": city.fill(en)}


# a status where the citizen has something to do is never hidden (X18, CITIZEN_HIDDEN_STATES)
NEVER_HIDDEN = frozenset(
    {
        "DRAFT", "FORM_BOUGHT", "FORM_OPEN", "APP_FEE_DUE", "FITNESS_FEE_DUE",
        "REGISTRATION_FEE_DUE", "LICENCE_FEE_DUE", "RETURNED", "REJECTED", "CANCELLED",
        "WITHDRAWN", "READY_FOR_COLLECTION", "COLLECTED", "REGISTERED", "ISSUED", "APPEALED",
    }
)  # fmt: skip


def hidden_from_citizens() -> frozenset[str]:
    from apps.core import settings_store

    raw = settings_store.get_value("CITIZEN_HIDDEN_STATES") or []
    return frozenset(str(x).strip() for x in raw if str(x).strip()) - NEVER_HIDDEN


def citizen_visible(state: str) -> bool:
    if state in hidden_from_citizens():
        return False
    return bool(STATE_INFO.get(state, ("", "", True, "", ""))[2])


def citizen_state(app: Any) -> str:
    """The status a citizen is shown: the real one, or the last visible one while it is hidden."""
    if citizen_visible(app.state):
        return str(app.state)
    for row in app.status_history.order_by("-at", "-id"):
        if citizen_visible(row.state):
            return str(row.state)
    return "SUBMITTED"
