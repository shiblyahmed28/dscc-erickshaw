"""Reads of the ride module (RD1.1)."""

from datetime import datetime
from typing import Any

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.geo.models import SRID, OpZone, Ward
from apps.geo.selectors import ward_for_point

from . import routing
from .enums import TariffStatus
from .models import Place, ServiceArea, Tariff

GAP_M = 60  # the widest road between two ward outlines, with some room
NEAR_M = 250  # a landmark this near gives the pickup its name


def ride_enabled() -> bool:
    return bool(settings_store.get_value("RIDE_ENABLED"))


def fare_box_on() -> bool:
    """The homepage shows the fare box: the module, the box and a tariff are all there."""
    return (
        ride_enabled()
        and bool(settings_store.get_value("RIDE_HOMEPAGE_FARE_BOX"))
        and tariff_at(timezone.now()) is not None
    )


def tariff_at(when: datetime) -> Tariff | None:
    """The version in effect at a moment: the approved one that started last."""
    return (
        Tariff.objects.filter(status=TariffStatus.APPROVED, effective_from__lte=when)
        .order_by("-effective_from")
        .first()
    )


def service_areas() -> QuerySet[ServiceArea]:
    """The areas open for rides: the active ones, narrowed to RIDE_SERVICE_AREAS when it names
    any."""
    qs = ServiceArea.objects.filter(is_active=True)
    codes = settings_store.get_value("RIDE_SERVICE_AREAS") or []
    return qs.filter(code__in=codes) if codes else qs


def in_service(point: Point) -> bool:
    return service_areas().filter(boundary__intersects=point).exists()


def need_ride_on() -> None:
    if not ride_enabled():
        raise BusinessRuleError.from_code("RIDE_OFF")


def zone_in_service(zone: OpZone) -> bool:
    """An e-rickshaw may be driven in the app when its zone lies in (or partly in) an open area."""
    areas = service_areas()
    if zone.boundary is not None:
        return areas.filter(boundary__intersects=zone.boundary).exists()
    return any(
        areas.filter(boundary__intersects=ward.boundary).exists()
        for ward in Ward.objects.filter(op_zone=zone, is_active=True, boundary__isnull=False)
    )


def zone_of(point: Point) -> OpZone | None:
    """The colour zone of a point. The ward outlines leave out the wide roads between them, so a
    point on such a road belongs to the nearest ward."""
    ward = ward_for_point(point.x, point.y) or (
        Ward.objects.filter(is_active=True, boundary__dwithin=(point, GAP_M / 100_000))
        .annotate(away=Distance("boundary", point))
        .select_related("op_zone")
        .order_by("away", "number")
        .first()
    )
    return ward.op_zone if ward is not None else None


def places(q: str = "") -> QuerySet[Place]:
    qs = Place.objects.filter(is_active=True).select_related("zone")
    text = q.strip()
    return qs.filter(Q(name_bn__icontains=text) | Q(name_en__icontains=text)) if text else qs


def name_at(lon: float, lat: float) -> dict[str, Any]:
    """What to call a point: a landmark close by, else its street, else its ward."""
    point = Point(lon, lat, srid=SRID)
    near = _nearest_place(point)
    if near is not None:
        return {"kind": "PLACE", "name_bn": near.name_bn, "name_en": near.name_en}
    street = routing.street((lon, lat))
    if street:
        return {"kind": "STREET", "name_bn": street, "name_en": street}
    ward = ward_for_point(lon, lat)
    if ward is not None:
        return {"kind": "WARD", "name_bn": ward.name_bn, "name_en": ward.name_en}
    return {"kind": "NONE", "name_bn": "", "name_en": ""}


def _nearest_place(point: Point) -> Place | None:
    # a degree box first (it uses the index), then the exact distance in metres
    reach = NEAR_M / 100_000  # a little over the distance in degrees at this latitude
    near = [
        (routing.straight_line_m((p.location.x, p.location.y), (point.x, point.y)), p)
        for p in Place.objects.filter(is_active=True, location__dwithin=(point, reach))
    ]
    near = [pair for pair in near if pair[0] <= NEAR_M]
    return min(near, key=lambda pair: pair[0])[1] if near else None
