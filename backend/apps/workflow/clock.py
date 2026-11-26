"""The 30-working-day decision clock (Rule 4(3), W5.1).

It starts when the registration fee is paid (``formally_received_on``, ``legal_due_on`` = +30
working days, rule ``DECISION_SLA_WD``). A daily job warns at the working days left in the DSCC
setting ``DECISION_WARN_DAYS`` (default 15, 7, 5) and, when ``DECISION_ESCALATE_ON_DUE`` is on,
raises the overdue alarm once the day has passed. Each notice goes out once per application (the
sent state is kept on the application, not found by scanning the event log).
"""

from datetime import date

from django.db.models import Q
from django.utils import timezone

from apps.core import calendar, events, settings_store

from .enums import ApplicationState
from .models import Application

# the clock runs while DSCC owes the decision (a returned application waits for the applicant)
WATCHED = (
    ApplicationState.REGISTRATION_FEE_PAID,
    ApplicationState.UNDER_DSCC_VERIFICATION,
    ApplicationState.AWAITING_FINAL_APPROVAL,
)


def days_left(app: Application, today: date | None = None) -> int | None:
    if app.legal_due_on is None:
        return None
    return calendar.working_days_between(today or timezone.localdate(), app.legal_due_on)


def run(today: date | None = None) -> dict[str, int]:
    """Send the due notices. A warning goes out for the nearest threshold that has been reached and
    not yet sent, so a day the job missed does not lose it (the days left in the notice are the
    real ones). Each notice is claimed with a conditional update, so it goes out once."""
    today = today or timezone.localdate()
    warn_at = sorted(
        {int(d) for d in (settings_store.get_value("DECISION_WARN_DAYS", default=[]) or [])},
        reverse=True,
    )
    escalate = bool(settings_store.get_value("DECISION_ESCALATE_ON_DUE", default=False))
    counts = {"warned": 0, "overdue": 0}
    for app in Application.objects.filter(legal_due_on__isnull=False, state__in=WATCHED):
        due: date = app.legal_due_on  # type: ignore[assignment]
        left = calendar.working_days_between(today, due)
        reached = [t for t in warn_at if left <= t]
        threshold = min(reached) if reached else None
        if (
            threshold is not None
            and today <= due
            and (app.decision_warned_days is None or threshold < app.decision_warned_days)
            and _claim_warning(app, threshold)
        ):
            events.emit(
                "application.decision_warning",
                payload={
                    "application_id": str(app.pk),
                    "days_left": left,
                    "threshold": threshold,
                    "due_on": due.isoformat(),
                },
            )
            counts["warned"] += 1
        if (
            escalate
            and today > due
            and not app.decision_overdue_notified
            and Application.objects.filter(pk=app.pk, decision_overdue_notified=False).update(
                decision_overdue_notified=True
            )
        ):
            events.emit(
                "application.decision_overdue",
                payload={"application_id": str(app.pk), "due_on": due.isoformat()},
            )
            counts["overdue"] += 1
    return counts


def _claim_warning(app: Application, threshold: int) -> bool:
    """Record the threshold as sent unless another run already has (or sent a nearer one)."""
    return bool(
        Application.objects.filter(pk=app.pk)
        .filter(Q(decision_warned_days__isnull=True) | Q(decision_warned_days__gt=threshold))
        .update(decision_warned_days=threshold)
    )
