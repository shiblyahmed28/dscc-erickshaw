"""Write docs/geo/derived/preview.html: wards over OSM tiles, for the R1.1 manual check."""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand

from apps.geo import preview


class Command(BaseCommand):
    help = "export_geo_preview [--out docs/geo/derived/preview.html]"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--out", type=Path, default=Path("docs/geo/derived/preview.html"))

    def handle(self, *args: Any, **options: Any) -> None:
        out: Path = options["out"]
        out.parent.mkdir(parents=True, exist_ok=True)
        html = preview.build_html()
        out.write_text(html, encoding="utf-8")
        self.stdout.write(f"export_geo_preview: {len(html) // 1024} KB → {out}")
