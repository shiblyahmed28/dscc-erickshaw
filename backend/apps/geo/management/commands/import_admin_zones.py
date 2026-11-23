"""Create or update administrative zones from a JSON file (default: DSCC's 10 zones, Zone 01-10)."""

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.geo import geography
from apps.geo.enums import BoundarySource
from apps.geo.models import AdminZone


class Command(BaseCommand):
    help = "import_admin_zones [--file zones.json --source OFFICIAL]"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--file", type=Path)
        parser.add_argument(
            "--source", choices=[s.value for s in BoundarySource], default="DSCC_MAP_TRACED"
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if options["file"]:
            try:
                data = json.loads(options["file"].read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise CommandError(f"Cannot read {options['file']}: {exc}") from exc
        else:
            data = {
                "zones": [
                    {"number": n, "name_bn": bn, "name_en": en}
                    for n in sorted(geography.admin_zone_wards())
                    for bn, en in [geography.admin_zone_names(n)]
                ]
            }
        created = updated = 0
        for item in data.get("zones", []):
            zone, was_created = AdminZone.objects.get_or_create(
                number=item["number"],
                defaults={
                    "name_bn": item["name_bn"],
                    "name_en": item["name_en"],
                    "boundary_source": options["source"],
                },
            )
            created += was_created
            if not was_created and (options["file"] or zone.boundary_source == "SAMPLE"):
                zone.name_bn, zone.name_en = item["name_bn"], item["name_en"]
                zone.boundary_source = options["source"]
                zone.save()
                updated += 1
        self.stdout.write(f"import_admin_zones: {created} created, {updated} updated")
