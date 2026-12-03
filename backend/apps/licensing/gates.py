"""Gates of a licence chain that needs a visit (X5.2). A policy step lists them by name
(``workflow.gates``); they are checked when the stage is approved.

* ``VISIT_DONE``: a visit of the kind's purpose was recorded as done, and none is still booked.
* ``CHECKLISTS_PASSED``: for every checklist of the kind, the newest signed run passed. A run
  counts when it was signed on or after the day of the last done visit, after the last time the
  application was returned (the applicant may have changed what was tested) and, when a committee
  decides, by somebody who sat on that committee then: other officers who may fill checklists
  cannot answer for it.
"""

from django.utils import timezone

from apps.workflow.enums import ApplicationState
from apps.workflow.models import Application

from . import appointments, checklists
from .enums import AppointmentStatus, ChecklistResult, ChecklistRunStatus, RoundStatus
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


def visit_done(app: Application) -> bool:
    booked = Appointment.objects.filter(
        application=app,
        purpose__in=appointments.purposes_for(app),
        status=AppointmentStatus.SCHEDULED,
    )
    return _visit(app) is not None and not booked.exists()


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


def checklists_passed(app: Application) -> bool:
    visit = _visit(app)
    kinds = checklists.kinds_for(app)
    if visit is None or not kinds:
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
        if timezone.localtime(run.signed_at).date() < visit.date:
            return False
        if returned is not None and run.signed_at <= returned.at:
            return False
    return True


def register() -> None:
    from apps.workflow import gates

    gates.register("VISIT_DONE", visit_done, "GATE_VISIT_DONE")
    gates.register("CHECKLISTS_PASSED", checklists_passed, "GATE_CHECKLISTS_PASSED")
