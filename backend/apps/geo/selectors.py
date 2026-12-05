"""Geography reads (AGENTS.md hard rule 4): GeoJSON builders and point lookups."""

from typing import Any

from django.contrib.gis.geos import Point
from django.db.models import Count, F, Q, QuerySet
from django.utils import timezone

from . import licensing_view, mapquery
from .enums import GarageStatus
from .geometry import as_geojson
from .models import SRID, AdminZone, Area, Garage, OpZone, RestrictedRoad, Route, SlowArea, Ward


def feature(geom: Any, properties: dict[str, Any], feature_id: Any) -> dict[str, Any]:
    tolerance = mapquery.current_tolerance()
    if tolerance and geom is not None and geom.geom_type != "Point":
        simple = geom.simplify(tolerance, preserve_topology=True)
        geom = simple if not simple.empty else geom
    return {
        "type": "Feature",
        "id": str(feature_id),
        "geometry": as_geojson(geom),
        "properties": properties,
    }


def collection(features: list[dict[str, Any]]) -> dict[str, Any]:
    return {"type": "FeatureCollection", "features": features}


def _zone_props(zone: OpZone) -> dict[str, Any]:
    return {
        "code": zone.code,
        "area_code_bn": zone.area_code_bn,
        "area_code_en": zone.area_code_en,
        "name_bn": zone.name_bn,
        "name_en": zone.name_en,
        "colour_hex": zone.colour_hex,
        "is_sample": zone.is_sample,
    }


def zones_geojson(qs: QuerySet[OpZone] | None = None) -> dict[str, Any]:
    qs = OpZone.objects.filter(is_active=True) if qs is None else qs
    return collection(
        [feature(z.boundary, _zone_props(z), z.pk) for z in qs.order_by("code") if z.boundary]
    )


def wards_geojson(
    qs: QuerySet[Ward] | None = None, *, zone: OpZone | None = None
) -> dict[str, Any]:
    qs = Ward.objects.filter(is_active=True) if qs is None else qs
    if zone is not None:
        qs = qs.filter(op_zone=zone)
    out = []
    for w in qs.select_related("op_zone").order_by("number"):
        if w.boundary is None:
            continue
        props = {
            "code": f"W{w.number:02d}",
            "number": w.number,
            "name_bn": w.name_bn,
            "name_en": w.name_en,
            "colour_hex": w.op_zone.colour_hex,
            "op_zone": w.op_zone.code,
            "boundary_source": w.boundary_source,
            **_label(w.boundary),
        }
        out.append(feature(w.boundary, props, w.pk))
    return collection(out)


def _label(geom: Any) -> dict[str, Any]:
    """A point inside the shape for its map label (``lat`` / ``lon``)."""
    if geom is None or geom.empty:
        return {}
    point = geom.point_on_surface
    return {"lon": round(point.x, 6), "lat": round(point.y, 6)}


def admin_zones_geojson(qs: QuerySet[AdminZone] | None = None) -> dict[str, Any]:
    """The 10 administrative zones (outline + label), R1.3."""
    qs = AdminZone.objects.filter(is_active=True) if qs is None else qs
    out = []
    for z in qs.order_by("number"):
        if z.boundary is None:
            continue
        props = {
            "number": z.number,
            "code": f"{z.number:02d}",
            "name_bn": z.name_bn,
            "name_en": z.name_en,
            **_label(z.boundary),
        }
        out.append(feature(z.boundary, props, z.pk))
    return collection(out)


def areas_geojson(qs: QuerySet[Area]) -> dict[str, Any]:
    """Area label points (R1.3): only areas that have a map position."""
    out = []
    for a in qs.filter(location__isnull=False).select_related("ward"):
        if a.location is None:  # filtered above; keeps the type checker honest
            continue
        props = {
            "name_bn": a.name_bn,
            "name_en": a.name_en,
            "ward": a.ward.number,
            "lon": round(a.location.x, 6),
            "lat": round(a.location.y, 6),
        }
        out.append(feature(a.location, props, a.pk))
    return collection(out)


def layers_geojson(kind: str, qs: QuerySet[Any] | None = None) -> dict[str, Any]:
    """``routes`` / ``restricted-roads`` / ``slow-areas`` as a FeatureCollection."""
    features: list[dict[str, Any]] = []
    if kind == "routes":
        for r in (qs if qs is not None else Route.objects.filter(is_active=True)).select_related(
            "op_zone"
        ):
            features.append(
                feature(
                    r.geom,
                    {
                        "code": r.code,
                        "name_bn": r.name_bn,
                        "name_en": r.name_en,
                        "colour_hex": r.op_zone.colour_hex,
                        "status": r.status,
                        "boundary_source": r.boundary_source,
                    },
                    r.pk,
                )
            )
    elif kind == "restricted-roads":
        for r in qs if qs is not None else RestrictedRoad.objects.filter(is_active=True):
            features.append(
                feature(
                    r.geom,
                    {
                        "code": str(r.pk)[:8],
                        "name_bn": r.name_bn,
                        "name_en": r.name_en,
                        "reason": r.reason,
                        "boundary_source": r.boundary_source,
                    },
                    r.pk,
                )
            )
    elif kind == "slow-areas":
        for s in qs if qs is not None else SlowArea.objects.filter(is_active=True):
            features.append(
                feature(
                    s.geom,
                    {
                        "code": str(s.pk)[:8],
                        "name_bn": s.name_bn,
                        "name_en": s.name_en,
                        "kind": s.kind,
                        "speed_limit_kmh": s.speed_limit_kmh,
                        "boundary_source": s.boundary_source,
                    },
                    s.pk,
                )
            )
    else:
        raise ValueError(kind)
    return collection(features)


