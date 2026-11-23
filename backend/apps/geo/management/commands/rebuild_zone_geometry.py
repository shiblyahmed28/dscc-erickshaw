"""Recompute colour-zone and administrative-zone boundaries as the union of their wards.

Run after any ward change made outside the UI. Idempotent."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.geo import services


class Command(BaseCommand):
    help = "rebuild_zone_geometry: zone boundary = union of its active wards"

    def handle(self, *args: Any, **options: Any) -> None:
        result = services.rebuild_zone_geometry()
        self.stdout.write(
            f"rebuild_zone_geometry: {result['colour_zones']} colour zones, "
            f"{result['admin_zones']} administrative zones"
        )
