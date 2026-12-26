"""Reads of the manufacturer module (X5.1)."""

from datetime import date
from typing import Any

from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.core.permissions import user_has_permission
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES, ChassisApproval
from apps.fleet.models import ApprovedModel, ChassisMaster, Manufacturer

from .models import Speedometer

PAGE = "page.speedometers"


def speedometers() -> QuerySet[Speedometer]:
    return Speedometer.objects.select_related("certificate").all()


def listed_speedometers(on: date | None = None) -> QuerySet[Speedometer]:
    """The ones an application may pick: active, approved by now and not past their last valid
    day."""
    day = on or timezone.localdate()
    return Speedometer.objects.filter(
        is_active=True, buet_approved_on__lte=day, valid_until__gte=day
    )


def may_read_certificate(user: Any, file: Any) -> bool:
    """A speedometer certificate: whoever may open the speedometer list."""
    return user_has_permission(user, PAGE) and Speedometer.objects.filter(certificate=file).exists()


# ------------------------------------------------------------------ X5.5: production reports


def _chassis_counts(makers: QuerySet[Manufacturer]) -> dict[Any, dict[str, Any]]:
    """Chassis counts per approved model: created, approved, sold, registered and frozen.

    The counts come from the chassis rows themselves, not from the licence's ``quota_used``: a
    chassis DSCC staff added takes no quota place, so the two numbers differ on purpose.

    Only the models of the manufacturers in scope are counted, so another manufacturer's chassis
    is never read.
    """
    rows = (
        ChassisMaster.objects.filter(approved_model__manufacturer__in=makers)
        .values("approved_model_id")
        .annotate(
            chassis_created=Count("pk", distinct=True),
            chassis_approved=Count(
                "pk", filter=Q(approval_status=ChassisApproval.APPROVED), distinct=True
            ),
            chassis_sold=Count("pk", filter=Q(sales__is_current=True), distinct=True),
            chassis_registered=Count("pk", filter=Q(used_by_vehicle__isnull=False), distinct=True),
            chassis_frozen=Count("pk", filter=Q(frozen_at__isnull=False), distinct=True),
        )
    )
    return {row["approved_model_id"]: dict(row) for row in rows}


def _licences_by_model(organisation_ids: list[Any]) -> dict[Any, Any]:
    """The newest MODEL licence of each model of these manufacturers, keyed by model id."""
    from apps.licensing.enums import LicenceKind
    from apps.licensing.models import Licence

    if not organisation_ids:
        return {}
    licences = (
        Licence.objects.filter(kind=LicenceKind.MODEL, organisation_id__in=organisation_ids)
        .order_by("subject_id", "-issued_at")
        .distinct("subject_id")
    )
    return {licence.subject_id: licence for licence in licences}


def model_production(makers: QuerySet[Manufacturer]) -> list[dict[str, Any]]:
    """X5.5: how much each approved model was built against its licence's quota.

    One row per (manufacturer, model). A model without a licence (an administrator made one)
    still appears, with an empty quota. The quota numbers come from the MODEL licence; the
    chassis counts come from the chassis rows (ADR-X46)."""
    maker_list = list(makers)
    if not maker_list:
        return []
    counts = _chassis_counts(makers)
    licences = _licences_by_model([m.organisation_id for m in maker_list if m.organisation_id])
    rows: list[dict[str, Any]] = []
    models = (
        ApprovedModel.objects.filter(manufacturer__in=maker_list)
        .select_related("manufacturer")
        .order_by("manufacturer__name_en", "model_name")
    )
    for model in models:
        maker = model.manufacturer
        licence = licences.get(model.pk)
        chassis = counts.get(model.pk, {})
        quota_total = licence.quota_total if licence else None
        quota_used = licence.quota_used if licence else None
        remaining = (
            max((quota_total or 0) - (quota_used or 0), 0)
            if licence is not None and quota_total is not None
            else None
        )
        rows.append(
            {
                "manufacturer_id": str(maker.pk),
                "manufacturer_code": maker.code,
                "manufacturer_name_bn": maker.name_bn,
                "manufacturer_name_en": maker.name_en,
                "model_id": str(model.pk),
                "model_name": model.model_name,
                "passenger_capacity": model.passenger_capacity,
                "model_status": model.status,
                "licence_no": licence.licence_no if licence else "",
                "licence_status": licence.status if licence else "",
                "valid_until": licence.valid_until.isoformat()
                if licence and licence.valid_until
                else None,
                "quota_total": quota_total,
                "quota_used": quota_used,
                "quota_remaining": remaining,
                "chassis_created": chassis.get("chassis_created", 0),
                "chassis_approved": chassis.get("chassis_approved", 0),
                "chassis_sold": chassis.get("chassis_sold", 0),
                "chassis_registered": chassis.get("chassis_registered", 0),
                "chassis_frozen": chassis.get("chassis_frozen", 0),
            }
        )
    return rows


