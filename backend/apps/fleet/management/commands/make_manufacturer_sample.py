"""Write a sample chassis list (Excel) and its pictures (ZIP) for one manufacturer, to try the
manufacturer portal import (W4.1). The pictures are small generated images, not real photos."""

import io
import zipfile
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.fleet.models import ApprovedModel, Manufacturer
from apps.fleet.submissions import TEMPLATE_COLUMNS

VIEWS = ("front", "back", "left", "right", "plate")


def _jpeg(n: int, view: str) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (64, 48), (30 + n * 7 % 200, 120, 80 + len(view) * 20)).save(buf, "JPEG")
    return buf.getvalue()


class Command(BaseCommand):
    help = (
        "Write chassis_list.xlsx and chassis_images.zip for a manufacturer (default: 10 chassis)."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--manufacturer", required=True, help="manufacturer code or English name"
        )
        parser.add_argument("--rows", type=int, default=10)
        parser.add_argument("--out", default=".", help="folder for the two files")

    def handle(self, *args: Any, **options: Any) -> None:
        from openpyxl import Workbook

        key = options["manufacturer"]
        maker = (
            Manufacturer.objects.filter(code__iexact=key).first()
            or Manufacturer.objects.filter(name_en__iexact=key).first()
        )
        if maker is None:
            raise CommandError(f"no manufacturer {key!r}")
        models = list(ApprovedModel.objects.filter(manufacturer=maker, status="APPROVED"))
        if not models:
            raise CommandError("the manufacturer has no approved model yet")
        tag = (maker.code or maker.name_en[:4]).upper().replace(" ", "")
        out = Path(options["out"])
        out.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        ws = wb.active
        if ws is None:
            raise RuntimeError("no active sheet")
        ws.title = "chassis"
        ws.append(list(TEMPLATE_COLUMNS))
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for i in range(1, options["rows"] + 1):
                model = models[i % len(models)]
                no = f"{tag}-CH-{i:04d}"
                row = dict(
                    chassis_no=no, motor_no=f"{tag}-MT-{i:04d}", model=model.model_name, year=2026,
                    colour="Green", seat_capacity=model.passenger_capacity, body_type="Open",
                    length_mm=2400, width_mm=1200, height_mm=1700, controller_no=f"{tag}-CT-{i}",
                    speed_limiter_kmh=20, horn_db=35, speedometer_fitted="yes",
                    battery_type="LITHIUM_ION", battery_capacity_ah=100, battery_voltage_v=48,
                    battery_brand="Sample Battery", battery_serial=f"{tag}-B-{i:04d}",
                    battery_count=1, battery_weight_kg=24, remarks="sample",
                    speedometer_serial=f"{tag}-S-{i:04d}",
                )  # fmt: skip
                ws.append([row.get(c, "") for c in TEMPLATE_COLUMNS])
                for view in VIEWS:
                    z.writestr(f"{no}_{view}.jpg", _jpeg(i, view))
        wb.save(out / "chassis_list.xlsx")
        (out / "chassis_images.zip").write_bytes(buf.getvalue())
        self.stdout.write(f"wrote {out / 'chassis_list.xlsx'} and {out / 'chassis_images.zip'}")
