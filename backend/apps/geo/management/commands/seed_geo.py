"""Seed the 4 operating zones, sample wards/admin zones and sample layers (all SAMPLE, ADR-016).

Idempotent and non-destructive: existing rows (and edits made in the UI) are left alone.
"""

from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.core import colour, rules
from apps.geo import geometry, sample, services
from apps.geo.enums import BoundarySource
from apps.geo.geometry import LINES, POLYGONS
from apps.geo.models import OpZone, RestrictedRoad, Route, SlowArea, Ward

# Names and colours are SAMPLE: DSCC decides the real ones. Every colour keeps white text >= 4.5:1.
ZONES: list[dict[str, Any]] = [
    {
        "code": "Z1",
        "area_code_bn": "ক",
        "area_code_en": "KA",
        "name_bn": "পশ্চিম অঞ্চল (নমুনা)",
        "name_en": "West zone (sample)",
        "colour_name_bn": "নীল",
        "colour_name_en": "Blue",
        "colour_hex": "#1F6FD1",
    },
    {
        "code": "Z2",
        "area_code_bn": "খ",
        "area_code_en": "KHA",
        "name_bn": "মধ্য অঞ্চল (নমুনা)",
        "name_en": "Central zone (sample)",
        "colour_name_bn": "অ্যাম্বার",
        "colour_name_en": "Amber",
        "colour_hex": "#996600",
    },
    {
        "code": "Z3",
        "area_code_bn": "গ",
        "area_code_en": "GA",
        "name_bn": "পূর্ব অঞ্চল (নমুনা)",
        "name_en": "East zone (sample)",
        "colour_name_bn": "বেগুনি",
        "colour_name_en": "Purple",
        "colour_hex": "#7B4BC4",
    },
    {
        "code": "Z4",
        "area_code_bn": "ঘ",
        "area_code_en": "GHA",
        "name_bn": "দক্ষিণ-পূর্ব অঞ্চল (নমুনা)",
        "name_en": "South-east zone (sample)",
        "colour_name_bn": "সবুজাভ নীল",
        "colour_name_en": "Teal",
        "colour_hex": "#0B7A7A",
    },
]


class Command(BaseCommand):
    help = "Seed zones, sample wards, sample admin zones and sample routes/roads/slow areas."

    def handle(self, *args: Any, **options: Any) -> None:
        call_command("seed_rules", verbosity=0)  # slow areas read SLOW_AREA_SPEED_KMH
        created = 0
        for spec in ZONES:
            if colour.contrast_ratio(spec["colour_hex"], "#FFFFFF") < colour.MIN_TEXT_CONTRAST:
                raise CommandError(
                    f"Sample colour {spec['colour_hex']} is not legible with white text"
                )
            _, was_created = OpZone.objects.get_or_create(
                code=spec["code"], defaults={**spec, "is_sample": True}
            )
            created += was_created
        call_command("import_admin_zones", stdout=self.stdout)
        if not Ward.objects.exists():
            call_command("generate_sample_wards", stdout=self.stdout)
        layers = self._layers()
        for zone in OpZone.objects.filter(boundary__isnull=True):
            services.recompute_zone_boundary(zone)
        self.stdout.write(f"seed_geo: {created} zones created, {layers} sample layer rows created")

    @staticmethod
    def _layers() -> int:
        data = sample.load_json("sample_layers.json")
        made = 0
        for item in data["routes"]:
            if Route.objects.filter(code=item["code"]).exists():
                continue
            Route.objects.create(
                op_zone=OpZone.objects.get(code=item["zone"]),
                code=item["code"],
                name_bn=item["name_bn"],
                name_en=item["name_en"],
                geom=geometry.to_multi(item["geometry"], LINES),
                boundary_source=BoundarySource.SAMPLE,
            )
            made += 1
        for item in data["restricted_roads"]:
            if RestrictedRoad.objects.filter(name_en=item["name_en"]).exists():
                continue
            RestrictedRoad.objects.create(
                name_bn=item["name_bn"],
                name_en=item["name_en"],
                reason=item["reason"],
                geom=geometry.to_multi(item["geometry"], LINES),
                boundary_source=BoundarySource.SAMPLE,
            )
            made += 1
        for item in data["slow_areas"]:
            if SlowArea.objects.filter(name_en=item["name_en"]).exists():
                continue
            SlowArea.objects.create(
                name_bn=item["name_bn"],
                name_en=item["name_en"],
                kind=item["kind"],
                geom=geometry.to_multi(item["geometry"], POLYGONS),
                speed_limit_kmh=rules.int_("SLOW_AREA_SPEED_KMH"),
                boundary_source=BoundarySource.SAMPLE,
            )
            made += 1
        return made
