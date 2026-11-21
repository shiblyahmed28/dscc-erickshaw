"""Task deadlines on working days (BUSINESS_RULES §4.1, ARCHITECTURE §5).

A task is due ``sla_working_days`` after it opened. GREEN while there is time, AMBER when two
working days or 20 % of the allowance are left, RED once overdue. A clarification pauses the clock:
the working days spent waiting are added to the due date when the answer arrives.
"""

from datetime import date, datetime

from django.utils import timezone

from apps.core import calendar

from .enums import SlaState

AMBER_DAYS = 2
AMBER_SHARE = 0.2


def due_on_for(activated_on: date, sla_working_days: int) -> date:
    return calendar.add_working_days(activated_on, sla_working_days)


def state_for(due_on: date | None, sla_working_days: int, today: date) -> str:
    """GREEN / AMBER / RED for a task due on ``due_on``."""
    if due_on is None:
        return SlaState.GREEN
    if today > due_on:
        return SlaState.RED
    left = calendar.working_days_between(today, due_on)
    if left <= AMBER_DAYS or left <= AMBER_SHARE * max(sla_working_days, 1):
        return SlaState.AMBER
    return SlaState.GREEN


def extend_for_pause(due_on: date, paused_at: datetime, resumed_on: date) -> tuple[date, int]:
    """New due date and the working days the pause lasted."""
    start = timezone.localtime(paused_at).date()
    waited = max(calendar.working_days_between(start, resumed_on), 0)
    return (calendar.add_working_days(due_on, waited) if waited else due_on), waited
