"""Create the 75 schematic SAMPLE wards inside the sample outline (never official data)."""

from typing import Any

from django.contrib.gis.geos import MultiPolygon
from django.core.management.base import BaseCommand, CommandError

from apps.geo import sample, services
from apps.geo.enums import BoundarySource
from apps.geo.models import WARD_COUNT, AdminZone, OpZone, Ward


class Command(BaseCommand):
    help = "Generate 75 SAMPLE wards (only when no wards exist). Replace them with import_wards."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--dry-run", action="store_true", help="Print the plan, write nothing.")

    def handle(self, *args: Any, **options: Any) -> None:
        pieces = sample.split_outline(sample.load_outline())
        codes = sample.zone_codes(pieces)
        counts = {c: codes.count(c) for c in sorted(set(codes))}
        if options["dry_run"]:
            self.stdout.write(f"would create {len(pieces)} SAMPLE wards; per zone: {counts}")
            return
        if Ward.objects.exists():
            self.stdout.write("generate_sample_wards: wards already exist, nothing done")
            return
        zones = {z.code: z for z in OpZone.objects.all()}
        missing = set(codes) - set(zones)
        if missing:
            raise CommandError(f"Create the operating zones first (missing {sorted(missing)}).")
        admin_zones = list(AdminZone.objects.order_by("number"))
        for index, (piece, code) in enumerate(zip(pieces, codes, strict=True), start=1):
            bn, en = sample.ward_names(index)
            admin = (
                admin_zones[(index - 1) * len(admin_zones) // WARD_COUNT] if admin_zones else None
            )
            ward = Ward(
                number=index,
                name_bn=bn,
                name_en=en,
                op_zone=zones[code],
                admin_zone=admin,
                boundary_source=BoundarySource.SAMPLE,
            )
            ward.boundary = MultiPolygon(piece, srid=sample.SRID)
            ward.save()
        for zone in zones.values():
            services.recompute_zone_boundary(zone)
        self.stdout.write(f"generate_sample_wards: {len(pieces)} created; per zone: {counts}")
