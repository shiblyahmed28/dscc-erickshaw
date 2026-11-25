"""``make mock-statement CHANNEL=bkash DATE=2026-11-26``: a mock channel statement (CSV) made from
our own payments, with two deliberate exceptions, to try reconciliation (development only)."""

from datetime import date
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.finance.reconciliation import mock_statement


class Command(BaseCommand):
    help = "Print a mock statement CSV for a channel and a day (two deliberate exceptions)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--channel", required=True, help="bkash, ekpay, janata, …")
        parser.add_argument("--date", required=True, help="YYYY-MM-DD")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            day = date.fromisoformat(options["date"])
        except ValueError as exc:
            raise CommandError("--date must be YYYY-MM-DD") from exc
        self.stdout.write(mock_statement(str(options["channel"]).upper(), day), ending="")
