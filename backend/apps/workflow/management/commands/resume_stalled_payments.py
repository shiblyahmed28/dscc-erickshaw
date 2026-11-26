"""Retry payment stages that did not move on after their invoice was paid (W5 audit)."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.workflow import engine


class Command(BaseCommand):
    help = "Finish open payment steps whose invoice is paid (the paid hook failed once)."

    def handle(self, *args: Any, **options: Any) -> None:
        result = engine.resume_stalled_payments()
        self.stdout.write(f"resumed {result['resumed']}, still failing {result['failed']}")
