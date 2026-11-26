"""The counter operator's cash day (W3.2): totals by payee and channel, the cash counted, the
difference and the supervisor's check. A closed day takes no more cash from that operator."""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from .enums import DayStatus, PayChannel, PaymentStatus, RefundMethod, RefundStatus
from .models import CounterDay, Payment, Refund

# what the operator took at the counter: cash (counted in the drawer) and pay orders. A bank slip
# is verified later by someone else, so it is not the submitting operator's counter money.
RECORDED = (PayChannel.COUNTER, PayChannel.PAY_ORDER)
CASH = PayChannel.COUNTER


def totals(operator: Any, day: Any) -> dict[str, Any]:
    """What the operator recorded on ``day``: by payee and channel, and the cash expected."""
    rows = (
        Payment.objects.filter(
            created_by=operator,
            status=PaymentStatus.SUCCESS,
            channel__in=RECORDED,
            paid_at__date=day,
        )
        .values("invoice__payee__code", "channel")
        .annotate(total=Sum("amount"))
    )
    by: dict[str, dict[str, str]] = {}
    cash = Decimal("0")
    for r in rows:
        by.setdefault(r["invoice__payee__code"], {})[r["channel"]] = f"{r['total']:.2f}"
        if r["channel"] == CASH:
            cash += Decimal(r["total"])
    # cash this operator handed back to a payer that day leaves the drawer
    given_back = Refund.objects.filter(
        paid_out_by=operator,
        payout_method=RefundMethod.CASH,
        status=RefundStatus.PAID_OUT,
        paid_out_at__date=day,
    ).aggregate(t=Sum("amount"))["t"]
    cash -= Decimal(given_back or 0)
    return {"by_payee": by, "cash_system": f"{cash:.2f}"}


def get_day(operator: Any, day: Any, *, persist: bool = True) -> CounterDay:
    """The operator's day with its current totals. A read (``persist=False``) never writes: it
    shows an open day's live totals without creating or changing a row."""
    if persist:
        row, _ = CounterDay.objects.get_or_create(operator=operator, day=day)
    else:
        row = CounterDay.objects.filter(operator=operator, day=day).first() or CounterDay(
            operator=operator, day=day
        )
    t = totals(operator, day)
    if row.status == DayStatus.OPEN:  # a closed day keeps the totals it was closed with
        row.cash_system, row.totals = Decimal(t["cash_system"]), t["by_payee"]
        if persist:
            row.save(update_fields=["cash_system", "totals", "updated_at"])
    return row


def assert_open(actor: Any) -> None:
    """Refuse to take cash from an operator whose day today is already closed."""
    if CounterDay.objects.filter(
        operator=actor, day=timezone.localdate(), status__in=(DayStatus.CLOSED, DayStatus.VERIFIED)
    ).exists():
        raise BusinessRuleError.from_code("COUNTER_DAY_CLOSED")


@transaction.atomic
def close_day(
    *, actor: Any, cash_counted: Decimal, note: str = "", request: Any = None
) -> CounterDay:
    """The operator counts the cash and closes today. A difference needs a note."""
    day = timezone.localdate()
    CounterDay.objects.get_or_create(operator=actor, day=day)  # so there is a row to lock
    locked = CounterDay.objects.select_for_update().get(operator=actor, day=day)
    if locked.status != DayStatus.OPEN:
        raise BusinessRuleError.from_code("COUNTER_DAY_CLOSED")
    row = get_day(actor, day)
    counted = Decimal(cash_counted).quantize(Decimal("0.01"))
    diff = counted - Decimal(row.cash_system)
    if diff != 0 and not note.strip():
        raise BusinessRuleError.from_code("COUNTER_DAY_NOTE_REQUIRED")
    row.cash_counted, row.difference = counted, diff
    row.note = note.strip()[:300]
    row.status, row.closed_at = DayStatus.CLOSED, timezone.now()
    row.stamp(actor)
    row.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="finance.counter_day",
        entity_id=row.pk,
        after={"day": str(day), "counted": str(counted), "difference": str(diff), "closed": True},
        request=request,
    )
    return row


@transaction.atomic
def verify_day(*, actor: Any, day_id: Any, request: Any = None) -> CounterDay:
    """A supervisor (``reconciliation.manage``, never the operator) verifies a closed day."""
    row = CounterDay.objects.select_for_update().get(pk=day_id)
    if row.status != DayStatus.CLOSED:
        raise BusinessRuleError.from_code("COUNTER_DAY_NOT_CLOSED")
    if row.operator_id == getattr(actor, "pk", None):
        raise BusinessRuleError.from_code("COUNTER_DAY_SAME_PERSON")
    row.status, row.verified_by, row.verified_at = DayStatus.VERIFIED, actor, timezone.now()
    row.stamp(actor)
    row.save()
    audit.record(
        actor=actor,
        action=AuditAction.APPROVE,
        entity="finance.counter_day",
        entity_id=row.pk,
        after={"day": str(row.day), "verified": True},
        request=request,
    )
    return row
