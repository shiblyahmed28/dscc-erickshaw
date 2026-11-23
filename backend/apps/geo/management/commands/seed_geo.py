"""Seed DSCC's real geography (R1.1) and the sample layers (still SAMPLE, ADR-016).

Idempotent and non-destructive: rows edited in master settings are left alone.
"""

import json
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from apps.core import colour, rules
from apps.geo import geography, geometry, sample, services
from apps.geo.enums import BoundarySource, WardAssignmentSource
from apps.geo.geometry import LINES, POLYGONS
from apps.geo.models import AdminZone, OpZone, RestrictedRoad, Route, SlowArea, Ward


class Command(BaseCommand):
    help = (
        "Seed DSCC's 4 colour zones, 10 administrative zones, 75 wards (traced boundaries) "
        "and the sample routes/roads/slow areas."
    )

    def handle(self, *args: Any, **options: Any) -> None:
        call_command("seed_rules", verbosity=0)  # slow areas read SLOW_AREA_SPEED_KMH
        created = self._colour_zones()
        call_command("import_admin_zones", stdout=self.stdout)
        changed = self._wards()
        if changed:  # only wards that are new or still SAMPLE get the traced shape
            features = json.loads(sample.WARDS_TRACED.read_text(encoding="utf-8"))["features"]
            services.import_ward_features(
                actor=None,
                features=[f for f in features if f["properties"]["ward_no"] in changed],
                number_field="ward_no",
                source=BoundarySource.DSCC_MAP_TRACED,
            )
        layers = self._layers()
        result = services.rebuild_zone_geometry()
        self.stdout.write(
            f"seed_geo: {created} zones created, {len(changed)} wards created or reset, "
            f"{layers} sample layer rows created, {result['admin_zones']} administrative zones"
        )

    @staticmethod
    def _colour_zones() -> int:
        """Create the 4 colour zones; a row still marked SAMPLE is replaced by the real data,
        a row edited in master settings is left alone (except for filling a missing number)."""
        created = 0
        for spec in geography.load()["colour_zones"]:
            if colour.contrast_ratio(spec["colour_hex"], "#FFFFFF") < colour.MIN_TEXT_CONTRAST:
                raise CommandError(f"Colour {spec['colour_hex']} is not legible with white text")
            fields = {k: v for k, v in spec.items() if k not in ("code", "admin_zones")}
            zone, was_created = OpZone.objects.get_or_create(
                code=spec["code"], defaults={**fields, "is_sample": False}
            )
            created += was_created
            if not was_created and zone.is_sample:
                for key, value in fields.items():
                    setattr(zone, key, value)
                zone.is_sample = False
                zone.save()
            elif not was_created and zone.zone_number is None:
                zone.zone_number = spec["zone_number"]
                zone.save(update_fields=["zone_number", "updated_at"])
        return created

    @staticmethod
    def _wards() -> set[int]:
        """Create wards 1-75 with their administrative zone and default colour zone. Existing
        wards are only reset while they are still SAMPLE data (hard rule: never overwrite edits)."""
        zones = {z.code: z for z in OpZone.objects.all()}
        admins = {a.number: a for a in AdminZone.objects.all()}
        colour_of = geography.ward_colour_zone()
        changed: set[int] = set()
        for number, admin_number in sorted(geography.ward_admin_zone().items()):
            bn, en = geography.ward_names(number)
            values = {
                "name_bn": bn,
                "name_en": en,
                "admin_zone": admins[admin_number],
                "op_zone": zones[colour_of[number]],
                "assignment_source": WardAssignmentSource.MAP_JUDGEMENT,
            }
            ward, was_created = Ward.objects.get_or_create(number=number, defaults=values)
            if was_created or ward.boundary_source == BoundarySource.SAMPLE:
                if not was_created:
                    for key, value in values.items():
                        setattr(ward, key, value)
                    ward.save()
                changed.add(number)
        return changed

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
