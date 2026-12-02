"""Daily licence jobs (X3.1): expiry and the reminders before it.

Both take an explicit ``today``, handle each licence in its own transaction (one failure does not
stop the others) and claim what they do, so a repeat run does nothing twice: the expiry by the
status change under the row lock, a reminder by a ``LicenceEvent`` with a unique ``dedupe_key``
(licence, last day, days before).
"""

import logging
from datetime import date, timedelta
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, events, settings_store
from apps.core.enums import AuditAction

from .enums import LicenceEventType, LicenceStatus
from .models import Licence, LicenceEvent

logger = logging.getLogger(__name__)
ENTITY = "licensing.licence"


def expire_due(today: date | None = None) -> int:
    """ACTIVE or SUSPENDED licences whose last day is before ``today`` become EXPIRED; the holder
    is told (``licence.expired``). Returns how many expired now."""
    today = today or timezone.localdate()
    due = list(
        Licence.objects.filter(
            status__in=(LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED),
            valid_until__lt=today,
        ).values_list("pk", flat=True)
    )
    done = 0
    for pk in due:
        try:
            if _expire_one(pk, today):
                done += 1
        except Exception:
            logger.exception("licence %s: expiry failed", pk)
    return done


def _expire_one(pk: Any, today: date) -> bool:
    with transaction.atomic():
        licence = Licence.objects.select_for_update().get(pk=pk)
        if licence.status not in (LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED):
            return False
        if licence.valid_until is None or licence.valid_until >= today:
            return False
        before = {"status": licence.status}
        licence.status = LicenceStatus.EXPIRED
        licence.status_reason = "validity ended"
        licence.status_changed_at = timezone.now()
        licence.save(update_fields=["status", "status_reason", "status_changed_at", "updated_at"])
        LicenceEvent.objects.create(
            licence=licence,
            type=LicenceEventType.EXPIRED,
            data={"valid_until": str(licence.valid_until), "previous": before["status"]},
        )
        audit.record(
            actor=None,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=licence.pk,
            before=before,
            after={"status": licence.status, "reason": "validity ended"},
        )
        events.emit(
            "licence.expired",
            payload={"licence": str(licence.pk), "valid_until": str(licence.valid_until)},
            actor=None,
        )
    return True


def reminder_days(today: date) -> list[int]:
    raw = settings_store.get_value("LICENCE_REMINDER_DAYS", on=today) or []
    return sorted({int(d) for d in raw if isinstance(d, int) and d > 0}, reverse=True)


def remind_expiring(today: date | None = None) -> int:
    """Tell the holder of each ACTIVE licence ``d`` days before its last day, for every ``d`` in
    ``LICENCE_REMINDER_DAYS`` (once each: ``licence.expiring``). Returns how many were sent."""
    today = today or timezone.localdate()
    sent = 0
    for days in reminder_days(today):
        last_day = today + timedelta(days=days)
        ids = Licence.objects.filter(status=LicenceStatus.ACTIVE, valid_until=last_day).values_list(
            "pk", flat=True
        )
        for pk in list(ids):
            try:
                if _remind_one(pk, days, last_day):
                    sent += 1
            except Exception:
                logger.exception("licence %s: reminder failed", pk)
    return sent


def _remind_one(pk: Any, days: int, last_day: date) -> bool:
    with transaction.atomic():
        licence = Licence.objects.select_for_update().get(pk=pk)
        if licence.status != LicenceStatus.ACTIVE or licence.valid_until != last_day:
            return False
        try:
            with transaction.atomic():  # the claim: a repeat run finds the key taken
                LicenceEvent.objects.create(
                    licence=licence,
                    type=LicenceEventType.REMINDED,
                    data={"days_left": days, "valid_until": str(last_day)},
                    dedupe_key=f"remind:{licence.pk}:{last_day}:{days}",
                )
        except IntegrityError:
            return False
        events.emit(
            "licence.expiring",
            payload={
                "licence": str(licence.pk),
                "days_left": days,
                "valid_until": str(last_day),
            },
            actor=None,
        )
    return True
