"""Licence committees (X3.4): committees and seats, the rounds a COMMITTEE workflow stage opens,
votes, the chair's decision and the member-secretary's work.

Rules (ADR-X34):

* One active committee per purpose. A round with no active committee waits for one.
* Every sitting member votes (the chair and the member-secretary too) and may change the vote
  until the chair decides. A vote to reject or return needs remarks.
* The chair decides once ``COMMITTEE_QUORUM_PERCENT`` of the sitting members have voted, and may
  decide against the majority; a rejection, a return or such a decision needs remarks.
* The decision acts at once on the application: approve finishes the stage, reject refuses the
  application, return sends it to the applicant (a new round opens after the resubmission).
* The member-secretary sets the factory visit and records whether it took place, attaches
  papers and closes the decided round.
* X5.2: with the final approval of a manufacturer application the chair sets the model quota.

Lock order: application → round (→ appointment → slots, ``appointments``). Committee and seat
changes lock the committee row.
"""

from collections.abc import Callable, Iterable
from datetime import date, time
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone

from apps.core import audit, events, settings_store
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.core.permissions import user_has_permission
from apps.iam.models import COMMITTEE_SEAT_KINDS, Role, User, organisation_kind_of
from apps.workflow.enums import (
    LICENCE_IN_PROGRESS_STATES,
    ApplicationType,
    EventType,
    StepStatus,
)
from apps.workflow.models import Application, ApplicationStep

from . import appointments
from .appointments import licence_kind_of
from .enums import (
    PERMISSION_OF_SEAT,
    ROUND_OF_STEP,
    AppointmentPurpose,
    AppointmentStatus,
    CommitteePurpose,
    CommitteeRole,
    RoundStatus,
    VoteChoice,
)
from .models import (
    Appointment,
    Committee,
    CommitteeAttachment,
    CommitteeMembership,
    CommitteeRound,
    CommitteeVote,
)

# technical bound of a quota (a column limit, not a rule)
MAX_QUOTA = 1_000_000

DecisionHook = Callable[[Application, CommitteeRound, Any], None]
_decision_hooks: dict[str, DecisionHook] = {}


def register_decision_hook(application_type: str, hook: DecisionHook) -> None:
    """``hook(app, round, actor)`` runs inside the decision's transaction, after it has acted on
    the application (X5.2: the module tells its applicant)."""
    _decision_hooks[application_type] = hook


def needs_quota(round_: CommitteeRound) -> bool:
    """The final approval of a manufacturer application carries the model quota (X5.2), and so
    does that of a company's model approval (X5.3: the quota, or the number added to it)."""
    app = round_.application
    company_model = app.type == ApplicationType.MODEL_APPROVAL and bool(
        ((app.form_data or {}).get("licence") or {}).get("change")
    )
    return (
        app.type == ApplicationType.MANUFACTURER_LICENCE or company_model
    ) and round_.step.is_final


PAGE = "page.committee"
VOTE = "committee.vote"
DECIDE = "committee.decide"
SECRETARY = "committee.secretary"
COMMITTEE_FIELDS = ("name_bn", "name_en", "purpose", "is_active")
_AUDIT_OF: dict[str, AuditAction] = {
    VoteChoice.APPROVE: AuditAction.APPROVE,
    VoteChoice.REJECT: AuditAction.REJECT,
    VoteChoice.RETURN: AuditAction.RETURN,
}


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _conflict(code: str) -> BusinessRuleError:
    return ConflictError.from_code(code)


def _actor(actor: Any) -> Any:
    return actor if getattr(actor, "pk", None) else None


# ------------------------------------------------------------------ committees and seats


