"""Seed one sample DSCC inspection centre (marked SAMPLE: DSCC supplies the real list)."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.compliance.enums import CentreKind
from apps.compliance.models import InspectionCentre


class Command(BaseCommand):
    help = "Seed a sample inspection centre (safe to run again)."

    def handle(self, *args: Any, **options: Any) -> None:
        _, created = InspectionCentre.objects.get_or_create(
            name_en="DSCC inspection centre (sample)",
            defaults={
                "name_bn": "ডিএসসিসি পরিদর্শন কেন্দ্র (নমুনা)",
                "kind": CentreKind.DSCC,
                "address": "Nagar Bhaban, Dhaka",
                "is_sample": True,
            },
        )
        self.stdout.write(f"seed_inspection_centres: {'created' if created else 'exists'}")
