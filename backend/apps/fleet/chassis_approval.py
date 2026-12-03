"""DSCC's review of a manufacturer's submitted chassis (W4.2).

Two steps, each on single rows or on a whole batch:

1. a verification officer (``chassis.verify``) marks a SUBMITTED row Verified, Returned or Rejected;
2. a Verified row goes straight to the CRO (``chassis.approve``), who Approves or Disapproves it.

Only an APPROVED chassis can be found in the Form-1 search. A Returned row goes back to the
manufacturer, who edits and submits it again; Rejected and Disapproved are final (the chassis
number stays on record and is never reused, R-D27). Which roles hold the two permissions is set in
Roles and permissions; this is not the application approval engine (see ADR-W-022).
"""

from collections import defaultdict
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import quota
from .enums import ChassisApproval
from .models import ChassisMaster

VERIFY_DECISIONS = (
    ChassisApproval.VERIFIED,
    ChassisApproval.RETURNED,
    ChassisApproval.REJECTED,
)
_NEEDS_NOTE = (ChassisApproval.RETURNED, ChassisApproval.REJECTED)
_AUDIT: dict[str, str] = {
    ChassisApproval.VERIFIED: AuditAction.APPROVE,
    ChassisApproval.APPROVED: AuditAction.APPROVE,
    ChassisApproval.RETURNED: AuditAction.RETURN,
    ChassisApproval.REJECTED: AuditAction.REJECT,
}


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _rows(
    waiting: str, chassis_ids: list[Any] | None, batch_id: Any, manufacturer_id: Any
) -> list[ChassisMaster]:
    """The rows to act on, locked. Named rows must all be waiting at this step (all or nothing);
    a whole batch takes the rows that are waiting and leaves the others as they are."""
    base = ChassisMaster.objects.select_for_update(of=("self",)).select_related(
        "manufacturer", "batch"
    )
    if chassis_ids:
        found = list(base.filter(pk__in=chassis_ids).order_by("chassis_no"))
        if len(found) != len(set(chassis_ids)):
            raise _err("REVIEW_NOTHING")
        for c in found:
            if c.approval_status != waiting:
                raise _err("REVIEW_WRONG_STATE", chassis_no=c.chassis_no)
        return found
    rows = base.filter(approval_status=waiting)
    if batch_id is not None:
        rows = rows.filter(batch_id=batch_id)
    if manufacturer_id is not None:
        rows = rows.filter(manufacturer_id=manufacturer_id)
    found = list(rows.order_by("chassis_no"))
    if not found:
        raise _err("REVIEW_NOTHING")
    return found


def _apply(
    *,
    actor: Any,
    rows: list[ChassisMaster],
    to: str,
    stage: str,
    note: str,
    request: Any,
) -> None:
    now = timezone.now()
    for c in rows:
        before = c.approval_status
        c.approval_status = to
        if note:
            c.review_note = note
        elif to in (ChassisApproval.VERIFIED, ChassisApproval.APPROVED):
            c.review_note = ""  # an old return reason no longer applies
        if stage == "verify":
            c.verified_by, c.verified_at = actor, now
        else:
            c.decided_by, c.decided_at = actor, now
        c.stamp(actor)
        c.save()
        if to == ChassisApproval.REJECTED:
            quota.give_back(actor=actor, chassis=c)  # X5.4: a rejected chassis frees its place
        audit.record(
            actor=actor,
            action=_AUDIT[to],
            entity="fleet.chassis",
            entity_id=c.pk,
            before={"approval_status": before},
            after={
                "approval_status": to,
                "stage": stage,
                "chassis_no": c.chassis_no,
                "note": note,
            },
            request=request,
        )


def _notify(rows: list[ChassisMaster], *, event: str, decision: str, note: str, actor: Any) -> None:
    by_batch: dict[Any, list[ChassisMaster]] = defaultdict(list)
    for c in rows:
        by_batch[(c.manufacturer_id, c.batch_id)].append(c)
    for (maker_id, batch_id), group in by_batch.items():
        events.emit(
            event,
            payload={
                "manufacturer": str(maker_id),
                "batch": str(batch_id) if batch_id else "",
                "count": len(group),
                "decision": decision,
                "note": note,
            },
            actor=actor,
        )


@transaction.atomic
def verify(
    *,
    actor: Any,
    decision: str,
    chassis_ids: list[Any] | None = None,
    batch_id: Any = None,
    manufacturer_id: Any = None,
    note: str = "",
    request: Any = None,
) -> list[ChassisMaster]:
    """Step 1: mark submitted rows Verified (they go to the CRO), Returned or Rejected."""
    if decision not in VERIFY_DECISIONS:
        raise _err("REVIEW_WRONG_STATE", chassis_no=decision)
    note = note.strip()[:500]
    if decision in _NEEDS_NOTE and not note:
        raise _err("REVIEW_NOTE_REQUIRED")
    rows = _rows(ChassisApproval.SUBMITTED, chassis_ids, batch_id, manufacturer_id)
    _apply(actor=actor, rows=rows, to=decision, stage="verify", note=note, request=request)
    _notify(
        rows,
        event="chassis.batch_verified"
        if decision == ChassisApproval.VERIFIED
        else "chassis.batch_reviewed",
        decision=decision,
        note=note,
        actor=actor,
    )
    return rows


@transaction.atomic
def decide(
    *,
    actor: Any,
    approve: bool,
    chassis_ids: list[Any] | None = None,
    batch_id: Any = None,
    manufacturer_id: Any = None,
    note: str = "",
    request: Any = None,
) -> list[ChassisMaster]:
    """Step 2 (CRO): approve verified rows, or disapprove them (rejected for good)."""
    note = note.strip()[:500]
    if not approve and not note:
        raise _err("REVIEW_NOTE_REQUIRED")
    rows = _rows(ChassisApproval.VERIFIED, chassis_ids, batch_id, manufacturer_id)
    to = ChassisApproval.APPROVED if approve else ChassisApproval.REJECTED
    _apply(actor=actor, rows=rows, to=to, stage="decide", note=note, request=request)
    _notify(
        rows,
        event="chassis.batch_reviewed",
        decision="APPROVED" if approve else "DISAPPROVED",
        note=note,
        actor=actor,
    )
    return rows
