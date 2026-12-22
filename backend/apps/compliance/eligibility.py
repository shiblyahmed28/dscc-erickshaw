"""The one definition of "legally eligible to operate" (docs/BUSINESS_RULES.md §5).

A vehicle is eligible on date *d* when: the registration is ACTIVE and ``valid_from <= d <=
valid_until`` and ``d <= economic_life_end``; a fitness certificate is VALID on *d*; no annual cycle
is OVERDUE; (no active suspension: a suspended registration is not ACTIVE). Every screen, the public
verify API and later the dashboards and the assistant call this, so they cannot disagree.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from apps.fleet.enums import RegistrationStatus
from apps.fleet.models import Registration

from . import selectors
from .enums import CertStatus, CycleStatus
from .models import AnnualCycle, FitnessCertificate

# reason codes, also the machine-readable part of the verify answer
NOT_ACTIVE = "REGISTRATION_NOT_ACTIVE"
OUT_OF_DATES = "REGISTRATION_OUT_OF_DATES"
ECONOMIC_LIFE_OVER = "ECONOMIC_LIFE_OVER"
NO_FITNESS = "NO_VALID_FITNESS"
CYCLE_OVERDUE = "CYCLE_OVERDUE"


@dataclass(frozen=True)
class Eligibility:
    eligible: bool
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class BulkFacts:
    """What ``eligibility`` reads from the database, for many registrations at once (two queries
    for a page of a list instead of two per row; X18 T8)."""

    fit_vehicles: frozenset[Any]
    overdue_registrations: frozenset[Any]


def bulk_facts(registrations: list[Registration], on: date | None = None) -> BulkFacts:
    day = on or timezone.localdate()
    fit = FitnessCertificate.objects.filter(
        vehicle_id__in={r.vehicle_id for r in registrations},
        status=CertStatus.VALID,
        valid_until__gte=day,
        issued_on__lte=day,
    ).values_list("vehicle_id", flat=True)
    overdue = AnnualCycle.objects.filter(
        registration__in=registrations, status=CycleStatus.OVERDUE
    ).values_list("registration_id", flat=True)
    return BulkFacts(frozenset(fit), frozenset(overdue))


def eligibility(
    registration: Registration, on: date | None = None, *, facts: BulkFacts | None = None
) -> Eligibility:
    day = on or timezone.localdate()
    reasons: list[str] = []
    if registration.status != RegistrationStatus.ACTIVE:
        reasons.append(NOT_ACTIVE)
    if not registration.valid_from <= day <= registration.valid_until:
        reasons.append(OUT_OF_DATES)
    if day > registration.economic_life_end:
        reasons.append(ECONOMIC_LIFE_OVER)
    if facts is not None:
        fit = registration.vehicle_id in facts.fit_vehicles
        overdue = registration.pk in facts.overdue_registrations
    else:
        fit = selectors.valid_certificate(registration.vehicle_id, day) is not None
        overdue = AnnualCycle.objects.filter(
            registration=registration, status=CycleStatus.OVERDUE
        ).exists()
    if not fit:
        reasons.append(NO_FITNESS)
    if overdue:
        reasons.append(CYCLE_OVERDUE)
    return Eligibility(not reasons, reasons)


def eligible_queryset(qs: QuerySet[Registration], on: date | None = None) -> QuerySet[Registration]:
    """The registrations that are eligible on ``on`` (same rules as ``eligibility``, in SQL)."""
    day = on or timezone.localdate()
    fit = FitnessCertificate.objects.filter(
        vehicle=OuterRef("vehicle"), status="VALID", issued_on__lte=day, valid_until__gte=day
    )
    overdue = AnnualCycle.objects.filter(registration=OuterRef("pk"), status=CycleStatus.OVERDUE)
    return (
        qs.filter(
            status=RegistrationStatus.ACTIVE,
            valid_from__lte=day,
            valid_until__gte=day,
            economic_life_end__gte=day,
        )
        .filter(Exists(fit))
        .exclude(Exists(overdue))
    )


def public_status(
    registration: Registration, on: date | None = None, *, facts: BulkFacts | None = None
) -> str:
    """The word the public verify answer and the profile chip use."""
    if registration.status == RegistrationStatus.CANCELLED:
        return "CANCELLED"
    if registration.status == RegistrationStatus.SUSPENDED:
        return "SUSPENDED"
    return "VALID" if eligibility(registration, on, facts=facts).eligible else "NOT_ELIGIBLE"


def vehicle_blocks(vehicle: Any, user: Any = None) -> dict[str, Any]:
    """Registration, fitness and eligibility parts of the vehicle profile (registered with
    ``fleet.profiles`` in ``ComplianceConfig.ready``)."""
    reg = (
        Registration.objects.select_related("op_zone")
        .filter(vehicle=vehicle)
        .order_by("-created_at")
        .first()
    )
    cert = FitnessCertificate.objects.filter(vehicle=vehicle).exclude(status="REVOKED").first()
    fitness = (
        {
            "cert_no": cert.cert_no,
            "status": cert.status,
            "valid_until": cert.valid_until.isoformat() if cert.valid_until else None,
        }
        if cert
        else None
    )
    if reg is None:
        return {
            "registration": None,
            "fitness": fitness,
            "eligibility": {"status": "NOT_REGISTERED", "reasons": []},
        }
    result = eligibility(reg)
    return {
        "registration": {
            "id": str(reg.pk),
            "registration_no": reg.registration_no,
            "plate_no_bn": reg.plate_no_bn,
            "plate_no_en": reg.plate_no_en,
            "area_code_bn": reg.area_code_bn,
            "area_code_en": reg.area_code_en,
            "plate_serial": reg.plate_serial,
            "colour_hex": reg.op_zone.colour_hex,
            "status": reg.status,
            "first_registered_on": reg.first_registered_on.isoformat(),
            "valid_from": reg.valid_from.isoformat(),
            "valid_until": reg.valid_until.isoformat(),
            "economic_life_end": reg.economic_life_end.isoformat(),
        },
        "fitness": fitness,
        "eligibility": {"status": public_status(reg), "reasons": result.reasons},
    }