def _point(lon: float, lat: float) -> Point:
    return Point(lon, lat, srid=SRID)


def zone_for_point(lon: float, lat: float) -> OpZone | None:
    """The operating zone containing the point (a point on a shared edge belongs to the first zone
    by code, so the answer is deterministic)."""
    return (
        OpZone.objects.filter(is_active=True, boundary__intersects=_point(lon, lat))
        .order_by("code")
        .first()
    )


def ward_for_point(lon: float, lat: float) -> Ward | None:
    return (
        Ward.objects.filter(is_active=True, boundary__intersects=_point(lon, lat))
        .select_related("op_zone")
        .order_by("number")
        .first()
    )


def get_op_zone(zone_id: Any) -> OpZone | None:
    return OpZone.objects.filter(pk=zone_id, is_active=True).first()


def get_garage(garage_id: Any) -> Garage | None:
    return Garage.objects.select_related("ward__op_zone").filter(pk=garage_id).first()


def lock_garage(garage_id: Any) -> Garage:
    """The garage row, locked until the transaction ends (capacity checks)."""
    return Garage.objects.select_for_update().get(pk=garage_id)


def pickable_garages() -> QuerySet[Garage]:
    """What the pickers offer: approved, active garages with a free place (capacity 0: no limit).

    X7.2: a garage whose licence has ended is **hidden** (REVISION_X §8.4 item 5: "expiry hides the
    garage from new applications"). The last day is the place's own column, the mirror of its
    licence's last day.

    X7.3: only a garage that holds a **live licence** can be picked (REVISION_X §8.6: "only
    licensed, not-full garages can be chosen"). The licence decides, not the mirror column: a
    garage with no licence, or one whose licence is suspended or cancelled, is out of the picker
    even when its mirror column still shows a free day.
    """
    today = timezone.localdate()
    taken = Count(
        "vehicle_links",
        filter=Q(
            vehicle_links__is_primary=True,
            vehicle_links__period__contains=today,
        ),
    )
    return (
        Garage.objects.filter(is_active=True, status=GarageStatus.APPROVED)
        .filter(Q(licence_valid_to__isnull=True) | Q(licence_valid_to__gte=today))
        .filter(licensing_view.live_licence_filter(Garage, on=today))
        .annotate(taken=taken)
        .filter(Q(capacity=0) | Q(taken__lt=F("capacity")))
        .select_related("ward__op_zone")
        .order_by("garage_no")
    )


def free_places(garage: Garage) -> int | None:
    """Places left in a garage from ``pickable_garages`` (its ``taken`` count); ``None`` when the
    capacity is 0, which means no limit."""
    if not garage.capacity:
        return None
    return max(garage.capacity - int(getattr(garage, "taken", 0)), 0)


def _place_props(obj: Any, extra: dict[str, Any]) -> dict[str, Any]:
    return {
        "name_bn": obj.name_bn,
        "name_en": obj.name_en,
        "ward": obj.ward.number,
        "op_zone": obj.ward.op_zone.code,
        "colour_hex": obj.ward.op_zone.colour_hex,
        "capacity": obj.capacity,
        "status": obj.status,
        "is_sample": obj.is_sample,
        **extra,
    }


def _licence_props(place: Any) -> dict[str, Any]:
    """The place's licence for the map: the number, the last day and the status (X7.3). The
    status is read from the licence itself — the place's own column is only the mirror of the
    licence's last day."""
    return {
        "licence_no": place.licence_no,
        "licence_valid_to": place.licence_valid_to.isoformat() if place.licence_valid_to else None,
        "licence_status": licensing_view.licence_status(place),
    }


def garages_geojson(qs: QuerySet[Garage]) -> dict[str, Any]:
    """The garages for the map: X7.3 each one carries its **licence** — the number, the last
    day, the status — and the places it has left, so the officer sees a licensed garage at a
    glance."""
    rows = qs.select_related("ward__op_zone").order_by("garage_no")
    return collection(
        [
            feature(
                g.location,
                _place_props(
                    g,
                    {
                        "kind": "GARAGE",
                        "garage_no": g.garage_no,
                        "has_charging": g.has_charging,
                        "uses_solar": g.uses_solar,
                        "occupied_count": g.occupied_count(),
                        "over_capacity": g.over_capacity,
                        # the places left (None when the garage has no limit)
                        "free_places": (
                            None if not g.capacity else max(g.capacity - g.occupied_count(), 0)
                        ),
                        **_licence_props(g),
                    },
                ),
                g.pk,
            )
            for g in rows
        ]
    )


def places_geojson(qs: QuerySet[Any], kind: str) -> dict[str, Any]:
    rows = qs.select_related("ward__op_zone").order_by("name_en")
    return collection(
        [
            feature(p.location, _place_props(p, {"kind": kind, **_licence_props(p)}), p.pk)
            for p in rows
        ]
    )


def get_ward(ward_id: Any) -> Ward | None:
    return Ward.objects.filter(pk=ward_id, is_active=True).first()
