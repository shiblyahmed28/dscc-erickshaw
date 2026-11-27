"""Seed the police divisions and the ward map (W6.1). Idempotent: existing divisions and ward
lines are never overwritten, so a map the police corrected stays as they left it.

The ward map is a best judgement from the geography (wards are split by number into the four
divisions, from the north-west to the south-east of DSCC) and every seeded line is marked
``needs_review`` for the police to confirm."""

from django.contrib.gis.db.models import Union
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.geo.models import Ward
from apps.police.models import InspectionPlace, PoliceDivision, PoliceDivisionWard

DIVISIONS = [
    ("MOTIJHEEL", "মতিঝিল বিভাগ", "Motijheel Division", 1),
    ("WARI", "ওয়ারী বিভাগ", "Wari Division", 2),
    ("LALBAGH", "লালবাগ বিভাগ", "Lalbagh Division", 3),
    ("RAMNA", "রমনা বিভাগ", "Ramna Division", 4),
]
# the inspection place of each division (a first place so slots can be published at once)
PLACES = {
    "MOTIJHEEL": ("মতিঝিল পরিদর্শন কেন্দ্র", "Motijheel inspection point"),
    "WARI": ("ওয়ারী পরিদর্শন কেন্দ্র", "Wari inspection point"),
    "LALBAGH": ("লালবাগ পরিদর্শন কেন্দ্র", "Lalbagh inspection point"),
    "RAMNA": ("রমনা পরিদর্শন কেন্দ্র", "Ramna inspection point"),
}


def judge(ward_number: int, total: int) -> str:
    """The division of a ward by its place in the numbering (four equal bands)."""
    band = min(3, (ward_number - 1) * 4 // max(total, 1)) if ward_number > 0 else 0
    return ["RAMNA", "WARI", "MOTIJHEEL", "LALBAGH"][band]


class Command(BaseCommand):
    help = "Seed the police divisions, a place each and the (to be reviewed) ward map."

    @transaction.atomic
    def handle(self, *args: object, **options: object) -> None:
        by_code: dict[str, PoliceDivision] = {}
        for code, bn, en, order in DIVISIONS:
            division, _ = PoliceDivision.objects.get_or_create(
                code=code, defaults={"name_bn": bn, "name_en": en, "sort_order": order}
            )
            by_code[code] = division
            bn_place, en_place = PLACES[code]
            if not division.places.exists():
                InspectionPlace.objects.create(
                    division=division, name_bn=bn_place, name_en=en_place
                )
        wards = list(Ward.objects.filter(is_active=True).order_by("number"))
        total = max((w.number for w in wards), default=0)
        made = 0
        for ward in wards:
            _, new = PoliceDivisionWard.objects.get_or_create(
                ward=ward,
                defaults={"division": by_code[judge(ward.number, total)], "needs_review": True},
            )
            made += int(new)
        placed = self._place_on_map(by_code)
        self.stdout.write(
            self.style.SUCCESS(
                f"seed_police: {len(by_code)} divisions, {made} ward lines added, "
                f"{placed} places put on the map"
            )
        )

    @staticmethod
    def _place_on_map(by_code: dict[str, PoliceDivision]) -> int:
        """W6.3: a seeded place that has no position yet is put on a point inside its division (a
        placeholder like the places themselves; the police move it in Police divisions)."""
        placed = 0
        for division in by_code.values():
            shape = Ward.objects.filter(
                police_division_link__division=division, boundary__isnull=False
            ).aggregate(shape=Union("boundary"))["shape"]
            if shape is None:
                continue
            point = shape.point_on_surface
            placed += division.places.filter(latitude__isnull=True, longitude__isnull=True).update(
                latitude=round(point.y, 6), longitude=round(point.x, 6)
            )
        return placed
