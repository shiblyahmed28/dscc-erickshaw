"""Run every seed command that exists, in DATABASE.md §16 order. Idempotent: safe to run again."""

from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Seed masters: rules, calendar, fees, geo, fleet, permissions, roles, offices."

    def handle(self, *args: Any, **options: Any) -> None:
        # Order follows DATABASE.md §16; later sub-phases append seed_geo, seed_fees, ...
        call_command("seed_rules", stdout=self.stdout)
        call_command("seed_settings", stdout=self.stdout)
        call_command("seed_calendar", year=timezone.localdate().year, stdout=self.stdout)
        call_command("seed_fees", stdout=self.stdout)
        call_command("seed_geo", stdout=self.stdout)
        call_command("seed_areas", stdout=self.stdout)
        call_command("seed_fleet_masters", stdout=self.stdout)
        call_command("seed_permissions", stdout=self.stdout)
        call_command("seed_roles", stdout=self.stdout)
        call_command("seed_offices", stdout=self.stdout)
        call_command("seed_policies", stdout=self.stdout)
        call_command("seed_checklist", stdout=self.stdout)
        call_command("seed_homepage", stdout=self.stdout)  # X10.8: the first published homepage
        call_command("seed_checklist_templates", stdout=self.stdout)  # X3.3: scored checklists
        call_command("seed_templates", stdout=self.stdout)
        call_command("seed_inspection_centres", stdout=self.stdout)
        call_command("seed_police", stdout=self.stdout)
        call_command("seed_offences", stdout=self.stdout)  # X1.3: Rule 19 offences and fines
        self.stdout.write(self.style.SUCCESS("seed_all: done"))
