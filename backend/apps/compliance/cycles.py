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
from django.db.models import QuerySet
from django.utils import timezone

from apps.core import audit, events, numbering, rules
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice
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
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="compliance.annual_cycle",
        entity_id=cycle.pk,
        after={"registration_id": str(registration.pk), "cycle_no": cycle_no, "status": status},
    )
    return cycle


def open_cycle(*, actor: Any, cycle: AnnualCycle, today: date) -> AnnualCycle:
    """UPCOMING → OPEN with the renewal invoice (none when no renewal fee is active)."""
    with transaction.atomic():
        reg = cycle.registration
        code = invoices.renewal_code(reg.vehicle.passenger_capacity)
        if cycle.invoice_id is None and invoices.billable(code, on=today):
            lines = [(code, 1)]
            # W0.2: yearly renewals carry no print fees (REVISION_W §3)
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
        before = cycle.status
        if cycle.status == CycleStatus.UPCOMING:
            cycle.status = CycleStatus.OPEN
        if not cycle.request_no:
            cycle.request_no = numbering.request_no("REN", today.year)
        cycle.stamp(actor)
        cycle.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.annual_cycle",
            entity_id=cycle.pk,
            before={"status": before},
            after={
                "status": cycle.status,
                "cycle_no": cycle.cycle_no,
                "request_no": cycle.request_no,
                "invoice_id": str(cycle.invoice_id) if cycle.invoice_id else None,
            },
        )
        return cycle


def years_of(registration: Registration) -> int:
    """How many yearly periods the registration's economic life holds (not a fixed number)."""
    n = 0
    while period_of(registration.valid_from, n + 1)[0] <= registration.economic_life_end:
        n += 1
    return n


def ensure_cycles(
    *, registration: Registration, today: date, actor: Any = None
) -> list[AnnualCycle]:
    """Create and open what is due on ``today`` (idempotent). Returns the cycles it touched."""
    if registration.status not in LIVE_REGISTRATION_STATUSES:
        return []
    touched: list[AnnualCycle] = []
    ahead = open_ahead(today)
    with transaction.atomic():
        # one run at a time per registration (a cancellation holds the same lock): two runs
        # could otherwise both find a year without an invoice and bill it twice
        registration = (
            Registration.objects.select_for_update(of=("self",))
            .select_related("vehicle")
            .get(pk=registration.pk)
        )
        if registration.status not in LIVE_REGISTRATION_STATUSES:
            return []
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
    """A countersigned certificate still valid on the year's first day, or a later one issued
    during that year (ADR-W-038). When it was issued before the year does not matter: a fitness
    renewal is timed by the certificate it replaces, not by the registration anniversary."""
    return (
        FitnessCertificate.objects.filter(
            vehicle_id=cycle.registration.vehicle_id,
            status__in=(CertStatus.VALID, CertStatus.EXPIRED),
            issued_on__lte=cycle.period_end,
            valid_until__gte=cycle.period_start,
        )
        .order_by("-issued_on")
        .first()
    )


def recompute_cycle_status(*, cycle: AnnualCycle, today: date, actor: Any = None) -> AnnualCycle:
    """Status from the facts: invoice paid + fitness → COMPLIANT; past the due date → OVERDUE.
    Works on the locked, current row: the caller's copy may be older than a waiver or a
    transfer."""
    with transaction.atomic():
        AnnualCycle.objects.select_for_update().filter(pk=cycle.pk).values_list(
            "pk", flat=True
        ).get()
        cycle.refresh_from_db()
        if cycle.invoice is not None:
            cycle.invoice.refresh_from_db()
        return _recompute(cycle=cycle, today=today, actor=actor)


