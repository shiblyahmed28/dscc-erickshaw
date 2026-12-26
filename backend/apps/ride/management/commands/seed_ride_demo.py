"""Demonstration only (RD1.1): a tariff, the landmarks and one service area for DSCC Ride. Safe to
run again. ``seed_demo`` runs it too."""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.ride import demo


class Command(BaseCommand):
    help = "Seed the demonstration data of DSCC Ride (dev/demo installs only)."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG and not settings.ALLOW_DEMO_SEED:
            raise CommandError("this is a production build: set ALLOW_DEMO_SEED=true for a demo")
        made = demo.seed()
        self.stdout.write(
            f"seed_ride_demo: {made['tariff']} tariff, {made['area']} area, "
            f"{made['places']} places made; RIDE_ENABLED is left as it is"
        )
