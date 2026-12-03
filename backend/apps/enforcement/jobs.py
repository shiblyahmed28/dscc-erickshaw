"""Daily fine reminders (X4.1).

The job takes an explicit ``today``, handles each case in its own transaction (one failure does not
stop the others) and claims a case with a conditional update of ``reminded_on``, so a repeat run
sends nothing twice."""

import logging
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core import audit, events, settings_store
from apps.core.enums import AuditAction
from apps.finance import invoices
from apps.finance.enums import OPEN_INVOICE_STATUSES

from .enums import CaseStatus
from .models import EnfCase

logger = logging.getLogger(__name__)
BEFORE = "ENF_FINE_REMINDER_DAYS"
AFTER = "ENF_FINE_OVERDUE_REMINDER_DAYS"


def reminder_dates(today: date) -> list[date]:
    """The due dates whose payer is reminded today."""
    before = settings_store.get_value(BEFORE, today) or []
    after = settings_store.get_value(AFTER, today) or []
    return sorted(
        {today + timedelta(days=int(d)) for d in before}
        | {today - timedelta(days=int(d)) for d in after}
    )


def remind_fines(today: date | None = None) -> int:
    """Tell the payer of every filed case whose unpaid fine is due soon or overdue by one of the
    configured numbers of days. Returns how many reminders were raised now."""
    today = today or timezone.localdate()
    due = list(
        EnfCase.objects.filter(
            status=CaseStatus.FILED,
            owner_person__isnull=False,
            fine_invoice__status__in=OPEN_INVOICE_STATUSES,
            fine_invoice__due_date__in=reminder_dates(today),
        ).values_list("pk", flat=True)
    )
    sent = 0
    for pk in due:
        try:
            if _remind_one(pk, today):
                sent += 1
        except Exception:
            logger.exception("case %s: fine reminder failed", pk)
    return sent


def _remind_one(pk: Any, today: date) -> bool:
    pending = EnfCase.objects.select_related("fine_invoice").get(pk=pk).fine_invoice
    if pending is None or invoices.payment_on_its_way(pending):
        return False  # the money is on its way: nothing to ask for, and the day is not used up
    with transaction.atomic():
        claimed = (
            EnfCase.objects.filter(pk=pk, status=CaseStatus.FILED)
            .filter(Q(reminded_on__isnull=True) | Q(reminded_on__lt=today))
            .update(reminded_on=today)
        )
        if not claimed:
            return False
        case = EnfCase.objects.select_related("fine_invoice").get(pk=pk)
        invoice = case.fine_invoice
        if invoice is None:
            return False
        audit.record(
            actor=None,
            action=AuditAction.UPDATE,
            entity="enforcement.case",
            entity_id=case.pk,
            after={"fine_reminder": str(today), "due_date": str(invoice.due_date)},
        )
        events.emit(
            "fine.due_reminder",
            payload={"case_id": case.pk, "case_no": case.case_no},
            actor=None,
        )
    return True
