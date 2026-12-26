"""Load the regulatory rules from core/fixtures/regulatory_rules.json. Idempotent."""

import json
from datetime import date
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from apps.core.models import RegulatoryRule

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "regulatory_rules.json"


class Command(BaseCommand):
    help = "Seed core_regulatory_rule from docs/BUSINESS_RULES.md §2 (safe to run repeatedly)."

    def handle(self, *args: Any, **options: Any) -> None:
        created = updated = 0
        kept: set[str] = set()
        with transaction.atomic():
            for row in json.loads(FIXTURE.read_text(encoding="utf-8")):
                changed = Q(created_by__isnull=False) | Q(updated_by__isnull=False)
                if RegulatoryRule.objects.filter(changed, code=row["code"]).exists():
                    kept.add(row["code"])
                    continue  # an administrator has changed it: theirs stands (B-161)
                effective_to = row["effective_to"]
                obj, was_created = RegulatoryRule.objects.get_or_create(
                    code=row["code"],
                    effective_from=date.fromisoformat(row["effective_from"]),
                    defaults={
                        "value": row["value"],
                        "description_bn": row["description_bn"],
                        "description_en": row["description_en"],
                        "gazette_ref": row["gazette_ref"],
                        "effective_to": date.fromisoformat(effective_to) if effective_to else None,
                    },
                )
                if was_created:
                    created += 1
                    continue
                wanted = {
                    "value": row["value"],
                    "description_bn": row["description_bn"],
                    "description_en": row["description_en"],
                    "gazette_ref": row["gazette_ref"],
                    "effective_to": date.fromisoformat(effective_to) if effective_to else None,
                }
                if any(getattr(obj, k) != v for k, v in wanted.items()):
                    for k, v in wanted.items():
                        setattr(obj, k, v)
                    obj.save()
                    updated += 1
        self.stdout.write(f"seed_rules: {created} created, {updated} updated")
        if kept:
            self.stdout.write(
                "seed_rules: changed by a person, left alone: " + ", ".join(sorted(kept))
            )