@transaction.atomic
def save_committee(
    *, actor: Any, committee: Committee | None = None, request: Any = None, **fields: Any
) -> Committee:
    """Form a committee, or change one. ``is_active=False`` retires it and ends its seats: a
    retired committee's members keep no access, and restoring it does not seat them again."""
    unknown = set(fields) - set(COMMITTEE_FIELDS)
    if unknown:
        raise TypeError(f"unknown committee fields: {sorted(unknown)}")
    if committee is None:
        obj, before, action = Committee(), None, AuditAction.CREATE
    else:
        obj = Committee.objects.select_for_update().get(pk=committee.pk)
        before, action = audit.snapshot(obj, COMMITTEE_FIELDS), AuditAction.UPDATE
    old_purpose, was_active = obj.purpose, committee is not None and obj.is_active
    for name, value in fields.items():
        setattr(obj, name, value)
    if (
        not obj.name_bn.strip()
        or not obj.name_en.strip()
        or obj.purpose not in CommitteePurpose.values
    ):
        raise _err("COMMITTEE_INVALID")
    if committee is not None:
        if obj.purpose != old_purpose and obj.rounds.exists():
            raise _err("COMMITTEE_PURPOSE_FIXED")
        if was_active and not obj.is_active and obj.rounds.filter(status=RoundStatus.OPEN).exists():
            raise _err("COMMITTEE_HAS_OPEN_ROUNDS")
    obj.stamp(actor)
    try:
        with transaction.atomic():
            obj.save()
    except IntegrityError:
        raise _conflict("COMMITTEE_PURPOSE_TAKEN") from None
    audit.record(
        actor=actor,
        action=action,
        entity="licensing.committee",
        entity_id=obj.pk,
        before=before,
        after=audit.snapshot(obj, COMMITTEE_FIELDS),
        request=request,
    )
    if obj.is_active:
        attach_waiting_rounds(obj, actor=actor)
    elif committee is not None:
        for seat in CommitteeMembership.objects.select_for_update().filter(
            committee=obj, to_at__isnull=True
        ):
            _end_seat(seat, actor=actor, request=request)
    return obj


def seat_candidates() -> list[User]:
    """Who may be put on a committee: users of the Committee, DSCC or Police organisations who
    hold ``page.committee`` and ``committee.vote`` today."""
    from apps.workflow import engine

    seen: dict[Any, User] = {}
    roles = Role.objects.filter(is_active=True, role_permissions__permission__code=VOTE)
    for role in roles.distinct():
        for assignment in engine.role_assignments(role):
            user = assignment.user
            if (
                user.pk not in seen
                and organisation_kind_of(user) in COMMITTEE_SEAT_KINDS
                and user_has_permission(user, PAGE)
            ):
                seen[user.pk] = user
    return sorted(seen.values(), key=lambda u: (u.full_name_en or u.email).lower())


@transaction.atomic
def add_member(
    *, actor: Any, committee: Committee, user_id: Any, role: str, request: Any = None
) -> CommitteeMembership:
    locked = Committee.objects.select_for_update().get(pk=committee.pk)
    if not locked.is_active:
        raise _err("COMMITTEE_INACTIVE")
    user = next((u for u in seat_candidates() if str(u.pk) == str(user_id)), None)
    needed = PERMISSION_OF_SEAT.get(role, "")
    if user is None or role not in CommitteeRole.values:
        raise _err("COMMITTEE_USER_INVALID")
    if needed and not user_has_permission(user, needed):
        raise _err("COMMITTEE_USER_INVALID")
    seat = CommitteeMembership(committee=locked, user=user, role=role)
    seat.stamp(actor)
    try:
        with transaction.atomic():
            seat.save()
    except IntegrityError:
        raise _conflict("COMMITTEE_SEAT_TAKEN") from None
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="licensing.committee_membership",
        entity_id=seat.pk,
        after={"committee": str(locked.pk), "user": str(user.pk), "role": role},
        request=request,
    )
    # rounds already open (also one that waited for the committee) are news to the new member
    for round_ in CommitteeRound.objects.filter(committee=locked, status=RoundStatus.OPEN):
        _tell("committee.round_opened", round_, actor, only=[str(user.pk)])
    return seat


