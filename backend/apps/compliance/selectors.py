"""Compliance reads. Everything is scoped by the vehicle's zone through ``fleet.scope_vehicles``."""

from datetime import date
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from apps.fleet import selectors as fleet_selectors

from .enums import APPLICATION_KINDS, CertStatus, InspectionResultCode
from .models import Checklist, FitnessCertificate, Inspection


def current_checklist(on: date | None = None) -> Checklist | None:
    """The checklist version in effect on ``on`` (the newest one that has started)."""
    day = on or timezone.localdate()
    return (
        Checklist.objects.filter(effective_from__lte=day)
        .exclude(effective_to__lte=day)
        .order_by("-effective_from")
        .first()
    )


def inspection_queryset() -> QuerySet[Inspection]:
    return Inspection.objects.select_related(
        "vehicle__op_zone", "centre", "inspector", "checklist", "certificate"
    )


def certificate_queryset() -> QuerySet[FitnessCertificate]:
    return FitnessCertificate.objects.select_related(
        "vehicle__op_zone", "inspection", "countersigned_by"
    )


def scope_inspections(user: Any, permission: str = "page.fitness") -> QuerySet[Inspection]:
    visible = fleet_selectors.scope_vehicles(user, permission=permission).values("pk")
    return inspection_queryset().filter(vehicle__in=visible)


def scope_certificates(user: Any, permission: str = "page.fitness") -> QuerySet[FitnessCertificate]:
    visible = fleet_selectors.scope_vehicles(user, permission=permission).values("pk")
    return certificate_queryset().filter(vehicle__in=visible)


def countersign_queue(user: Any) -> QuerySet[FitnessCertificate]:
    """Certificates waiting for the Traffic Division, oldest first."""
    return (
        scope_certificates(user)
        .filter(status=CertStatus.PENDING_COUNTERSIGN)
        .order_by("created_at")
    )


def open_inspections(user: Any) -> QuerySet[Inspection]:
    return scope_inspections(user).filter(completed_at__isnull=True)


def valid_certificate(vehicle: Any, on: date | None = None) -> FitnessCertificate | None:
    """The certificate that makes ``vehicle`` fit on ``on``: VALID and not past ``valid_until``."""
    day = on or timezone.localdate()
    return (
        FitnessCertificate.objects.filter(
            vehicle=vehicle, status=CertStatus.VALID, valid_until__gte=day, issued_on__lte=day
        )
        .order_by("-valid_until")
        .first()
    )


def passed_inspection(vehicle_id: Any, application_id: Any) -> Inspection | None:
    """A completed PASS inspection (initial or re-inspection) linked to this application."""
    if vehicle_id is None or application_id is None:
        return None
    return (
        Inspection.objects.filter(
            vehicle_id=vehicle_id,
            application_id=application_id,
            kind__in=APPLICATION_KINDS,
            result=InspectionResultCode.PASS,
        )
        .order_by("-completed_at")
        .first()
    )


def application_certificate(vehicle_id: Any, application_id: Any) -> FitnessCertificate | None:
    """The VALID certificate that came from an inspection linked to this application."""
    if vehicle_id is None or application_id is None:
        return None
    return (
        FitnessCertificate.objects.filter(
            vehicle_id=vehicle_id,
            inspection__application_id=application_id,
            inspection__kind__in=APPLICATION_KINDS,
            status=CertStatus.VALID,
            valid_until__gte=timezone.localdate(),
        )
        .order_by("-countersigned_at")
        .first()
    )


def latest_application_inspection(vehicle_id: Any, application_id: Any) -> Inspection | None:
    if vehicle_id is None or application_id is None:
        return None
    return (
        inspection_queryset()
        .filter(vehicle_id=vehicle_id, application_id=application_id)
        .order_by("-inspected_at")
        .first()
    )


def pending_application_certificate(
    vehicle_id: Any, application_id: Any
) -> FitnessCertificate | None:
    """The certificate of this application waiting for the Traffic Division."""
    if vehicle_id is None or application_id is None:
        return None
    return (
        certificate_queryset()
        .filter(
            vehicle_id=vehicle_id,
            inspection__application_id=application_id,
            inspection__kind__in=APPLICATION_KINDS,
            status=CertStatus.PENDING_COUNTERSIGN,
        )
        .order_by("-created_at")
        .first()
    )
