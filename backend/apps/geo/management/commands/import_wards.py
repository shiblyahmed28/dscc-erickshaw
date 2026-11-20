"""Replace ward boundaries from a GeoJSON file, matching by ward number (ids are kept)."""

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.core.exceptions import BusinessRuleError
from apps.geo import services
from apps.geo.enums import BoundarySource


class Command(BaseCommand):
    help = "import_wards --file wards.geojson --number-field WARD_NO --source OFFICIAL|OSM"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--file", type=Path, required=True)
        parser.add_argument("--number-field", required=True)
        parser.add_argument("--name-bn-field")
        parser.add_argument("--name-en-field")
        parser.add_argument("--source", choices=["OFFICIAL", "OSM"], required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            data = json.loads(options["file"].read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CommandError(f"Cannot read {options['file']}: {exc}") from exc
        features = data.get("features") if data.get("type") == "FeatureCollection" else None
        if not features:
            raise CommandError("The file must be a GeoJSON FeatureCollection with features.")
        try:
            result = services.import_ward_features(
                actor=None,
                features=features,
                number_field=options["number_field"],
                source=BoundarySource(options["source"]),
                name_bn_field=options["name_bn_field"],
                name_en_field=options["name_en_field"],
            )
        except BusinessRuleError as exc:
            raise CommandError(f"{exc.code}: {exc.message_en}") from exc
        skipped = result["skipped"] or "none"
        self.stdout.write(f"import_wards: {len(result['updated'])} updated, skipped: {skipped}")
