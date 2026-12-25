"""Load the city's own list of areas (mahallas) of the 75 wards, once (docs/geo/README.md).

Safe to run at every start: a list that was loaded before is not loaded again, so what an
administrator changed in Settings → Geography → Areas stays. A newer list is a new file name.
"""

from typing import Any

from django.core.management.base import BaseCommand

from apps.geo import area_services, sample


class Command(BaseCommand):
    help = "Seed the areas (mahallas) of the 75 wards from the official list."

    def handle(self, *args: Any, **options: Any) -> None:
        path = sample.AREAS_OFFICIAL
        report = area_services.seed_areas(file_name=path.name, content=path.read_bytes())
        self.stdout.write(
            "seed_areas: loaded before"
            if report is None
            else f"seed_areas: {report.create} areas created"
        )
