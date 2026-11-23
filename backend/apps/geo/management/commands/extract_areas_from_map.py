"""Extract place labels from the zone-map PDF into a DRAFT Excel (R1.2, R-D6).

Never imports anything: a person corrects ``areas_draft.xlsx`` and then loads it with the area
import (Settings → Geography → Areas). Needs the wards in the database (``seed_geo``).
"""

from pathlib import Path
from typing import Any

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError

from apps.geo import map_labels, tracing
from apps.geo.models import Ward


class Command(BaseCommand):
    help = "extract_areas_from_map --pdf map.pdf [--out docs/geo/derived/areas_draft.xlsx]"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--pdf", type=Path, required=True)
        parser.add_argument("--out", type=Path, default=Path("docs/geo/derived/areas_draft.xlsx"))

    def handle(self, *args: Any, **options: Any) -> None:
        wards = [
            (w.number, w.boundary)
            for w in Ward.objects.filter(boundary__isnull=False)
            if w.boundary
        ]
        if not wards:
            raise CommandError("No ward boundaries in the database: run seed_geo first.")
        try:
            labels = map_labels.extract_labels(options["pdf"])
            georef = tracing.fit_georef(tracing.read_map(options["pdf"]).ticks)
        except (ValueError, ImportError, OSError) as exc:
            raise CommandError(f"Extraction failed: {exc}") from exc

        def ward_of(lon: float, lat: float) -> int | None:
            point = Point(lon, lat, srid=4326)
            return next((n for n, boundary in wards if boundary.contains(point)), None)

        rows = map_labels.draft_rows(labels, georef, ward_of)
        map_labels.write_draft_xlsx(rows, options["out"])
        placed = sum(r.ward_no is not None for r in rows)
        high = sum(r.confidence >= 0.5 for r in rows)
        self.stdout.write(
            f"extract_areas_from_map: {len(labels)} labels, {len(rows)} rows "
            f"({placed} with a ward, {high} with confidence >= 0.5) → {options['out']}"
        )
