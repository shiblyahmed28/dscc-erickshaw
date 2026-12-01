"""X2.6: report this city's per-NID counts of every person with a NID to the national hub (after
the hub was down for a while, or to fill a new hub). Idempotent: the hub keeps the latest count.
Only national hashes, kinds, counts and the city code are sent."""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.person import nid_limits
from apps.person.models import Person
from integrations.intercc import HubUnavailable


class Command(BaseCommand):
    help = "Report every person's per-NID counts to the national hub (X2.6). Safe to repeat."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.HUB_ENABLED:
            raise CommandError("HUB_ENABLED is off: there is no hub to report to.")
        sent = failed = 0
        for person in Person.objects.exclude(nid_hash__isnull=True).iterator():
            try:
                nid_limits.report_now(person)
            except HubUnavailable:
                failed += 1
            else:
                sent += 1
        self.stdout.write(f"hub_sync: {sent} persons reported, {failed} failed")