def _recompute(*, cycle: AnnualCycle, today: date, actor: Any) -> AnnualCycle:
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
    with transaction.atomic():
        # the claim: two runs at once (beat and a manual run) cannot both send a threshold
        locked = AnnualCycle.objects.select_for_update(of=("self",)).get(pk=cycle.pk)
        if locked.status in (CycleStatus.UPCOMING, *CLOSED):
            return None
        if locked.invoice is not None and locked.invoice.status == InvoiceStatus.PAID:
            return None  # the year may still wait for fitness: the police reminders say that
        sent = set(locked.reminders_sent)
        due = [d for d in reminder_days(today) if left <= d and d not in sent]
        if not due:
            return None
        locked.reminders_sent = sorted(sent | set(due))
        locked.save(update_fields=["reminders_sent", "updated_at"])
        cycle.reminders_sent = locked.reminders_sent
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


def _lock_invoices(rows: QuerySet[AnnualCycle]) -> None:
    """Lock the invoices of ``rows`` before the cycles: a payment takes the invoice first and its
    paid hook then writes the cycle (AGENTS.md rule 16). The other order deadlocks."""
    ids = rows.exclude(invoice=None).values_list("invoice_id", flat=True)
    list(Invoice.objects.select_for_update().filter(pk__in=list(ids)).order_by("pk"))


def close_cycles(
    *, registration: Registration, reason: str, actor: Any = None, after: date | None = None
) -> int:
    """The registration ends: its unsettled cycles are waived and their unpaid invoices cancelled,
    so nothing is left to pay for a year that will not happen. With ``after`` only the cycles that
    start after that day; a year already begun stays owed. Returns how many were closed."""
    with transaction.atomic():
        wanted = AnnualCycle.objects.filter(
            registration=registration,
            status__in=(CycleStatus.UPCOMING, CycleStatus.OPEN, CycleStatus.OVERDUE),
        )
        if after is not None:
            wanted = wanted.filter(period_start__gt=after)
        _lock_invoices(wanted)
        rows = wanted.select_for_update(of=("self",)).select_related("invoice")
        closed = 0
        for cycle in rows:
            _cancel_unpaid(cycle, reason=reason, actor=actor)
            before = cycle.status
            cycle.status = CycleStatus.WAIVED
            cycle.waive_reason = reason
            cycle.stamp(actor)
            cycle.save()
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity="compliance.annual_cycle",
                entity_id=cycle.pk,
                before={"status": before},
                after={"status": CycleStatus.WAIVED, "reason": reason},
            )
            closed += 1
    return closed


def _cancel_unpaid(cycle: AnnualCycle, *, reason: str, actor: Any) -> bool:
    if cycle.invoice is None or cycle.invoice.status != InvoiceStatus.UNPAID:
        return False
    if invoices.payment_on_its_way(cycle.invoice):
        return False  # it stays: money that arrives on it can still be refunded
    invoices.cancel_invoice(actor=actor, invoice=cycle.invoice, reason=reason)
    cycle.invoice.refresh_from_db()
    return True


def move_future_invoices(*, registration: Registration, today: date, actor: Any = None) -> int:
    """After a transfer: an unpaid renewal invoice of a year that has not begun is cancelled and
    issued again, to the new owner. A year already begun stays with whoever was billed."""
    with transaction.atomic():
        wanted = AnnualCycle.objects.filter(
            registration=registration, status=CycleStatus.OPEN, period_start__gt=today
        )
        _lock_invoices(wanted)
        rows = wanted.select_for_update(of=("self",)).select_related(
            "invoice", "registration__vehicle"
        )
        moved = 0
        for cycle in rows:
            if not _cancel_unpaid(cycle, reason="Ownership transferred", actor=actor):
                continue
            cycle.invoice = None
            cycle.reminders_sent = []  # the new owner has not been reminded yet
            open_cycle(actor=actor, cycle=cycle, today=today)
            moved += 1
    return moved


def waive_cycle(*, actor: Any, cycle: AnnualCycle, reason: str, request: Any = None) -> AnnualCycle:
    """An officer waives a cycle (``cycle.waive``, checked by the view); its unpaid invoice is
    cancelled. Only OPEN or OVERDUE cycles can be waived."""
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        _lock_invoices(AnnualCycle.objects.filter(pk=cycle.pk))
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
