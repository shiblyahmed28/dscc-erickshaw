"""Enforcement Celery tasks (X4.1). Safe to repeat."""

from datetime import date

from celery import shared_task


@shared_task(name="enforcement.fine_reminders")
def fine_reminders(today: str | None = None) -> dict[str, int]:
    """Daily: remind the payers of unpaid fines that are due soon or overdue."""
    from . import jobs

    return {"reminded": jobs.remind_fines(date.fromisoformat(today) if today else None)}