@transaction.atomic
def end_member(
    *, actor: Any, membership: CommitteeMembership, request: Any = None
) -> CommitteeMembership:
    Committee.objects.select_for_update().get(pk=membership.committee_id)
    seat = CommitteeMembership.objects.select_for_update().get(pk=membership.pk)
    if seat.to_at is not None:
        raise _conflict("COMMITTEE_SEAT_ENDED")
    _end_seat(seat, actor=actor, request=request)
    return seat


def _end_seat(seat: CommitteeMembership, *, actor: Any, request: Any) -> None:
    """Close an open seat (the caller holds the committee row lock): the person leaves the
    committee's scheduled visits, and nothing opens for them through it any more."""
    seat.to_at = timezone.now()
    seat.stamp(actor)
    seat.save(update_fields=["to_at", "updated_at", "updated_by"])
    appointments.drop_officer(
        seat.user,
        CommitteeRound.objects.filter(committee_id=seat.committee_id).values("application_id"),
        actor=actor,
        reason="COMMITTEE_SEAT_ENDED",
    )
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="licensing.committee_membership",
        entity_id=seat.pk,
        before={"to_at": None},
        after={"to_at": seat.to_at.isoformat(), "user": str(seat.user_id), "role": seat.role},
        request=request,
    )


def sitting_members(committee_id: Any) -> list[CommitteeMembership]:
    """The seats that count now: not ended, an active user who may still vote."""
    seats = (
        CommitteeMembership.objects.filter(
            committee_id=committee_id, to_at__isnull=True, user__is_active=True
        )
        .select_related("user__organisation")
        .order_by("from_at", "created_at")
    )
    return [s for s in seats if user_has_permission(s.user, VOTE)]


def seat_of(user: Any, committee_id: Any) -> CommitteeMembership | None:
    if committee_id is None:
        return None
    return next((s for s in sitting_members(committee_id) if s.user_id == user.pk), None)


# ------------------------------------------------------------------ rounds


def purpose_of(app: Application) -> str | None:
    """The committee purpose of a licence application (a renewal: of the licence it renews)."""
    kind = licence_kind_of(app)
    return kind if kind in CommitteePurpose.values else None


def open_round(app: Application, step: ApplicationStep, *, actor: Any) -> CommitteeRound:
    """A COMMITTEE stage opened (the engine; the application row is locked): a new round, for the
    active committee of the purpose, or waiting for one."""
    cancel_open_rounds(app, actor=actor, step_ids=[step.pk])
    # locked, so that a retirement in another transaction cannot leave the round behind
    committee = (
        Committee.objects.select_for_update()
        .filter(purpose=purpose_of(app) or "", is_active=True)
        .first()
    )
    number = (
        CommitteeRound.objects.filter(application=app).aggregate(n=Max("number"))["n"] or 0
    ) + 1
    round_ = CommitteeRound(
        application=app,
        committee=committee,
        step=step,
        purpose=ROUND_OF_STEP.get(step.code, "DOCUMENTS"),
        number=number,
    )
    round_.stamp(_actor(actor))
    round_.save()
    appointments.sync_visit_state(app, actor=actor)  # a visit may have been set already (X5.2)
    audit.record(
        actor=_actor(actor),
        action=AuditAction.CREATE,
        entity="licensing.committee_round",
        entity_id=round_.pk,
        after={
            "application": str(app.pk),
            "number": number,
            "purpose": round_.purpose,
            "committee": str(committee.pk) if committee else None,
        },
    )
    if committee is not None:
        _tell("committee.round_opened", round_, actor)
    return round_


def attach_waiting_rounds(committee: Committee, *, actor: Any) -> int:
    """Rounds that waited for a committee of this purpose are now this one's."""
    waiting = (
        CommitteeRound.objects.select_for_update(of=("self",))
        .select_related("application")
        .filter(committee__isnull=True, status=RoundStatus.OPEN)
    )
    taken = 0
    for round_ in waiting:
        if purpose_of(round_.application) != committee.purpose:
            continue
        round_.committee = committee
        round_.stamp(_actor(actor))
        round_.save(update_fields=["committee", "updated_at", "updated_by"])
        audit.record(
            actor=_actor(actor),
            action=AuditAction.UPDATE,
            entity="licensing.committee_round",
            entity_id=round_.pk,
            before={"committee": None},
            after={"committee": str(committee.pk)},
        )
        _tell("committee.round_opened", round_, actor)
        taken += 1
    return taken


