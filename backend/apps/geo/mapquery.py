"""Map-view helpers for the GeoJSON endpoints (P5.3): ``?bbox=minLon,minLat,maxLon,maxLat`` limits
a layer to what the map shows, ``?zoom=`` simplifies geometries by zoom level (and turns on a
short cache). Without them an endpoint answers exactly as before."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from django.contrib.gis.geos import Polygon
from django.core.cache import cache
from django.db.models import QuerySet
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request

from .models import SRID

CACHE_SECONDS = 300
_TOLERANCE: ContextVar[float | None] = ContextVar("geo_simplify_tolerance", default=None)


def parse_bbox(raw: str | None) -> Polygon | None:
    if not raw:
        return None
    try:
        lon0, lat0, lon1, lat1 = (float(p) for p in raw.split(","))
    except ValueError as exc:
        raise ValidationError({"bbox": "minLon,minLat,maxLon,maxLat"}) from exc
    if not (-180 <= lon0 < lon1 <= 180 and -90 <= lat0 < lat1 <= 90):
        raise ValidationError({"bbox": "minLon,minLat,maxLon,maxLat"})
    box = Polygon.from_bbox((lon0, lat0, lon1, lat1))
    box.srid = SRID
    return box


def parse_zoom(raw: str | None) -> int | None:
    if raw in (None, ""):
        return None
    try:
        zoom = int(str(raw))
    except ValueError as exc:
        raise ValidationError({"zoom": "an integer from 1 to 20"}) from exc
    if not 1 <= zoom <= 20:
        raise ValidationError({"zoom": "an integer from 1 to 20"})
    return zoom


def tolerance_for_zoom(zoom: int) -> float:
    """Simplification tolerance in degrees: coarse when zoomed out, none close up."""
    if zoom >= 16:
        return 0.0
    return min(0.01, max(0.00002, 0.0005 * 2 ** (12 - zoom)))


@contextmanager
def simplifying(tolerance: float | None) -> Iterator[None]:
    token = _TOLERANCE.set(tolerance or None)
    try:
        yield
    finally:
        _TOLERANCE.reset(token)


def current_tolerance() -> float | None:
    return _TOLERANCE.get()


def narrow(qs: QuerySet[Any], field: str, request: Request) -> QuerySet[Any]:
    """Keep only rows whose geometry meets the requested bbox."""
    box = parse_bbox(request.query_params.get("bbox"))
    return qs if box is None else qs.filter(**{f"{field}__intersects": box})


def cached_geojson(request: Request, layer: str, scope: str, build: Any) -> dict[str, Any]:
    """Run ``build()`` (the GeoJSON builder), simplified by ``?zoom=`` and cached for five
    minutes per (layer, zoom, bbox rounded to 0.01 degree, scope) when a zoom is given."""
    zoom = parse_zoom(request.query_params.get("zoom"))
    if zoom is None:
        data: dict[str, Any] = build()
        return data
    box = request.query_params.get("bbox", "")
    rounded = ",".join(f"{round(float(p), 2)}" for p in box.split(",")) if box else ""
    key = f"geo:{layer}:{zoom}:{rounded}:{scope}"
    hit = cache.get(key)
    if hit is not None:
        return dict(hit)
    with simplifying(tolerance_for_zoom(zoom)):
        data = build()
    cache.set(key, data, CACHE_SECONDS)
    return data
