"""Geography reads (AGENTS.md hard rule 4): GeoJSON builders and point lookups."""

from typing import Any

from django.contrib.gis.geos import Point
from django.db.models import QuerySet

from .geometry import as_geojson
from .models import SRID, OpZone, RestrictedRoad, Route, SlowArea, Ward


def feature(geom: Any, properties: dict[str, Any], feature_id: Any) -> dict[str, Any]:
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
        }
        out.append(feature(w.boundary, props, w.pk))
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
