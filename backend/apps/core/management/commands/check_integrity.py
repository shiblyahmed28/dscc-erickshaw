"""X18 §4.7: ``manage.py check_integrity``. Read-only; fails when anything is broken."""

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.core import integrity


class Command(BaseCommand):
    help = "Check that the data holds together (read-only). Fails when it does not."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--only", action="append", choices=sorted(integrity.CHECKS), help="one check (repeat)"
        )
        parser.add_argument("--limit", type=int, default=20, help="findings shown per check")

    def handle(self, *args: Any, **options: Any) -> None:
        results = integrity.run(options["only"])
        for name, findings in results.items():
            self.stdout.write(f"{name:<20}{len(findings):>6}")
            for line in findings[: options["limit"]]:
                self.stdout.write(f"    {line}")
        total = sum(len(f) for f in results.values())
        if total:
            raise CommandError(f"check_integrity: {total} finding(s)")
        self.stdout.write(self.style.SUCCESS("check_integrity: clean"))
