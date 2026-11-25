"""Create version 1 of every registry setting that has none yet, with its default (W1.2).

Idempotent. Existing versions are never touched, so admin changes survive. The structured settings
that have their own page (number format, plate, card, ...) are created by their pages on first save
and default in code until then, so they are skipped here.
"""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.core import settings_registry
from apps.core.models import SETTING_BASE_DATE, Setting


class Command(BaseCommand):
    help = "Seed the default value (version 1) of every generic registry setting."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        created = 0
        for definition in settings_registry.REGISTRY.values():
            if definition.managed or Setting.objects.filter(code=definition.key).exists():
                continue
            Setting.objects.create(
                code=definition.key,
                group=definition.group,
                owner_org=definition.owner,
                value=definition.default,
                effective_from=SETTING_BASE_DATE,
                reason="initial value",
            )
            created += 1
        self.stdout.write(f"seed_settings: {created} created")
