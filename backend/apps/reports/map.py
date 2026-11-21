"""Reads for the map view (P5.3): heat cells, recent scan points and plate lookup. All respect the
caller's ``page.map`` scope; nothing here carries person data (a scan point has the plate, the
result and its age)."""

from datetime import timedelta
from typing import Any

from django.contrib.gis.db.models.functions import SnapToGrid
from django.contrib.gis.geos import Polygon
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from apps.core import rules
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration, VehicleGarage
from apps.geo.mapquery import parse_bbox
from apps.ops.enums import ScanResult
from apps.ops.models import FieldScan

from .scope import zone_scope

MAP = "page.map"
WINDOWS = ("observed", "24h", "active")


def window_start(window: str, now: Any = None) -> Any:
    """Start of a window: ``observed`` and ``active`` come from the rules (2 h and 7 d today)."""
    now = now or timezone.now()
    if window == "24h":
        return now - timedelta(hours=24)
    if window == "active":
        return now - timedelta(days=rules.int_("ACTIVE_WINDOW_DAYS"))
    return now - timedelta(hours=rules.int_("OBSERVED_WINDOW_HOURS"))


def visible_scans(user: Any, bbox: Polygon | None = None) -> QuerySet[FieldScan]:
    """Scans with a location, of the registrations the user may see through ``page.map``."""
    qs = FieldScan.objects.filter(location__isnull=False, registration__isnull=False)
    if zone_scope(user, MAP) is not None:
        visible = fleet_selectors.scope_vehicles(user, permission=MAP).values("pk")
        qs = qs.filter(registration__vehicle__in=visible)
    if bbox is not None:
        qs = qs.filter(location__intersects=bbox)
    return qs


def grid_size(zoom: int) -> float:
    """Heat cell size in degrees: about 1 km at zoom 12, finer when zoomed in."""
    return min(0.02, max(0.0005, 0.01 * 2 ** (12 - zoom)))


def heat(user: Any, window: str, bbox_raw: str | None, zoom: int) -> list[list[float]]:
    """``[[lat, lon, weight], …]``: scans counted per grid cell, weight scaled 0 to 1."""
    qs = visible_scans(user, parse_bbox(bbox_raw)).filter(scanned_at__gte=window_start(window))
    cells = (
        qs.annotate(cell=SnapToGrid("location", grid_size(zoom)))
        .values("cell")
        .annotate(n=Count("id"))
        .order_by("-n")[:5000]
    )
    rows = [(c["cell"], c["n"]) for c in cells if c["cell"] is not None]
    top = max((n for _, n in rows), default=1)
    return [[round(cell.y, 6), round(cell.x, 6), round(n / top, 3)] for cell, n in rows]


def scan_points(
    user: Any, window: str, bbox_raw: str | None, limit: int = 500
) -> list[dict[str, Any]]:
    """The newest scans in the window: position, result, age in minutes and the plate."""
    now = timezone.now()
    qs = (
        visible_scans(user, parse_bbox(bbox_raw))
        .filter(scanned_at__gte=window_start(window, now))
        .select_related("registration")
        .order_by("-scanned_at")[:limit]
    )
    return [
        {
            "lat": round(s.location.y, 6) if s.location else 0.0,
            "lon": round(s.location.x, 6) if s.location else 0.0,
            "result": s.result,
            "out_of_zone": s.result == ScanResult.OUT_OF_ZONE or s.on_restricted_road,
            "age_minutes": int((now - s.scanned_at).total_seconds() // 60),
            "plate_no_bn": s.registration.plate_no_bn if s.registration else "",
            "plate_no_en": s.registration.plate_no_en if s.registration else "",
        }
        for s in qs
    ]


def locate(user: Any, plate: str) -> dict[str, Any] | None:
    """Where a plate (``গ-০০০১``, ``GA-0001``, ``ga 1``) lives: its primary garage and zone."""
    visible = fleet_selectors.scope_vehicles(user, permission=MAP).values("pk")
    regs = fleet_selectors.registration_search(
        Registration.objects.filter(vehicle__in=visible).select_related("op_zone"), plate
    )
    reg = regs.order_by("-created_at").first()
    if reg is None:
        return None
    link = (
        VehicleGarage.objects.filter(
            vehicle_id=reg.vehicle_id, is_primary=True, period__contains=timezone.localdate()
        )
        .select_related("garage")
        .first()
    )
    garage = link.garage if link else None
    return {
        "registration_no": reg.registration_no,
        "vehicle_id": str(reg.vehicle_id),
        "plate_no_bn": reg.plate_no_bn,
        "plate_no_en": reg.plate_no_en,
        "zone": {"id": str(reg.op_zone_id), "code": reg.op_zone.code},
        "garage": None
        if garage is None
        else {
            "id": str(garage.pk),
            "garage_no": garage.garage_no,
            "name_bn": garage.name_bn,
            "name_en": garage.name_en,
            "lat": garage.location.y,
            "lon": garage.location.x,
        },
    }


__all__ = ["WINDOWS", "Q", "heat", "locate", "scan_points", "visible_scans"]
