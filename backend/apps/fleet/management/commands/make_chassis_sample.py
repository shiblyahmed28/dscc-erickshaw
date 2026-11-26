"""Write a sample chassis Excel for two manufacturers (R3.1 manual test): not real data."""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.fleet.chassis_import import TEMPLATE_COLUMNS

MAKERS = (("SMPA", "Sample Motors A"), ("SMPB", "Sample Motors B"))


def sample_rows(per_maker: int = 100) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for code, name in MAKERS:
        for i in range(1, per_maker + 1):
            rows.append(
                [
                    code,
                    name,
                    f"{code}-CH-{i:04d}",
                    f"{code}-MT-{i:04d}",
                    "Sample 3",
                    2026,
                    "Green",
                    4 if i % 3 else 2,
                    "LITHIUM_ION" if i % 2 else "LEAD_ACID",
                    100 if i % 2 else 150,
                    48,
                    "Sample Battery",
                    "2026-09-01",
                    24,
                    1 if i % 2 else 4,
                ]
            )
    return rows


class Command(BaseCommand):
    help = "Write a sample chassis import file (two manufacturers, 100 rows each)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--out", default="chassis_sample.xlsx")
        parser.add_argument("--rows", type=int, default=100, help="rows per manufacturer")

    def handle(self, *args: Any, **options: Any) -> None:
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        if ws is None:
            raise RuntimeError("no active sheet")
        ws.title = "chassis"
        ws.append(list(TEMPLATE_COLUMNS))
        for row in sample_rows(options["rows"]):
            ws.append(row)
        out = Path(options["out"])
        wb.save(out)
        self.stdout.write(f"wrote {out} ({2 * options['rows']} rows)")
