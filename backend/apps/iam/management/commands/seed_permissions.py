"""Sync the permission catalogue from ``apps/iam/registry.py`` into ``iam_permission``."""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.iam import access
from apps.iam.models import Permission
from apps.iam.registry import PERMISSIONS

FIELDS = ("module", "kind", "name_bn", "name_en", "description_bn", "description_en")


class Command(BaseCommand):
    help = "Upsert the permission catalogue; codes removed from the registry are deactivated."

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        created = updated = 0
        known = {p.code: p for p in Permission.objects.all()}
        for definition in PERMISSIONS:
            existing = known.get(definition.code)
            values = {f: getattr(definition, f) for f in FIELDS}
            if existing is None:
                Permission.objects.create(code=definition.code, **values)
                created += 1
                continue
            changed = [f for f, v in values.items() if getattr(existing, f) != v]
            if not existing.is_active:
                existing.is_active = True
                changed.append("is_active")
            if changed:
                for f in changed:
                    if f != "is_active":
                        setattr(existing, f, values[f])
                existing.save()
                updated += 1
        wanted = {p.code for p in PERMISSIONS}
        retired = (
            Permission.objects.filter(is_active=True)
            .exclude(code__in=wanted)
            .update(is_active=False)
        )
        if created or updated or retired:
            access.bump_global_version()
        self.stdout.write(
            f"seed_permissions: {created} created, {updated} updated, {retired} deactivated"
        )
