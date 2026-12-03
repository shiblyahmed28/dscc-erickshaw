"""Chassis master reads (R3.1): the list with its filters and the search used by the settings page
and, later, by the application form (R3.2)."""

from uuid import UUID

from django.db.models import Q, QuerySet

from .models import ChassisMaster, VehicleBattery
from .services import normalise_serial


def chassis_queryset() -> QuerySet[ChassisMaster]:
    return ChassisMaster.objects.select_related("manufacturer", "battery").prefetch_related(
        "photos", "sales"
    )


def chassis_search(
    qs: QuerySet[ChassisMaster],
    *,
    q: str = "",
    manufacturer: str = "",
    status: str = "",
    year: str = "",
) -> QuerySet[ChassisMaster]:
    """``q`` matches a chassis or motor number (normalised, so ``ab-12`` finds ``AB12``), the
    model, or the manufacturer's name or code."""
    q = q.strip()
    if q:
        norm = normalise_serial(q)
        cond = (
            Q(model__icontains=q)
            | Q(manufacturer__name_en__icontains=q)
            | Q(manufacturer__name_bn__icontains=q)
            | Q(manufacturer__code__iexact=q)
        )
        if norm:
            cond |= Q(chassis_no__icontains=norm) | Q(motor_no__icontains=norm)
        qs = qs.filter(cond)
    if manufacturer:
        qs = qs.filter(manufacturer_id=manufacturer)
    if status == "FROZEN":  # X5.4: a flag beside the status
        qs = qs.filter(frozen_at__isnull=False)
    elif status:
        qs = qs.filter(status=status)
    if year.isdigit():
        qs = qs.filter(manufacture_year=int(year))
    return qs


def battery_history(vehicle_id: UUID | str) -> QuerySet[VehicleBattery]:
    return VehicleBattery.objects.filter(vehicle_id=vehicle_id).select_related("battery")