def cancel_open_rounds(
    app: Application, *, actor: Any = None, step_ids: Iterable[Any] | None = None
) -> None:
    """Open rounds whose stage is closed without a decision (the application was returned,
    refused or withdrawn elsewhere, or the stage opens again). The caller holds the application
    row lock."""
    rounds = CommitteeRound.objects.select_for_update().filter(
        application=app, status=RoundStatus.OPEN
    )
    if step_ids is not None:
        rounds = rounds.filter(step_id__in=list(step_ids))
    for round_ in rounds:
        round_.status = RoundStatus.CANCELLED
        round_.stamp(_actor(actor))
        round_.save(update_fields=["status", "updated_at", "updated_by"])
        audit.record(
            actor=_actor(actor),
            action=AuditAction.UPDATE,
            entity="licensing.committee_round",
            entity_id=round_.pk,
            before={"status": RoundStatus.OPEN},
            after={"status": RoundStatus.CANCELLED},
        )


def _tell(code: str, round_: CommitteeRound, actor: Any, only: list[str] | None = None) -> None:
    payload: dict[str, Any] = {
        "round": str(round_.pk),
        "application_id": str(round_.application_id),
    }
    if only is not None:
        payload["members"] = only
    events.emit(code, payload=payload, actor=_actor(actor))


# ------------------------------------------------------------------ voting and deciding


def _locked(round_: CommitteeRound) -> tuple[Application, CommitteeRound]:
    app = Application.objects.select_for_update().get(pk=round_.application_id)
    locked = (
        CommitteeRound.objects.select_for_update(of=("self",))
        .select_related("step", "committee")
        .get(pk=round_.pk)
    )
    return app, locked


def _locked_open(round_: CommitteeRound) -> tuple[Application, CommitteeRound]:
    app, locked = _locked(round_)
    if (
        locked.status != RoundStatus.OPEN
        or locked.step.status != StepStatus.ACTIVE
        or app.state not in LICENCE_IN_PROGRESS_STATES
    ):
        raise _conflict("ROUND_NOT_OPEN")
    if locked.committee_id is None:
        raise _err("ROUND_NO_COMMITTEE")
    return app, locked


def _require_seat(
    actor: Any, round_: CommitteeRound, permission: str, role: str | None = None
) -> CommitteeMembership:
    """The actor sits on the round's committee (in ``role``, when given) and holds the right."""
    seat = seat_of(actor, round_.committee_id)
    if seat is None or (role and seat.role != role) or not user_has_permission(actor, permission):
        bn, en = message_pair("ROUND_NOT_MEMBER")
        raise BusinessRuleError("ROUND_NOT_MEMBER", bn, en, status=403)
    return seat


@transaction.atomic
def vote(
    *, actor: Any, round: CommitteeRound, choice: str, remarks: str = "", request: Any = None
) -> CommitteeVote:
    _, locked = _locked_open(round)
    _require_seat(actor, locked, VOTE)
    remarks = remarks.strip()[:1000]
    if choice not in VoteChoice.values:
        raise _err("validation")
    if choice != VoteChoice.APPROVE and not remarks:
        raise _err("VOTE_REMARKS_REQUIRED")
    row = CommitteeVote.objects.filter(round=locked, member=actor).first()
    before = {"choice": row.choice, "remarks": row.remarks} if row else None
    if row is None:
        row = CommitteeVote(round=locked, member=actor)
    row.choice, row.remarks, row.at = choice, remarks, timezone.now()
    row.stamp(actor)
    row.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE if before else AuditAction.CREATE,
        entity="licensing.committee_vote",
        entity_id=row.pk,
        before=before,
        after={"round": str(locked.pk), "choice": choice, "remarks": remarks},
        request=request,
    )
    return row