def _current_sales(chassis_ids: list[Any]) -> dict[Any, Any]:
    """The current sale of each chassis.

    Only a sale with ``is_current`` counts (ADR-X46 point 4): a closed sale is history and its
    buyer no longer holds the chassis. Clearing the sale code closes the sale without a
    successor, so a chassis may have no current sale at all - and then it has no sale date and
    no buyer NID, in this list and in the CHASSIS dataset alike."""
    from apps.fleet.models import ChassisSale

    sales: dict[Any, Any] = {}
    for sale in (
        ChassisSale.objects.filter(chassis_id__in=chassis_ids, is_current=True)
        .select_related("chassis")
        .order_by("-created_at")
    ):
        sales.setdefault(sale.chassis_id, sale)
    return sales


def chassis_registrations(makers: QuerySet[Manufacturer]) -> list[dict[str, Any]]:
    """X5.5: which registration number went to which chassis.

    One row per chassis: the model, the manufacturer, the sale (date, buyer), the registration
    number of the vehicle the chassis is in, its owner and the ward of the garage."""
    from apps.core import pii

    qs = (
        ChassisMaster.objects.filter(manufacturer__in=makers)
        .select_related("manufacturer", "approved_model", "used_by_vehicle__op_zone")
        .prefetch_related(
            # the owner, garage and ward of every row in one query each, not one per row
            "used_by_vehicle__registrations__owner_person",
            "used_by_vehicle__garage_links__garage__ward",
        )
        .order_by("chassis_no")
    )
    chassis_list = list(qs)
    sales = _current_sales([c.pk for c in chassis_list])
    rows: list[dict[str, Any]] = []
    for chassis in chassis_list:
        sale = sales.get(chassis.pk)
        vehicle = chassis.used_by_vehicle
        registration = None
        if vehicle is not None:
            registration = next(
                (r for r in vehicle.registrations.all() if r.status in LIVE_REGISTRATION_STATUSES),
                None,
            )
        owner = registration.owner_person if registration else None
        ward: Any = ""
        ward_id: Any = None
        zone_id: Any = None
        if vehicle is not None:
            link = next((g for g in vehicle.garage_links.all() if g.is_primary), None)
            if link is not None and link.garage is not None:
                ward = link.garage.ward.number if link.garage.ward else ""
                ward_id = link.garage.ward_id
                zone_id = link.garage.ward.op_zone_id if link.garage.ward else None
        rows.append(
            {
                "chassis_no": chassis.chassis_no,
                "manufacturer": chassis.manufacturer.name_en,
                "model_name": (
                    chassis.approved_model.model_name if chassis.approved_model else chassis.model
                ),
                "approval_status": chassis.approval_status,
                "status": chassis.status,
                "frozen": chassis.frozen_at is not None,
                "sale_date": sale.sold_on.isoformat() if sale else None,
                "buyer_nid": pii.plain_nid(sale) if sale else "",
                "registration_no": registration.registration_no if registration else "",
                "owner_name": owner.name_en if owner else "",
                "owner_name_bn": owner.name_bn if owner else "",
                "owner_nid": pii.plain_nid(owner) if owner else "",
                "zone": vehicle.op_zone.code if vehicle and vehicle.op_zone else "",
                "ward": ward,
                # the ids too, so the report's zone and ward filters can narrow these rows
                "zone_id": zone_id,
                "ward_id": ward_id,
            }
        )
    return rows
