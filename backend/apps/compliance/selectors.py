"""Compliance reads. Everything is scoped by the vehicle's zone through ``fleet.scope_vehicles``."""

from datetime import date
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from apps.fleet import selectors as fleet_selectors
from apps.iam.selectors import effective_access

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


def division_application_ids(user: Any, permission: str) -> QuerySet[Any] | None:
    """Ids of the applications routed to the police divisions in the user's scope (W6.2): an
    officer scoped to a police division reaches the vehicles and inspections of those
    applications, whatever the vehicle's zone. None when the user has no division scope."""
    from django.apps import apps

    from apps.iam.enums import ScopeType

    ids = [
        i
        for s in effective_access(user).scopes_for(permission)
        if s.type == ScopeType.POLICE_DIVISION
        for i in s.ids
    ]
    if not ids:
        return None
    return (
        apps.get_model("workflow", "Application")
        .objects.filter(**{"police_division_id__in": ids})
        .values("pk")
    )


def scope_fitness_vehicles(user: Any, permission: str = "page.fitness") -> QuerySet[Any]:
    """Vehicles the user may inspect: by zone or ward as everywhere, plus those of the
    applications in the user's police divisions."""
    qs = fleet_selectors.scope_vehicles(user, permission=permission)
    apps_in = division_application_ids(user, permission)
    if apps_in is None:
        return qs
    from django.apps import apps

    app_model = apps.get_model("workflow", "Application")
    in_division = app_model.objects.filter(pk__in=apps_in, vehicle__isnull=False).values(
        "vehicle_id"
    )
    return qs | fleet_selectors.vehicle_queryset().filter(pk__in=in_division)


def scope_inspections(user: Any, permission: str = "page.fitness") -> QuerySet[Inspection]:
    visible = fleet_selectors.scope_vehicles(user, permission=permission).values("pk")
    qs = inspection_queryset().filter(vehicle__in=visible)
    apps_in = division_application_ids(user, permission)
    if apps_in is not None:
        qs = qs | inspection_queryset().filter(application_id__in=apps_in)
    return qs


def scope_certificates(user: Any, permission: str = "page.fitness") -> QuerySet[FitnessCertificate]:
    visible = fleet_selectors.scope_vehicles(user, permission=permission).values("pk")
    qs = certificate_queryset().filter(vehicle__in=visible)
    apps_in = division_application_ids(user, permission)
    if apps_in is not None:
        qs = qs | certificate_queryset().filter(inspection__application_id__in=apps_in)
    return qs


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
