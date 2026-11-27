"""Nightly compliance jobs (P4.1). Each takes ``today`` so tests and ``simulate_days`` can run any
date; the Celery wrappers in ``tasks.py`` pass today in Asia/Dhaka. All are idempotent."""

from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, rules
from apps.core.enums import AuditAction
from apps.core.models import EventLog
from apps.fleet import registration_services
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES, VehicleStatus
from apps.fleet.models import Registration

from . import cycles, renewals
from .enums import CertStatus, CycleStatus
from .models import AnnualCycle, FitnessCertificate

LIFE_WARNING_DAYS = (90, 30)
END_OF_LIFE = "END_OF_LIFE"


def generate_cycles(today: date | None = None) -> dict[str, int]:
    """01:00: create and open the cycles that are due for every live registration."""
    day = today or timezone.localdate()
    touched = 0
    for reg in Registration.objects.filter(status__in=LIVE_REGISTRATION_STATUSES).select_related(
        "vehicle"
    ):
        touched += len(cycles.ensure_cycles(registration=reg, today=day))
    return {"cycles": touched}


def update_cycle_status(today: date | None = None) -> dict[str, int]:
    """01:30: recompute OPEN and OVERDUE cycles (a paid and fit one becomes COMPLIANT, a late one
    OVERDUE) and send the 60/30/7-day reminders."""
    day = today or timezone.localdate()
    overdue = reminders = 0
    qs = AnnualCycle.objects.filter(
        status__in=(CycleStatus.OPEN, CycleStatus.OVERDUE),
        registration__status__in=LIVE_REGISTRATION_STATUSES,
    ).select_related("registration", "invoice")
    for cycle in qs:
        before = cycle.status
        cycles.recompute_cycle_status(cycle=cycle, today=day)
        overdue += int(before != CycleStatus.OVERDUE and cycle.status == CycleStatus.OVERDUE)
        reminders += int(cycles.send_reminders(cycle=cycle, today=day) is not None)
    return {"overdue": overdue, "reminders": reminders}


def expire_certificates(today: date | None = None) -> dict[str, int]:
    """02:30: valid certificates past ``valid_until`` become EXPIRED (event ``fitness.expired``)."""
    day = today or timezone.localdate()
    done = 0
    for cert in FitnessCertificate.objects.filter(
        status=CertStatus.VALID, valid_until__lt=day
    ).select_related("vehicle", "inspection"):
        with transaction.atomic():
            cert.status = CertStatus.EXPIRED
            cert.save(update_fields=["status", "updated_at"])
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
        done += 1
    return {"expired": done}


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
    sent = 0
    certs = FitnessCertificate.objects.filter(
        status=CertStatus.VALID,
        valid_until__gte=day,
        valid_until__lte=day + timedelta(days=thresholds[0]),
        vehicle__registrations__status__in=LIVE_REGISTRATION_STATUSES,
    ).distinct()
    for cert in certs.select_related("vehicle"):
        if cert.valid_until is None:  # a valid certificate always has its end date
            continue
        left = (cert.valid_until - day).days
        # the smallest threshold that covers today; the larger ones are skipped (not sent late)
        due = min((t for t in thresholds if left <= t), default=None)
        if (
            due is None
            or _renewal_warned(cert, due)
            or renewals.renewal_in_progress(cert)
            or _superseded(cert)
        ):
            continue
        with transaction.atomic():
            # two runs at once (beat and a manual run): the second waits here and then sees the
            # first one's message
            FitnessCertificate.objects.select_for_update().get(pk=cert.pk)
            if _renewal_warned(cert, due):
                continue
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
        sent += 1
    return {"fitness_reminders": sent}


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
    cancelled = warned = 0
    live = Registration.objects.filter(status__in=LIVE_REGISTRATION_STATUSES)
    for reg in live.filter(economic_life_end__lt=day).select_related("vehicle"):
        with transaction.atomic():
            registration_services.cancel_registration(
                actor=None, registration=reg, reason=END_OF_LIFE
            )
            vehicle = reg.vehicle
            vehicle.status = VehicleStatus.END_OF_LIFE
            vehicle.save(update_fields=["status", "updated_at"])
            for cycle in reg.cycles.filter(
                status__in=(CycleStatus.UPCOMING, CycleStatus.OPEN, CycleStatus.OVERDUE)
            ):
                cycle.status = CycleStatus.WAIVED
                cycle.waive_reason = "End of economic life"
                cycle.save(update_fields=["status", "waive_reason", "updated_at"])
            events.emit(
                "registration.cancelled",
                payload={"registration_id": reg.pk, "reason": END_OF_LIFE},
            )
        cancelled += 1
    for threshold in LIFE_WARNING_DAYS:
        window = live.filter(
            economic_life_end__gte=day, economic_life_end__lte=day + timedelta(days=threshold)
        )
        for reg in window:
            smaller = [
                t
                for t in LIFE_WARNING_DAYS
                if t < threshold and reg.economic_life_end <= day + timedelta(days=t)
            ]
            if smaller or _warned(reg, threshold):
                continue  # a nearer threshold applies, or this one was sent
            events.emit(
                "registration.life_ending",
                payload={
                    "registration_id": reg.pk,
                    "threshold": threshold,
                    "life_end": reg.economic_life_end.isoformat(),
                },
            )
            warned += 1
    return {"cancelled": cancelled, "warned": warned}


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
