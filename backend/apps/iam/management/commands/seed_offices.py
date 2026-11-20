"""Seed the head office and sample zonal offices (zone links arrive in P1.3)."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.iam.enums import OfficeType
from apps.iam.models import Office

OFFICES: list[dict[str, Any]] = [
    {
        "code": "HQ",
        "office_type": OfficeType.HQ,
        "name_bn": "নগর ভবন",
        "name_en": "Nagar Bhaban",
        "is_sample": False,
    },
    {
        "code": "ZONAL-1",
        "office_type": OfficeType.ZONAL,
        "name_bn": "প্রথম অঞ্চল কার্যালয় (নমুনা)",
        "name_en": "Zone 1 office (sample)",
        "is_sample": True,
    },
    {
        "code": "ZONAL-2",
        "office_type": OfficeType.ZONAL,
        "name_bn": "দ্বিতীয় অঞ্চল কার্যালয় (নমুনা)",
        "name_en": "Zone 2 office (sample)",
        "is_sample": True,
    },
    {
        "code": "ZONAL-3",
        "office_type": OfficeType.ZONAL,
        "name_bn": "তৃতীয় অঞ্চল কার্যালয় (নমুনা)",
        "name_en": "Zone 3 office (sample)",
        "is_sample": True,
    },
    {
        "code": "ZONAL-4",
        "office_type": OfficeType.ZONAL,
        "name_bn": "চতুর্থ অঞ্চল কার্যালয় (নমুনা)",
        "name_en": "Zone 4 office (sample)",
        "is_sample": True,
    },
]


class Command(BaseCommand):
    help = "Create the head office and the sample zonal offices if missing."

    def handle(self, *args: Any, **options: Any) -> None:
        created = 0
        for spec in OFFICES:
            _, was_created = Office.objects.get_or_create(code=spec["code"], defaults=spec)
            created += was_created
        self.stdout.write(f"seed_offices: {created} created")
