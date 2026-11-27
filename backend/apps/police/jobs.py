"""Booking reminders (W6.1): a message the day before and a few hours before (both lead times are
police settings). Idempotent: a reminder is sent once per booking and confirmed time."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, settings_store
from apps.core.enums import AuditAction

from . import selectors
from .enums import BookingStatus
from .models import InspectionBooking


def send_reminders() -> dict[str, int]:
    day_hours = int(settings_store.get_value("BOOKING_REMINDER_DAY_HOURS"))
    soon_hours = int(settings_store.get_value("BOOKING_REMINDER_SOON_HOURS"))
    now = timezone.now()
    sent = {"day": 0, "hours": 0}
    for found in selectors.due_for_reminder(now, day_hours=day_hours, soon_hours=soon_hours):
        with transaction.atomic():
            booking = InspectionBooking.objects.select_for_update().get(pk=found.pk)
            if booking.status != BookingStatus.CONFIRMED or booking.scheduled_on is None:
                continue
            left = selectors.when(booking.scheduled_on, booking.start_time) - now  # type: ignore[arg-type]
            if left <= timedelta(0):
                continue
            # the nearer reminder wins when both are due (a booking made late is told once)
            if not booking.reminder_hours_sent and left <= timedelta(hours=soon_hours):
                code, field, key = "booking.reminder_soon", "reminder_hours_sent", "hours"
                booking.reminder_day_sent = True
                booking.reminder_hours_sent = True
            elif not booking.reminder_day_sent and left <= timedelta(hours=day_hours):
                code, field, key = "booking.reminder_day", "reminder_day_sent", "day"
                booking.reminder_day_sent = True
            else:
                continue
            booking.save(update_fields=["reminder_day_sent", "reminder_hours_sent", "updated_at"])
            events.emit(
                code,
                payload={
                    "booking_id": booking.pk,
                    "application_id": booking.application_id,
                    "division_id": booking.division_id,
                },
            )
            audit.record(
                actor=None,
                action=AuditAction.UPDATE,
                entity="police.booking",
                entity_id=booking.pk,
                after={"reminder": field},
            )
            sent[key] += 1
    return sent
