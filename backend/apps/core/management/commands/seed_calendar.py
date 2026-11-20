"""Load holidays / special working days for a year into core_working_day. Idempotent."""

import json
from datetime import date
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.core.models import WorkingDay

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "fixtures"
VERIFY_SUFFIX_EN = " [to verify]"
VERIFY_SUFFIX_BN = " [যাচাই করুন]"


class Command(BaseCommand):
    help = (
        "Seed core_working_day exceptions for --year (default file fixtures/holidays_<year>.json)."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--year", type=int, required=True)
        parser.add_argument("--file", type=Path, default=None)

    def handle(self, *args: Any, **options: Any) -> None:
        year: int = options["year"]
        path: Path = options["file"] or FIXTURE_DIR / f"holidays_{year}.json"
        if not path.exists():
            self.stdout.write(
                f"seed_calendar: no holiday file for {year} ({path.name}); nothing loaded"
            )
            return
        try:
            entries = json.loads(path.read_text(encoding="utf-8"))["entries"]
        except (ValueError, KeyError) as exc:
            raise CommandError(f"{path}: not a valid holiday file ({exc})") from exc

        created = updated = 0
        to_verify: list[str] = []
        for entry in entries:
            day = date.fromisoformat(entry["date"])
            if day.year != year:
                raise CommandError(f"{entry['date']} is not in {year}")
            note_bn, note_en = entry.get("note_bn", ""), entry.get("note_en", "")
            if entry.get("verify"):
                note_bn, note_en = note_bn + VERIFY_SUFFIX_BN, note_en + VERIFY_SUFFIX_EN
                to_verify.append(f"{entry['date']} {entry.get('note_en', '')}")
            wanted = {
                "is_working_day": bool(entry.get("is_working_day", False)),
                "note_bn": note_bn,
                "note_en": note_en,
            }
            row, was_created = WorkingDay.objects.get_or_create(date=day, defaults=wanted)
            if was_created:
                created += 1
            elif any(getattr(row, k) != v for k, v in wanted.items()):
                for k, v in wanted.items():
                    setattr(row, k, v)
                row.save()
                updated += 1
        self.stdout.write(f"seed_calendar {year}: {created} created, {updated} updated")
        if to_verify:
            self.stdout.write("Needs human verification against the official notification:")
            for line in to_verify:
                self.stdout.write(f"  - {line}")
