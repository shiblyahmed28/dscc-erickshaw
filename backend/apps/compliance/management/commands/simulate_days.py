"""Dev only: run the nightly compliance jobs for each of the next N days (``make simulate-days``).

Jobs take an explicit date, so nothing is faked globally: day by day the cycle generator, the
status/reminder job, the fitness expiry and the economic-life job run exactly as at night. This
**writes to the database** (future-dated invoices, cycles, events): never run it on production.
"""

from datetime import date, timedelta
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.compliance import jobs


class Command(BaseCommand):
    help = "Run the nightly compliance jobs for each of the next DAYS days (development only)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--days", type=int, required=True, help="how many days to run")
        parser.add_argument("--start", help="first day after this date (default today)")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG and not getattr(settings, "ALLOW_SIMULATE_DAYS", False):
            raise CommandError("simulate_days is for development only (DEBUG is off)")
        days = int(options["days"])
        if days < 1 or days > 5000:
            raise CommandError("--days must be between 1 and 5000")
        start = date.fromisoformat(options["start"]) if options["start"] else timezone.localdate()
        totals: dict[str, int] = {}
        for n in range(1, days + 1):
            result = jobs.run_all(start + timedelta(days=n))
            for key, value in result.items():
                if key != "date" and value:
                    totals[key] = totals.get(key, 0) + value
                    self.stdout.write(f"{result['date']}: {key} {value}")
        self.stdout.write(self.style.SUCCESS(f"simulated {days} days from {start}: {totals}"))
