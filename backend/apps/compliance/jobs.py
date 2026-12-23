"""Nightly compliance jobs (P4.1). Each takes ``today`` so tests and ``simulate_days`` can run any
date; the Celery wrappers in ``tasks.py`` pass today in Asia/Dhaka. All are idempotent."""

import logging
from collections.abc import Callable, Iterable
from datetime import date, timedelta
from functools import partial
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core import audit, events, rules, settings_store
from apps.core.enums import AuditAction
from apps.core.models import EventLog
from apps.finance.enums import InvoiceStatus
from apps.fleet import registration_services
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES, VehicleStatus
from apps.fleet.models import Registration

from . import cycles, renewals
from .enums import CertStatus, CycleStatus
from .models import AnnualCycle, FitnessCertificate

logger = logging.getLogger(__name__)

END_OF_LIFE = "END_OF_LIFE"


def _each(job: str, rows: Iterable[Any], step: Callable[[Any], int]) -> tuple[int, int]:
    """``step`` for every row, each in a transaction of its own: one record that fails is logged
    and left as it was, and the others still run. Returns (sum of the steps, failures)."""
    total = failed = 0
    for row in rows:
        try:
            with transaction.atomic():
                done = step(row)
        except Exception:
            logger.exception("compliance job %s failed for record %s", job, row.pk)
            failed += 1
        else:
            total += done
    return total, failed


def _result(counts: dict[str, int], failed: int) -> dict[str, int]:
    return {**counts, "failed": failed} if failed else counts


def generate_cycles(today: date | None = None) -> dict[str, int]:
    """01:00: create and open the cycles that are due for every live registration."""
    day = today or timezone.localdate()
    rows = Registration.objects.filter(status__in=LIVE_REGISTRATION_STATUSES).select_related(
        "vehicle"
    )
    touched, failed = _each(
        "generate_cycles",
        rows,
        lambda reg: len(cycles.ensure_cycles(registration=reg, today=day)),
    )
    return _result({"cycles": touched}, failed)


def update_cycle_status(today: date | None = None) -> dict[str, int]:
    """01:30: recompute OPEN and OVERDUE cycles (a paid and fit one becomes COMPLIANT, a late one
    OVERDUE) and send the 60/30/7-day reminders."""
    day = today or timezone.localdate()
    overdue = reminders = 0
    qs = AnnualCycle.objects.filter(
        # also a year still owed on a registration that has ended
        Q(registration__status__in=LIVE_REGISTRATION_STATUSES)
        | Q(invoice__status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL)),
        status__in=(CycleStatus.OPEN, CycleStatus.OVERDUE),
    ).select_related("registration", "invoice")

    def one(cycle: AnnualCycle) -> int:
        nonlocal overdue, reminders
        before = cycle.status
        cycles.recompute_cycle_status(cycle=cycle, today=day)
        became_overdue = before != CycleStatus.OVERDUE and cycle.status == CycleStatus.OVERDUE
        sent = cycles.send_reminders(cycle=cycle, today=day) is not None
        overdue += int(became_overdue)
        reminders += int(sent)
        return 1

    _, failed = _each("update_cycle_status", qs, one)
    return _result({"overdue": overdue, "reminders": reminders}, failed)


def expire_certificates(today: date | None = None) -> dict[str, int]:
    """02:30: valid certificates past ``valid_until`` become EXPIRED (event ``fitness.expired``)."""
    day = today or timezone.localdate()
    rows = FitnessCertificate.objects.filter(
        status=CertStatus.VALID, valid_until__lt=day
    ).select_related("vehicle", "inspection")
    done, failed = _each("expire_certificates", rows, _expire)
    return _result({"expired": done}, failed)


def _expire(cert: FitnessCertificate) -> int:
    # claim: only the run that changes the status says so
    claimed = FitnessCertificate.objects.filter(pk=cert.pk, status=CertStatus.VALID).update(
        status=CertStatus.EXPIRED, updated_at=timezone.now()
    )
    if not claimed:
        return 0
    cert.status = CertStatus.EXPIRED
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="compliance.fitness_certificate",
        entity_id=cert.pk,
        before={"status": CertStatus.VALID},
        after={"status": CertStatus.EXPIRED},
    )
    if not _superseded(cert):  # an early renewal's old certificate expires quietly
        events.emit(
            "fitness.expired",
            payload={
                "certificate_id": cert.pk,
                "vehicle_id": cert.vehicle_id,
                "inspection_id": cert.inspection_id,
                "valid_until": cert.valid_until.isoformat() if cert.valid_until else "",
            },
        )
    return 1


def _superseded(cert: FitnessCertificate) -> bool:
    """A later certificate of the same vehicle is already valid (renewed early): this one ending
    or expiring needs no message (W6 audit)."""
    return FitnessCertificate.objects.filter(
        vehicle_id=cert.vehicle_id,
        status=CertStatus.VALID,
        valid_until__gt=cert.valid_until,
    ).exists()


def _renewal_warned(cert: FitnessCertificate, threshold: int) -> bool:
    return EventLog.objects.filter(
        code="fitness.renewal_due",
        payload__certificate_id=str(cert.pk),
        payload__threshold=threshold,
    ).exists()


