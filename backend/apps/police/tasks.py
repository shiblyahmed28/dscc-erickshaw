from celery import shared_task

from . import jobs


@shared_task(name="police.send_booking_reminders")
def send_booking_reminders() -> dict[str, int]:
    """Every 15 minutes: remind the owners of confirmed inspection bookings."""
    return jobs.send_reminders()
