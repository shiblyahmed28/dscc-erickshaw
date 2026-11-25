"""Load an area list (Excel/CSV, the Settings → Areas template) from the command line (W0.1).

``import_areas --file docs/geo/derived/areas_draft.xlsx --dry-run`` validates and reports;
without ``--dry-run`` it applies the file as one batch that can be rolled back from Settings →
Geography → Areas. Any error stops the whole import and nothing is applied, unless
``--skip-invalid`` is given: then the valid rows are applied and the rest are listed.
"""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.core.exceptions import BusinessRuleError
from apps.geo import area_services


class Command(BaseCommand):
    help = "import_areas --file areas.xlsx [--dry-run]"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--file", type=Path, required=True)
        parser.add_argument("--dry-run", action="store_true", help="Validate and count only.")
        parser.add_argument(
            "--min-confidence",
            type=float,
            default=None,
            help="Leave out rows of an extracted draft whose confidence column is lower.",
        )
        parser.add_argument(
            "--skip-invalid",
            action="store_true",
            help="Apply the valid rows and report the invalid ones (default: any error stops all).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        path: Path = options["file"]
        if not path.is_file():
            raise CommandError(f"File not found: {path}")
        try:
            report = area_services.import_areas(
                actor=None,
                file_name=path.name,
                content=path.read_bytes(),
                dry_run=options["dry_run"],
                skip_errors=options["skip_invalid"],
                min_confidence=options["min_confidence"],
            )
        except BusinessRuleError as exc:
            data = exc.data or {}
            self._print_errors(data.get("report", {}).get("errors", []))
            raise CommandError(exc.message_en) from exc
        mode = "dry run" if options["dry_run"] else "applied"
        self.stdout.write(
            f"import_areas ({mode}): rows={report.rows} create={report.create} "
            f"update={report.update} errors={len(report.errors)} "
            f"low_confidence_left_out={report.low_confidence}"
        )
        self._print_errors(report.errors)

    def _print_errors(self, errors: list[dict[str, Any]]) -> None:
        for err in errors[:50]:
            self.stdout.write(f"  skipped/error: {err}")
        if len(errors) > 50:
            self.stdout.write(f"  … and {len(errors) - 50} more")
