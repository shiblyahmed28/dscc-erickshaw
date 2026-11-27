"""Fitness renewal: when a vehicle's fitness is due, its reminders and its state (W6.3).

A certificate is valid for ``FITNESS_VALIDITY_MONTHS`` (Police setting). The owner is told
``FITNESS_RENEWAL_REMINDER_DAYS`` days before it ends (60, 30 and 7 by default); the largest of
those days is also how early a renewal may be started. After ``valid_until`` the vehicle has no
valid fitness, so it is not legal to operate (``eligibility`` says ``NO_VALID_FITNESS``) until a
renewal is countersigned. The renewal application itself lives in ``workflow.renewals``.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from django.utils import timezone

from apps.core import settings_store

from .enums import CertStatus
from .models import FitnessCertificate

# the fitness of a vehicle on a day, worst last
VALID = "VALID"  # a valid certificate reaching beyond the renewal window
EXPIRING = "EXPIRING"  # valid, but ends inside the renewal window
EXPIRED = "EXPIRED"  # the last certificate has ended: not legal to operate
NONE = "NONE"  # never had a countersigned certificate
STATES = (VALID, EXPIRING, EXPIRED, NONE)


def reminder_days(on: date | None = None) -> list[int]:
    """The configured reminder days, largest first."""
    raw = settings_store.get_value("FITNESS_RENEWAL_REMINDER_DAYS", on or timezone.localdate())
    return sorted({int(d) for d in (raw or [])}, reverse=True)


def window_days(on: date | None = None) -> int:
    """How many days before the end a renewal may be started (the largest reminder day)."""
    return max(reminder_days(on), default=0)


@dataclass(frozen=True)
class FitnessState:
    state: str
    valid_until: date | None
    days_left: int | None  # negative once expired
    certificate: FitnessCertificate | None

    @property
    def legal(self) -> bool:
        return self.state in (VALID, EXPIRING)


def latest_certificate(vehicle_id: Any) -> FitnessCertificate | None:
    """The countersigned certificate that ends last (valid or expired; never a revoked one)."""
    return (
        FitnessCertificate.objects.filter(
            vehicle_id=vehicle_id,
            status__in=(CertStatus.VALID, CertStatus.EXPIRED),
            valid_until__isnull=False,
        )
        .order_by("-valid_until")
        .first()
    )


def state_of(vehicle_id: Any, on: date | None = None) -> FitnessState:
    day = on or timezone.localdate()
    cert = latest_certificate(vehicle_id)
    if cert is None or cert.valid_until is None:
        return FitnessState(NONE, None, None, None)
    left = (cert.valid_until - day).days
    if left < 0 or (cert.issued_on and cert.issued_on > day):
        state = EXPIRED if left < 0 else NONE
    elif left <= window_days(day):
        state = EXPIRING
    else:
        state = VALID
    return FitnessState(state, cert.valid_until, left, cert)


def renewal_open_from(cert: FitnessCertificate, on: date | None = None) -> date | None:
    """The first day a renewal can be started for this certificate."""
    if cert.valid_until is None:
        return None
    return cert.valid_until - timedelta(days=window_days(on))


_ENDED = ("COLLECTED", "CANCELLED", "WITHDRAWN", "REJECTED")


def open_renewal(vehicle_id: Any) -> Any:
    """The vehicle's fitness-renewal application that is not over yet (compliance sits below
    workflow, so the model is looked up by name), or None."""
    from django.apps import apps

    return (
        apps.get_model("workflow", "Application")
        .objects.filter(vehicle_id=vehicle_id, type="FITNESS_RENEWAL")
        .exclude(state__in=_ENDED)
        .order_by("-created_at")
        .first()
    )


def renewal_in_progress(cert: FitnessCertificate) -> bool:
    return open_renewal(cert.vehicle_id) is not None
