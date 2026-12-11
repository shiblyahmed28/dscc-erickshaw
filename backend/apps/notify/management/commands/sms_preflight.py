"""Check the SMS setup before a live test (X10.7). Sends nothing and never prints the key.

python manage.py sms_preflight

Exits with an error when something would stop a real message from going out.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from ... import preflight


class Command(BaseCommand):
    help = "Check the SMS gateway settings, the connection and the worker. Sends nothing."

    def handle(self, *args: Any, **options: Any) -> None:
        report = preflight.run()
        for name, value in report.lines:
            self.stdout.write(f"{name:<32}{value}")
        self.stdout.write("\nlast 5 outbox rows:")
        for row in report.rows or ["(none)"]:
            self.stdout.write(f"  {row}")
        for warning in report.warnings:
            self.stdout.write(self.style.WARNING(f"warning: {warning}"))
        if report.problems:
            for problem in report.problems:
                self.stderr.write(f"problem: {problem}")
            raise CommandError(f"{len(report.problems)} problem(s): not ready for a live test")
        self.stdout.write(self.style.SUCCESS("\nready for the live checks"))
