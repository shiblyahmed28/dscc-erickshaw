"""Annual cycles 2 to 12 of a registration (P4.1, ADR-009).

Cycle 1 is made at issuance. Every later cycle covers one anniversary year: it is created one
ahead as UPCOMING, opened ``max(RENEWAL_REMINDER_DAYS)`` days before ``period_start`` with its
renewal invoice, and is COMPLIANT once that invoice is paid and a fitness certificate issued in the
window covers it, OVERDUE after ``renewal_due_on + RENEWAL_GRACE_DAYS``, or WAIVED by an officer.
Every function takes ``today`` so the nightly jobs, the tests and ``simulate_days`` share one path.
Cycles are never deleted or renumbered.
"""

from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, rules
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration

from .enums import CertStatus, CycleStatus
from .models import AnnualCycle, FitnessCertificate
from .services import add_months

CLOSED = (CycleStatus.COMPLIANT, CycleStatus.WAIVED)


def _grace(today: date) -> int:
    return rules.int_("RENEWAL_GRACE_DAYS", today)


def reminder_days(today: date) -> list[int]:
    return sorted((int(d) for d in rules.get("RENEWAL_REMINDER_DAYS", today)), reverse=True)


def open_ahead(today: date) -> int:
    return max(reminder_days(today), default=60)


def period_of(valid_from: date, cycle_no: int) -> tuple[date, date]:
    start = add_months(valid_from, 12 * (cycle_no - 1))
    return start, add_months(start, 12) - timedelta(days=1)


def due_date(cycle: AnnualCycle, today: date) -> date:
    """Last day to pay without being overdue."""
    return (cycle.renewal_due_on or cycle.period_start) + timedelta(days=_grace(today))


def _create(registration: Registration, cycle_no: int, status: str, *, actor: Any) -> AnnualCycle:
    start, end = period_of(registration.valid_from, cycle_no)
    cycle = AnnualCycle(
        registration=registration,
        cycle_no=cycle_no,
        period_start=start,
        period_end=end,
        renewal_due_on=start,
        status=status,
    )
    cycle.stamp(actor)
    cycle.save()
    return cycle


def open_cycle(*, actor: Any, cycle: AnnualCycle, today: date) -> AnnualCycle:
    """UPCOMING → OPEN with the renewal invoice (none when no renewal fee is active)."""
    reg = cycle.registration
    code = invoices.renewal_code(reg.vehicle.passenger_capacity)
    if cycle.invoice_id is None and invoices.billable(code, on=today):
        lines = [(code, 1)]
        if rules.get("RENEWAL_INCLUDES_PRINT_FEES", today):  # R4.1: a new plate and card each year
            lines += [
                (c, 1) for c in ("PLATE_PRINT", "CARD_PRINT") if invoices.billable(c, on=today)
            ]
        if today > due_date(cycle, today) and invoices.billable("LATE_RENEWAL", on=today):
            lines.append(("LATE_RENEWAL", 1))  # flat, never compounding
        owner = fleet_selectors.current_owner(reg.vehicle, today)
        cycle.invoice = invoices.create_invoice(
            actor=actor,
            kind=InvoiceKind.RENEWAL,
            lines=lines,
            payer_person=owner.person if owner else None,
            registration=reg,
            issue_date=today,
            due_date=max(due_date(cycle, today), today),
            note=f"cycle {cycle.cycle_no}",
        )
    if cycle.status == CycleStatus.UPCOMING:
        cycle.status = CycleStatus.OPEN
    cycle.stamp(actor)
    cycle.save()
    return cycle


def ensure_cycles(
    *, registration: Registration, today: date, actor: Any = None
) -> list[AnnualCycle]:
    """Create and open what is due on ``today`` (idempotent). Returns the cycles it touched."""
    if registration.status not in LIVE_REGISTRATION_STATUSES:
        return []
    touched: list[AnnualCycle] = []
    ahead = open_ahead(today)
    with transaction.atomic():
        n = 2
        while True:
            start, _ = period_of(registration.valid_from, n)
            if start > registration.economic_life_end:
                break
            cycle = AnnualCycle.objects.filter(registration=registration, cycle_no=n).first()
            if start - timedelta(days=ahead) > today:  # not yet: keep one UPCOMING in sight
                if cycle is None:
                    touched.append(_create(registration, n, CycleStatus.UPCOMING, actor=actor))
                break
            if cycle is None:
                cycle = _create(registration, n, CycleStatus.UPCOMING, actor=actor)
            if cycle.status == CycleStatus.UPCOMING:
                touched.append(open_cycle(actor=actor, cycle=cycle, today=today))
            n += 1
    return touched


