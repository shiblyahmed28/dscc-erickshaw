"""Gates of a licence chain that needs a visit (X5.2). A policy step lists them by name
(``workflow.gates``); they are checked when the stage is approved.

* ``VISIT_DONE``: no visit is still booked and, where one is required, one was recorded as done
  (required: a manufacturer licence; a new model only when ``MODEL_APPROVAL_REQUIRES_VISIT``).
* ``CHECKLISTS_PASSED``: for every required checklist, the newest signed run passed (a new model:
  the model test; a quota increase: only if the committee started one). A run
  counts when it was signed on or after the day of the last done visit, after the last time the
  application was returned (the applicant may have changed what was tested) and, when a committee
  decides, by somebody who sat on that committee then: other officers who may fill checklists
  cannot answer for it.
"""

from django.utils import timezone

from apps.core import settings_store
from apps.workflow.enums import ApplicationState, ApplicationType, ModelChange
from apps.workflow.models import Application

from . import appointments, checklists
from .enums import (
    AppointmentStatus,
    ChecklistKind,
    ChecklistResult,
    ChecklistRunStatus,
    RoundStatus,
)
from .models import Appointment, ChecklistRun, CommitteeMembership, CommitteeRound


def _visit(app: Application) -> Appointment | None:
    """The latest done visit of the application, if any."""
    return (
        Appointment.objects.filter(
            application=app,
            purpose__in=appointments.purposes_for(app),
            status=AppointmentStatus.DONE,
        )
        .order_by("-date", "-created_at")
        .first()
    )


def _change(app: Application) -> str:
    """What a company's model approval asks for (X5.3); empty for every other application."""
    if app.type != ApplicationType.MODEL_APPROVAL:
        return ""
    return str(((app.form_data or {}).get("licence") or {}).get("change") or "")


def visit_required(app: Application) -> bool:
    """A manufacturer licence always needs the factory visit. A new model needs one only when
    ``MODEL_APPROVAL_REQUIRES_VISIT`` says so; a quota increase never (X5.3, REVISION_X §8.1)."""
    change = _change(app)
    if not change:
        return True
    if change == ModelChange.QUOTA_INCREASE:
        return False
    return bool(settings_store.get_value("MODEL_APPROVAL_REQUIRES_VISIT"))


def visit_done(app: Application) -> bool:
    booked = Appointment.objects.filter(
        application=app,
        purpose__in=appointments.purposes_for(app),
        status=AppointmentStatus.SCHEDULED,
    )
    if booked.exists():  # one that was booked must be recorded, required or not
        return False
    return not visit_required(app) or _visit(app) is not None


def _committee_runs(app: Application, runs: list[ChecklistRun]) -> list[ChecklistRun]:
    """The runs signed by a member of the deciding committee while they sat on it."""
    round_ = (
        CommitteeRound.objects.filter(application=app)
        .exclude(status=RoundStatus.CANCELLED)
        .order_by("-number")
        .first()
    )
    if round_ is None or round_.committee_id is None:
        return runs
    seats = list(CommitteeMembership.objects.filter(committee_id=round_.committee_id))
    return [
        run
        for run in runs
        if run.signed_at is not None
        and any(
            seat.user_id == run.filled_by_id
            and seat.from_at <= run.signed_at
            and (seat.to_at is None or run.signed_at <= seat.to_at)
            for seat in seats
        )
    ]


def _committee_asked(app: Application, kind: str) -> bool:
    """A member of the committee started this checklist: it now has to pass."""
    runs = ChecklistRun.objects.filter(application=app, template__kind=kind)
    members = CommitteeMembership.objects.filter(committee__rounds__application=app).values(
        "user_id"
    )
    return runs.filter(filled_by_id__in=members).exists()


def required_checklists(app: Application) -> tuple[str, ...]:
    kinds = checklists.kinds_for_application(app)
    change = _change(app)
    if not change:
        return kinds
    if change == ModelChange.QUOTA_INCREASE:  # no model test unless the committee asks
        asked = _committee_asked(app, ChecklistKind.MODEL_TEST)
        return (ChecklistKind.MODEL_TEST,) if asked else ()
    return kinds if visit_required(app) else (ChecklistKind.MODEL_TEST,)


def checklists_passed(app: Application) -> bool:
    needs_visit = visit_required(app)
    visit = _visit(app) if needs_visit else None
    kinds = required_checklists(app)
    if needs_visit and (visit is None or not kinds):
        return False
    returned = (
        app.status_history.filter(state=ApplicationState.RETURNED).order_by("-at", "-id").first()
    )
    for kind in kinds:
        signed = ChecklistRun.objects.filter(
            application=app, template__kind=kind, status=ChecklistRunStatus.SIGNED
        ).order_by("-signed_at")
        run = next(iter(_committee_runs(app, list(signed))), None)
        if run is None or run.signed_at is None or run.result != ChecklistResult.PASS:
            return False
        if visit is not None and timezone.localtime(run.signed_at).date() < visit.date:
            return False
        if returned is not None and run.signed_at <= returned.at:
            return False
    return True


def register() -> None:
    from apps.workflow import gates

    gates.register("VISIT_DONE", visit_done, "GATE_VISIT_DONE")
    gates.register("CHECKLISTS_PASSED", checklists_passed, "GATE_CHECKLISTS_PASSED")
