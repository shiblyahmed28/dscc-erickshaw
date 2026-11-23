"""Trace the 75 ward boundaries from the DSCC zone-map PDF (R1.1; docs/geo/README.md).

Writes a GeoJSON for review (default ``docs/geo/derived/wards_traced.geojson``); the database is
not touched, ``import_ward_boundaries`` loads it. Idempotent: same PDF, same output.
"""

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.geo import tracing
from apps.geo.enums import BoundarySource


class Command(BaseCommand):
    help = "trace_wards_from_pdf --pdf map.pdf [--out wards_traced.geojson]"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--pdf", type=Path, required=True)
        parser.add_argument(
            "--out", type=Path, default=Path("docs/geo/derived/wards_traced.geojson")
        )

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            wards, georef, vectors = tracing.trace_pdf(options["pdf"])
        except (OSError, ValueError, ImportError) as exc:
            raise CommandError(f"Tracing failed: {exc}") from exc
        missing = sorted(set(range(1, 76)) - set(wards))
        if missing:
            raise CommandError(f"No polygon for wards {missing}; nothing written.")
        features = [
            {
                "type": "Feature",
                "properties": {
                    "ward_no": n,
                    "boundary_source": BoundarySource.DSCC_MAP_TRACED.value,
                },
                "geometry": json.loads(wards[n].json),
            }
            for n in sorted(wards)
        ]
        doc = {
            "type": "FeatureCollection",
            "name": "dscc_wards_traced_from_zone_map_pdf",
            "properties": {
                "source": "DSCC E-Rickshaw Zone Map (Urban Planning Dept, Nov 2026)",
                "method": "georeferenced vector trace, see docs/geo/README.md",
                "crs": "EPSG:4326",
                "georef_rms_m": round(georef.rms_m, 2),
                "georef_max_m": round(georef.max_m, 2),
                "ticks": len(vectors.ticks),
            },
            "features": features,
        }
        out: Path = options["out"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        self.stdout.write(
            f"trace_wards_from_pdf: {len(features)} wards, {len(vectors.ticks)} ticks, "
            f"georeferencing RMS {georef.rms_m:.2f} m (max {georef.max_m:.2f} m) → {out}"
        )