def _fitness_covering(cycle: AnnualCycle) -> FitnessCertificate | None:
    """A countersigned certificate issued in the 60 days before the cycle or during it, that
    reaches ``period_start`` (the initial certificate of a registration cannot be reused)."""
    return (
        FitnessCertificate.objects.filter(
            vehicle_id=cycle.registration.vehicle_id,
            status__in=(CertStatus.VALID, CertStatus.EXPIRED),
            issued_on__gte=cycle.period_start - timedelta(days=60),
            issued_on__lte=cycle.period_end,
            valid_until__gte=cycle.period_start,
        )
        .order_by("-issued_on")
        .first()
    )


def recompute_cycle_status(*, cycle: AnnualCycle, today: date, actor: Any = None) -> AnnualCycle:
    """Status from the facts: invoice paid + fitness → COMPLIANT; past the due date → OVERDUE."""
    if cycle.status in (CycleStatus.WAIVED, CycleStatus.UPCOMING) or cycle.cycle_no == 1:
        return cycle
    paid = cycle.invoice is None or cycle.invoice.status == InvoiceStatus.PAID
    cert = _fitness_covering(cycle)
    before = cycle.status
    if paid and cert is not None:
        cycle.status = CycleStatus.COMPLIANT
        cycle.fitness_certificate = cert
    elif today > due_date(cycle, today):
        cycle.status = CycleStatus.OVERDUE
        cycle.fitness_certificate = None
    else:
        cycle.status = CycleStatus.OPEN
        cycle.fitness_certificate = None
    if cycle.status != before:
        cycle.stamp(actor)
        cycle.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.annual_cycle",
            entity_id=cycle.pk,
            before={"status": before},
            after={"status": cycle.status, "cycle_no": cycle.cycle_no},
        )
        if cycle.status == CycleStatus.OVERDUE and not cycle.overdue_notified:
            cycle.overdue_notified = True
            cycle.save(update_fields=["overdue_notified", "updated_at"])
            events.emit(
                "renewal.overdue",
                payload={
                    "registration_id": cycle.registration_id,
                    "cycle_id": cycle.pk,
                    "cycle_no": cycle.cycle_no,
                    "due_on": due_date(cycle, today).isoformat(),
                },
                actor=actor,
            )
    return cycle


def send_reminders(*, cycle: AnnualCycle, today: date, actor: Any = None) -> int | None:
    """One ``renewal.due`` per configured threshold (60/30/7 days before the due date); a job that
    missed days sends the smallest threshold passed, once. Returns the threshold sent."""
    if cycle.status in (CycleStatus.UPCOMING, *CLOSED):
        return None
    left = (due_date(cycle, today) - today).days
    if left < 0:
        return None
    sent = set(cycle.reminders_sent)
    due = [d for d in reminder_days(today) if left <= d and d not in sent]
    if not due:
        return None
    cycle.reminders_sent = sorted(sent | set(due))
    cycle.save(update_fields=["reminders_sent", "updated_at"])
    events.emit(
        "renewal.due",
        payload={
            "registration_id": cycle.registration_id,
            "cycle_id": cycle.pk,
            "cycle_no": cycle.cycle_no,
            "invoice_id": cycle.invoice_id,
            "days_left": left,
            "threshold": min(due),
            "due_on": due_date(cycle, today).isoformat(),
        },
        actor=actor,
    )
    return min(due)


def waive_cycle(*, actor: Any, cycle: AnnualCycle, reason: str, request: Any = None) -> AnnualCycle:
    """An officer waives a cycle (``cycle.waive``, checked by the view); its unpaid invoice is
    cancelled. Only OPEN or OVERDUE cycles can be waived."""
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        locked = (
            AnnualCycle.objects.select_for_update(of=("self",))
            .select_related("invoice")
            .get(pk=cycle.pk)
        )
        if locked.status not in (CycleStatus.OPEN, CycleStatus.OVERDUE):
            raise BusinessRuleError.from_code("CYCLE_NOT_WAIVABLE")
        before = locked.status
        if locked.invoice is not None and locked.invoice.status == InvoiceStatus.UNPAID:
            invoices.cancel_invoice(
                actor=actor, invoice=locked.invoice, reason=f"waived: {reason.strip()}"
            )
            locked.invoice.refresh_from_db()
        locked.status = CycleStatus.WAIVED
        locked.waive_reason = reason.strip()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.annual_cycle",
            entity_id=locked.pk,
            before={"status": before},
            after={"status": CycleStatus.WAIVED, "reason": reason.strip()},
            request=request,
        )
    return locked


def recompute_registration(*, registration: Registration, today: date | None = None) -> None:
    """After a payment or a certificate change: refresh every open cycle of the registration."""
    day = today or timezone.localdate()
    for cycle in registration.cycles.exclude(status__in=(CycleStatus.WAIVED,)).select_related(
        "invoice", "registration"
    ):
        recompute_cycle_status(cycle=cycle, today=day)