def fitness_renewal_reminders(today: date | None = None) -> dict[str, int]:
    """03:00 (W6.3): the owner is told ``FITNESS_RENEWAL_REMINDER_DAYS`` days before the fitness
    certificate ends (60, 30 and 7 by default) to pay the fitness fee and book an inspection. One
    message per certificate and threshold; a job that missed days sends only the smallest
    threshold already passed. A vehicle whose renewal is already open or paid is not nagged."""
    day = today or timezone.localdate()
    thresholds = renewals.reminder_days(day)
    if not thresholds:
        return {"fitness_reminders": 0}
    certs = FitnessCertificate.objects.filter(
        status=CertStatus.VALID,
        valid_until__gte=day,
        valid_until__lte=day + timedelta(days=thresholds[0]),
        vehicle__registrations__status__in=LIVE_REGISTRATION_STATUSES,
    ).distinct()
    sent, failed = _each(
        "fitness_renewal_reminders",
        certs.select_related("vehicle"),
        lambda cert: _remind_fitness(cert, day, thresholds),
    )
    return _result({"fitness_reminders": sent}, failed)


def _remind_fitness(cert: FitnessCertificate, day: date, thresholds: list[int]) -> int:
    if cert.valid_until is None:  # a valid certificate always has its end date
        return 0
    left = (cert.valid_until - day).days
    # the smallest threshold that covers today; the larger ones are skipped (not sent late)
    due = min((t for t in thresholds if left <= t), default=None)
    if (
        due is None
        or _renewal_warned(cert, due)
        or renewals.renewal_in_progress(cert)
        or _superseded(cert)
    ):
        return 0
    # two runs at once (beat and a manual run): the second waits here and then sees the first
    # one's message
    FitnessCertificate.objects.select_for_update().get(pk=cert.pk)
    if _renewal_warned(cert, due):
        return 0
    events.emit(
        "fitness.renewal_due",
        payload={
            "certificate_id": cert.pk,
            "vehicle_id": cert.vehicle_id,
            "cert_no": cert.cert_no,
            "valid_until": cert.valid_until.isoformat(),
            "days_left": left,
            "threshold": due,
        },
    )
    return 1


def _warned(reg: Registration, threshold: int) -> bool:
    return EventLog.objects.filter(
        code="registration.life_ending",
        payload__registration_id=str(reg.pk),
        payload__threshold=threshold,
    ).exists()


def end_of_life(today: date | None = None) -> dict[str, int]:
    """02:45: registrations past ``economic_life_end`` are cancelled (reason END_OF_LIFE: QR
    revoked, vehicle END_OF_LIFE, open cycles waived); owners are warned 90 and 30 days ahead."""
    day = today or timezone.localdate()
    warned = 0
    live = Registration.objects.filter(status__in=LIVE_REGISTRATION_STATUSES)
    cancelled, failed = _each(
        "end_of_life",
        live.filter(economic_life_end__lt=day).select_related("vehicle"),
        _end_life,
    )
    thresholds = _life_warning_days(day)
    for threshold in thresholds:
        window = live.filter(
            economic_life_end__gte=day, economic_life_end__lte=day + timedelta(days=threshold)
        )
        sent, errors = _each(
            "life_warning",
            window,
            partial(_warn_life, threshold=threshold, thresholds=thresholds, day=day),
        )
        warned += sent
        failed += errors
    return _result({"cancelled": cancelled, "warned": warned}, failed)


def _life_warning_days(day: date) -> list[int]:
    raw = settings_store.get_value("LIFE_WARNING_DAYS", day)
    return sorted({int(d) for d in raw if int(d) > 0}, reverse=True)


def _warn_life(reg: Registration, *, threshold: int, thresholds: list[int], day: date) -> int:
    if any(t < threshold and reg.economic_life_end <= day + timedelta(days=t) for t in thresholds):
        return 0  # a nearer threshold applies
    # the claim: of two runs at once only one finds the warning unsent
    Registration.objects.select_for_update().filter(pk=reg.pk).values_list("pk", flat=True).get()
    if _warned(reg, threshold):
        return 0
    events.emit(
        "registration.life_ending",
        payload={
            "registration_id": reg.pk,
            "threshold": threshold,
            "life_end": reg.economic_life_end.isoformat(),
        },
    )
    return 1


def _end_life(reg: Registration) -> int:
    registration_services.cancel_registration(actor=None, registration=reg, reason=END_OF_LIFE)
    vehicle = reg.vehicle
    vehicle.status = VehicleStatus.END_OF_LIFE
    vehicle.save(update_fields=["status", "updated_at"])
    cycles.close_cycles(registration=reg, reason="End of economic life")
    events.emit(
        "registration.cancelled",
        payload={"registration_id": reg.pk, "reason": END_OF_LIFE},
    )
    return 1


def run_all(today: date | None = None) -> dict[str, Any]:
    """Every job in nightly order (used by ``simulate_days`` and tests)."""
    day = today or timezone.localdate()
    out: dict[str, Any] = {"date": day.isoformat()}
    out.update(generate_cycles(day))
    out.update(update_cycle_status(day))
    out.update(expire_certificates(day))
    out.update(fitness_renewal_reminders(day))
    out.update(end_of_life(day))
    return out


__all__ = [
    "end_of_life",
    "expire_certificates",
    "fitness_renewal_reminders",
    "generate_cycles",
    "rules",
    "run_all",
    "update_cycle_status",
]
