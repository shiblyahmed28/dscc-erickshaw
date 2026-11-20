"""Run every seed command that exists, in DATABASE.md §16 order. Idempotent: safe to run again."""

from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Seed masters: rules, then this year's working calendar (later phases add theirs)."

    def handle(self, *args: Any, **options: Any) -> None:
        # Order follows DATABASE.md §16; later sub-phases append seed_geo, seed_fees, ...
        call_command("seed_rules", stdout=self.stdout)
        call_command("seed_calendar", year=timezone.localdate().year, stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS("seed_all: done"))
