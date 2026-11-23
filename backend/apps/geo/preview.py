"""A self-contained HTML preview of the ward geography over OpenStreetMap (R1.1 manual check).

``export_geo_preview`` writes it to ``docs/geo/derived/preview.html``: open it in a browser and
compare it with the PDF zone map. Leaflet and the OSM tiles load from the internet (attribution
included); the shapes are embedded, so the file works without the application running.
"""

import json
from typing import Any

from .models import AdminZone, OpZone, Ward

LEAFLET = "https://unpkg.com/leaflet@1.9.4/dist"

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>DSCC wards preview (R1.1)</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="__LEAFLET__/leaflet.css">
<style>
 html,body,#map{height:100%;margin:0} body{font:14px system-ui,sans-serif}
 .tip{font-weight:700;color:#111;background:#fffd;border:0;box-shadow:none;padding:0 3px}
 .box{background:#fff;padding:8px 10px;border-radius:6px;box-shadow:0 1px 6px #0005;line-height:1.5}
 .sw{display:inline-block;width:12px;height:12px;margin-right:6px;vertical-align:-1px}
</style></head><body><div id="map"></div>
<script src="__LEAFLET__/leaflet.js"></script>
<script>
const WARDS = __WARDS__;
const ADMIN = __ADMIN__;
const ZONES = __ZONES__;
const map = L.map('map').fitBounds(__BOUNDS__);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  {maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'}).addTo(map);
const wards = L.geoJSON(WARDS, {
  style: f => ({color: '#222', weight: 1, fillColor: f.properties.colour, fillOpacity: 0.45}),
  onEachFeature: (f, layer) => {
    const p = f.properties;
    layer.bindTooltip(String(p.number), {permanent: true, direction: 'center', className: 'tip'});
    layer.bindPopup('<b>Ward ' + p.number + '</b><br>Admin zone ' + p.admin_zone +
      '<br>Colour zone: ' + p.zone + ' (' + p.assignment + ')<br>Shape: ' + p.source);
  }}).addTo(map);
const admin = L.geoJSON(ADMIN, {
  style: () => ({color: '#d00', weight: 3, fill: false, dashArray: '8 6'})});
const zones = L.geoJSON(ZONES, {
  style: f => ({color: f.properties.colour, weight: 4, fill: false})}).addTo(map);
L.control.layers(null, {
  'Wards': wards,
  'Colour zones (outline)': zones,
  'Administrative zones (outline)': admin}).addTo(map);
const legend = L.control({position: 'bottomleft'});
legend.onAdd = () => {
  const d = L.DomUtil.create('div', 'box');
  const rows = ZONES.features.map(f =>
    '<span class="sw" style="background:' + f.properties.colour + '"></span>' +
    f.properties.name);
  d.innerHTML = '<b>Colour zones (default per ward)</b><br>' + rows.join('<br>') +
    '<br><small>Check wards 7, 63 and 73 against the PDF map.<br>' +
    'Shapes are traced from the PDF (DSCC_MAP_TRACED).</small>';
  return d;
};
legend.addTo(map);
</script></body></html>
"""


def _feature(geom: Any, props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "Feature", "properties": props, "geometry": json.loads(geom.json)}


def build_html() -> str:
    wards = [
        _feature(
            w.boundary,
            {
                "number": w.number,
                "admin_zone": w.admin_zone.number if w.admin_zone else None,
                "zone": w.op_zone.colour_name_en,
                "colour": w.op_zone.colour_hex,
                "assignment": w.assignment_source,
                "source": w.boundary_source,
            },
        )
        for w in Ward.objects.select_related("op_zone", "admin_zone").filter(boundary__isnull=False)
    ]
    zones = [
        _feature(z.boundary, {"name": z.name_en, "colour": z.colour_hex})
        for z in OpZone.objects.filter(boundary__isnull=False)
    ]
    admin = [
        _feature(a.boundary, {"name": a.name_en})
        for a in AdminZone.objects.filter(boundary__isnull=False)
    ]
    xs, ys = [], []
    for z in OpZone.objects.filter(boundary__isnull=False):
        if z.boundary is None:
            continue
        x0, y0, x1, y1 = z.boundary.extent
        xs += [x0, x1]
        ys += [y0, y1]
    bounds = [[min(ys), min(xs)], [max(ys), max(xs)]] if xs else [[23.7, 90.4], [23.71, 90.41]]
    dump = lambda obj: json.dumps(  # noqa: E731
        {"type": "FeatureCollection", "features": obj}, ensure_ascii=False, separators=(",", ":")
    )
    return (
        _PAGE.replace("__LEAFLET__", LEAFLET)
        .replace("__WARDS__", dump(wards))
        .replace("__ADMIN__", dump(admin))
        .replace("__ZONES__", dump(zones))
        .replace("__BOUNDS__", json.dumps(bounds))
    )
