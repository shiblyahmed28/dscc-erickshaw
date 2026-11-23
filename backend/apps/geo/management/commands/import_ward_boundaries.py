"""Replace ward boundaries from a GeoJSON file, matching by ward number (ids are kept).

Used for the traced DSCC map (``wards_traced.geojson``), the geodash.gov.bd layer when it is
available, or official GIS data later. ``--dry-run`` validates and reports without writing.
"""

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.core.exceptions import BusinessRuleError
from apps.geo import geometry, services
from apps.geo.enums import BoundarySource
from apps.geo.geometry import POLYGONS
from apps.geo.models import Ward


class Command(BaseCommand):
    help = (
        "import_ward_boundaries --source wards.geojson [--number-field ward_no] "
        "[--boundary-source DSCC_MAP_TRACED|OFFICIAL|OSM] [--dry-run]"
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--source", type=Path, required=True, help="GeoJSON FeatureCollection")
        parser.add_argument("--number-field", default="ward_no")
        parser.add_argument("--name-bn-field")
        parser.add_argument("--name-en-field")
        parser.add_argument(
            "--boundary-source",
            choices=[BoundarySource.OFFICIAL, BoundarySource.OSM, BoundarySource.DSCC_MAP_TRACED],
            default=BoundarySource.DSCC_MAP_TRACED.value,
        )
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        path: Path = options["source"]
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CommandError(f"Cannot read {path}: {exc}") from exc
        features = data.get("features") if data.get("type") == "FeatureCollection" else None
        if not features:
            raise CommandError("The file must be a GeoJSON FeatureCollection with features.")
        if options["dry_run"]:
            self._dry_run(features, options["number_field"])
            return
        try:
            result = services.import_ward_features(
                actor=None,
                features=features,
                number_field=options["number_field"],
                source=BoundarySource(options["boundary_source"]),
                name_bn_field=options["name_bn_field"],
                name_en_field=options["name_en_field"],
            )
        except BusinessRuleError as exc:
            raise CommandError(f"{exc.code}: {exc.message_en}") from exc
        skipped = result["skipped"] or "none"
        self.stdout.write(
            f"import_ward_boundaries: {len(result['updated'])} updated, skipped: {skipped}"
        )

    def _dry_run(self, features: list[dict[str, Any]], number_field: str) -> None:
        known = set(Ward.objects.values_list("number", flat=True))
        would: list[int] = []
        skipped: list[int] = []
        invalid: list[int] = []
        for index, feature in enumerate(features):
            try:
                number = int((feature.get("properties") or {})[number_field])
                geometry.to_multi(feature, POLYGONS, make_valid=True)
            except KeyError, TypeError, ValueError, BusinessRuleError:
                invalid.append(index)
                continue
            (would if number in known else skipped).append(number)
        missing = sorted(known - set(would))
        self.stdout.write(
            f"import_ward_boundaries (dry run): would update {len(would)} wards, "
            f"skipped: {skipped or 'none'}, invalid feature indexes: {invalid or 'none'}, "
            f"wards without a feature: {missing or 'none'}"
        )
