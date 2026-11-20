"""GeoJSON input handling: parse, normalise to Multi*, validate, keep inside the DSCC bbox."""

import json
from typing import Any

from django.conf import settings
from django.contrib.gis.geos import (
    GEOSException,
    GEOSGeometry,
    MultiLineString,
    MultiPolygon,
)

from apps.core.exceptions import BusinessRuleError

from .models import SRID

LINES = "lines"
POLYGONS = "polygons"
_ACCEPTED = {
    LINES: {"LineString": False, "MultiLineString": True},
    POLYGONS: {"Polygon": False, "MultiPolygon": True},
}


def _geojson_geometry(data: Any) -> dict[str, Any]:
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except ValueError as exc:
            raise BusinessRuleError.from_code("GEOMETRY_TYPE") from exc
    if not isinstance(data, dict):
        raise BusinessRuleError.from_code("GEOMETRY_TYPE")
    if data.get("type") == "Feature":
        data = data.get("geometry") or {}
    if data.get("type") == "FeatureCollection":
        features = data.get("features") or []
        if len(features) != 1:
            raise BusinessRuleError.from_code("GEOMETRY_TYPE")
        data = (features[0] or {}).get("geometry") or {}
    return dict(data)


def to_multi(data: Any, kind: str, *, make_valid: bool = False) -> Any:
    """A valid ``MultiLineString`` (kind ``lines``) or ``MultiPolygon`` (``polygons``) in SRID 4326
    inside the DSCC bounding box, from a GeoJSON geometry or Feature."""
    raw = _geojson_geometry(data)
    gtype = raw.get("type")
    if gtype not in _ACCEPTED[kind]:
        raise BusinessRuleError.from_code("GEOMETRY_TYPE")
    try:
        geom = GEOSGeometry(json.dumps(raw), srid=SRID)
    except (GEOSException, ValueError, TypeError) as exc:
        raise BusinessRuleError.from_code("GEOMETRY_TYPE") from exc
    if geom.empty:
        raise BusinessRuleError.from_code("GEOMETRY_TYPE")
    if not geom.valid:
        if not make_valid:
            raise BusinessRuleError.from_code(
                "GEOMETRY_INVALID", data={"reason": geom.valid_reason}
            )
        geom = _only(geom.make_valid(), kind)
    if not _accepted_shape(geom, kind):
        geom = _only(geom, kind)
    geom = _wrap(geom, kind)
    check_bbox(geom)
    geom.srid = SRID
    return geom


def _wrap(geom: GEOSGeometry, kind: str) -> GEOSGeometry:
    if kind == LINES:
        return geom if geom.geom_type == "MultiLineString" else MultiLineString(geom, srid=SRID)
    return geom if geom.geom_type == "MultiPolygon" else MultiPolygon(geom, srid=SRID)


def _accepted_shape(geom: GEOSGeometry, kind: str) -> bool:
    return geom.geom_type in _ACCEPTED[kind]


def _only(geom: Any, kind: str) -> GEOSGeometry:
    """Keep only the parts of the wanted kind (``make_valid`` may return a collection)."""
    wanted = "LineString" if kind == LINES else "Polygon"
    flat: list[Any] = []
    stack: list[Any] = [geom]
    while stack:
        g = stack.pop()
        if g.geom_type == wanted:
            flat.append(g)
        elif g.geom_type.startswith("Multi") or g.geom_type == "GeometryCollection":
            stack.extend(list(g))
    if not flat:
        raise BusinessRuleError.from_code("GEOMETRY_INVALID", data={"reason": "no usable parts"})
    return (MultiLineString if kind == LINES else MultiPolygon)(*flat, srid=SRID)


def check_bbox(geom: GEOSGeometry) -> None:
    min_lon, min_lat, max_lon, max_lat = settings.GEO_DSCC_BBOX
    x0, y0, x1, y1 = geom.extent
    if x0 < min_lon or y0 < min_lat or x1 > max_lon or y1 > max_lat:
        raise BusinessRuleError.from_code(
            "GEOMETRY_OUTSIDE_BBOX",
            data={"bbox": [min_lon, min_lat, max_lon, max_lat], "extent": [x0, y0, x1, y1]},
        )


def as_geojson(geom: GEOSGeometry | None) -> dict[str, Any] | None:
    return json.loads(geom.geojson) if geom is not None else None
