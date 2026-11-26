"""The 30-working-day decision clock (Rule 4(3), W5.1).

It starts when the registration fee is paid (``formally_received_on``, ``legal_due_on`` = +30
working days, rule ``DECISION_SLA_WD``). A daily job warns at the working days left in the DSCC
setting ``DECISION_WARN_DAYS`` (default 15, 7, 5) and, when ``DECISION_ESCALATE_ON_DUE`` is on,
raises the overdue alarm once the day has passed. Each notice goes out once per application.
"""

from datetime import date
from typing import Any

from django.utils import timezone

from apps.core import calendar, events, settings_store
from apps.core.models import EventLog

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


def _sent(code: str, app: Application, **match: Any) -> bool:
    lookup = {f"payload__{k}": v for k, v in match.items()}
    return EventLog.objects.filter(
        code=code, payload__application_id=str(app.pk), **lookup
    ).exists()


def run(today: date | None = None) -> dict[str, int]:
    today = today or timezone.localdate()
    warn_at = {int(d) for d in (settings_store.get_value("DECISION_WARN_DAYS", default=[]) or [])}
    escalate = bool(settings_store.get_value("DECISION_ESCALATE_ON_DUE", default=False))
    counts = {"warned": 0, "overdue": 0}
    for app in Application.objects.filter(legal_due_on__isnull=False, state__in=WATCHED):
        left = calendar.working_days_between(today, app.legal_due_on)  # type: ignore[arg-type]
        if left in warn_at and not _sent("application.decision_warning", app, days_left=left):
            events.emit(
                "application.decision_warning",
                payload={
                    "application_id": str(app.pk),
                    "days_left": left,
                    "due_on": app.legal_due_on.isoformat(),  # type: ignore[union-attr]
                },
            )
            counts["warned"] += 1
        if escalate and today > app.legal_due_on and not _sent("application.decision_overdue", app):  # type: ignore[operator]
            events.emit(
                "application.decision_overdue",
                payload={
                    "application_id": str(app.pk),
                    "due_on": app.legal_due_on.isoformat(),  # type: ignore[union-attr]
                },
            )
            counts["overdue"] += 1
    return counts