def tally(round_: CommitteeRound) -> dict[str, Any]:
    """The quorum and the counts as they stand: only votes of sitting members count."""
    seats = sitting_members(round_.committee_id) if round_.committee_id else []
    sitting = {s.user_id for s in seats}
    counts = {c: 0 for c in VoteChoice.values}
    for row in round_.votes.all():
        if row.member_id in sitting:
            counts[row.choice] += 1
    voted = sum(counts.values())
    percent = int(settings_store.get_value("COMMITTEE_QUORUM_PERCENT"))
    # whole members: the smallest number that reaches the percent
    needed = max(1, -(-len(seats) * percent // 100))
    return {
        "percent": percent,
        "members": len(seats),
        "needed": needed,
        "voted": voted,
        "met": bool(seats) and voted >= needed,
        "counts": counts,
    }


def _majority(counts: dict[str, int]) -> str | None:
    """The one choice with the most votes, or None when two share the lead."""
    top = max(counts.values())
    leading = [c for c, n in counts.items() if n == top and n > 0]
    return leading[0] if len(leading) == 1 else None


def _name(user: Any) -> dict[str, str]:
    return {
        "bn": user.full_name_bn or user.full_name_en or user.email,
        "en": user.full_name_en or user.full_name_bn or user.email,
    }


def snapshot(round_: CommitteeRound, numbers: dict[str, Any]) -> dict[str, Any]:
    """Who sat and how each voted, kept with the decision (the minutes print this)."""
    votes = {v.member_id: v for v in round_.votes.select_related("member__organisation")}

    def row(user: Any, role: str, counted: bool) -> dict[str, Any]:
        cast = votes.get(user.pk)
        org = user.organisation
        return {
            "user": str(user.pk),
            "name": _name(user),
            "designation": user.designation_bn or user.designation_en,
            "organisation": {"bn": org.name_bn, "en": org.name_en} if org else None,
            "role": role,
            "counted": counted,
            "choice": cast.choice if cast else "",
            "remarks": cast.remarks if cast else "",
            "at": cast.at.isoformat() if cast else None,
        }

    seats = sitting_members(round_.committee_id)
    members = [row(s.user, s.role, True) for s in seats]
    sitting = {s.user_id for s in seats}
    # a vote cast by someone who left before the decision is kept, and not counted
    members += [row(v.member, "", False) for k, v in votes.items() if k not in sitting]
    return {**numbers, "list": members}


@transaction.atomic
def decide(
    *,
    actor: Any,
    round: CommitteeRound,
    decision: str,
    remarks: str = "",
    quota: int | None = None,
    request: Any = None,
) -> CommitteeRound:
    """The chair's decision, once the quorum is met; it acts on the application at once."""
    from apps.workflow import approvals, engine

    app, locked = _locked_open(round)
    # seats cannot change while the decision counts them
    if locked.committee is None:  # pragma: no cover - _locked_open refused it
        raise _err("ROUND_NO_COMMITTEE")
    Committee.objects.select_for_update().get(pk=locked.committee.pk)
    _require_seat(actor, locked, DECIDE, CommitteeRole.CHAIR)
    remarks = remarks.strip()[:1000]
    if decision not in VoteChoice.values:
        raise _err("validation")
    numbers = tally(locked)
    if not numbers["met"]:
        raise _err(
            "QUORUM_NOT_MET",
            needed=numbers["needed"],
            total=numbers["members"],
            voted=numbers["voted"],
        )
    plain_approval = (
        decision == VoteChoice.APPROVE and _majority(numbers["counts"]) == VoteChoice.APPROVE
    )
    if not plain_approval and not remarks:
        raise _err("DECISION_REMARKS_REQUIRED")
    shortest = approvals.reject_min_chars()
    if decision == VoteChoice.REJECT and len(remarks) < shortest:
        raise _err("COMMITTEE_REJECT_REASON", min=shortest)
    if decision == VoteChoice.APPROVE:
        failed = approvals.gate_failures(app, locked.step)
        if failed:
            raise BusinessRuleError(
                failed[0]["gate"], failed[0]["message_bn"], failed[0]["message_en"]
            )

    # the quota goes with the approval that needs one, and with nothing else
    allowed_number = None
    if decision == VoteChoice.APPROVE and needs_quota(locked):
        if quota is None or not 1 <= quota <= MAX_QUOTA:
            raise _err("COMMITTEE_QUOTA_REQUIRED")
        allowed_number = quota

    locked.status = RoundStatus.DECIDED
    locked.quota = allowed_number
    locked.decision = decision
    locked.decision_remarks = remarks
    locked.decided_by = actor
    locked.decided_at = timezone.now()
    locked.summary = snapshot(locked, numbers)
    locked.stamp(actor)
    locked.save()
    audit.record(
        actor=actor,
        action=_AUDIT_OF[decision],
        entity="licensing.committee_round",
        entity_id=locked.pk,
        before={"status": RoundStatus.OPEN},
        after={
            "application": str(app.pk),
            "decision": decision,
            "remarks": remarks,
            "quota": allowed_number,
            "counts": numbers["counts"],
            "voted": numbers["voted"],
            "members": numbers["members"],
            "quorum_percent": numbers["percent"],
        },
        request=request,
    )
    step = locked.step
    if decision == VoteChoice.APPROVE:
        engine.finish_committee_step(app, step, actor=actor, note=remarks)
    elif decision == VoteChoice.REJECT:
        approvals.reject_by_committee(
            actor=actor, application=app, step=step, reason=remarks, request=request
        )
    else:
        approvals.return_by_committee(actor=actor, application=app, step=step, reason=remarks)
    _tell("committee.decided", locked, actor)
    hook = _decision_hooks.get(app.type)
    if hook is not None:
        hook(app, locked, actor)
    _minutes_after_commit(locked)
    return locked


def _minutes_after_commit(round_: CommitteeRound) -> None:
    from . import tasks

    round_id = str(round_.pk)
    transaction.on_commit(lambda: tasks.make_committee_minutes.delay(round_id))


# ------------------------------------------------------------------ the member-secretary


def require_documents_approved(app: Application) -> None:
    """A manufacturer's factory visit is held and judged only after the committee has approved
    the documents (REVISION_X §8.1). The visit may be **booked** before that (X3.4)."""
    waiting = app.workflow_steps.filter(
        code="COMMITTEE_DOCUMENTS", status__in=(StepStatus.PENDING, StepStatus.ACTIVE)
    )
    if waiting.exists():
        raise _conflict("VISIT_BEFORE_DOCUMENTS")


def may_set_visit(round_: CommitteeRound) -> bool:
    """The application's latest round that was not cancelled, of an active committee."""
    latest = (
        CommitteeRound.objects.filter(application_id=round_.application_id)
        .exclude(status=RoundStatus.CANCELLED)
        .order_by("-number")
        .values_list("pk", flat=True)
        .first()
    )
    return latest == round_.pk and round_.committee is not None and round_.committee.is_active


@transaction.atomic
def schedule_visit(
    *,
    actor: Any,
    round: CommitteeRound,
    day: date,
    start_time: time | None = None,
    end_time: time | None = None,
    location: str = "",
    reason: str = "",
    request: Any = None,
) -> Appointment:
    """Set (or move) the application's factory visit; every sitting member who may open
    appointments is put on it, so that they can fill its checklists. Officers who are not of this
    committee stay on a moved visit, and so does its place when no new one is given. Only the
    application's latest round, of an active committee, sets the visit."""
    app, locked = _locked(round)
    _require_seat(actor, locked, SECRETARY, CommitteeRole.SECRETARY)
    if not may_set_visit(locked):
        raise _conflict("ROUND_NOT_CURRENT")
    current = Appointment.objects.filter(
        application=app,
        purpose=AppointmentPurpose.FACTORY_VISIT,
        status=AppointmentStatus.SCHEDULED,
    ).first()
    allowed = {str(u.pk) for u in appointments.assignable_officers()}
    officers = [
        str(s.user_id) for s in sitting_members(locked.committee_id) if str(s.user_id) in allowed
    ]
    if current is not None:
        ours = set(
            CommitteeMembership.objects.filter(committee=locked.committee).values_list(
                "user_id", flat=True
            )
        )
        officers += [
            str(u.pk) for u in current.officers.all() if u.pk not in ours and str(u.pk) in allowed
        ]
    when: dict[str, Any] = {
        "day": day,
        "start_time": start_time,
        "end_time": end_time,
        "location": location,
        "officer_ids": officers,
    }
    if current is not None:
        if not location.strip():
            when["place"] = current.place
            when["location"] = current.location
        return appointments.reschedule(actor=actor, appointment=current, reason=reason, **when)
    return appointments.schedule(
        actor=actor, application=app, purpose=AppointmentPurpose.FACTORY_VISIT, **when
    )


@transaction.atomic
def record_visit(*, actor: Any, round: CommitteeRound, status: str) -> Appointment:
    """The member-secretary says whether the factory visit took place, from its day on: the
    post-visit approval needs a visit marked done (X5.2). Same round rule as setting it."""
    app, locked = _locked(round)
    _require_seat(actor, locked, SECRETARY, CommitteeRole.SECRETARY)
    if not may_set_visit(locked):
        raise _conflict("ROUND_NOT_CURRENT")
    current = Appointment.objects.filter(
        application=app,
        purpose=AppointmentPurpose.FACTORY_VISIT,
        status=AppointmentStatus.SCHEDULED,
    ).first()
    if current is None:
        raise _conflict("APPOINTMENT_NOT_OPEN")
    return appointments.record_outcome(actor=actor, appointment=current, status=status)


@transaction.atomic
def attach(
    *, actor: Any, round: CommitteeRound, file_id: Any, request: Any = None
) -> CommitteeAttachment:
    app, locked = _locked(round)
    _require_seat(actor, locked, SECRETARY, CommitteeRole.SECRETARY)
    if locked.status in (RoundStatus.CLOSED, RoundStatus.CANCELLED):
        raise _conflict("ROUND_CLOSED")
    file = File.objects.filter(
        pk=file_id, uploaded_by=actor, purpose=FilePurpose.COMMITTEE_FILE
    ).first()
    if file is None:
        raise _err("COMMITTEE_FILE_INVALID")
    row = CommitteeAttachment(round=locked, file=file)
    row.stamp(actor)
    try:
        with transaction.atomic():
            row.save()
    except IntegrityError:
        raise _conflict("COMMITTEE_FILE_INVALID") from None
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="licensing.committee_attachment",
        entity_id=row.pk,
        after={"round": str(locked.pk), "file": str(file.pk), "application": str(app.pk)},
        request=request,
    )
    if locked.status == RoundStatus.DECIDED:
        _minutes_after_commit(locked)
    return row


@transaction.atomic
def close(*, actor: Any, round: CommitteeRound, request: Any = None) -> CommitteeRound:
    """Close a decided round: no more papers; the minutes are made again with all of them."""
    app, locked = _locked(round)
    _require_seat(actor, locked, SECRETARY, CommitteeRole.SECRETARY)
    if locked.status == RoundStatus.CLOSED:
        raise _conflict("ROUND_CLOSED")
    if locked.status != RoundStatus.DECIDED:
        raise _err("ROUND_NOT_DECIDED")
    locked.status = RoundStatus.CLOSED
    locked.closed_by = actor
    locked.closed_at = timezone.now()
    locked.stamp(actor)
    locked.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="licensing.committee_round",
        entity_id=locked.pk,
        before={"status": RoundStatus.DECIDED},
        after={"status": RoundStatus.CLOSED, "application": str(app.pk)},
        request=request,
    )
    from apps.workflow.services import record_event

    record_event(
        application=app,
        event=EventType.COMMENT,
        actor=actor,
        data={"committee_round_closed": locked.number},
    )
    _minutes_after_commit(locked)
    return locked
