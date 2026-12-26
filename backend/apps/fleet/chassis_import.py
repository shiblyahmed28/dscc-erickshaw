"""Excel/CSV import of a manufacturer's chassis list (R3.1): template, dry run, apply as one batch,
rollback while every row of the batch is still AVAILABLE.

Any error stops the whole import: nothing is applied and the report lists every problem by row.
"""

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, row_problems
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import chassis_services
from .enums import BatteryType, ChassisBatchStatus, ChassisStatus
from .models import ChassisImportBatch, ChassisMaster, Manufacturer, Vehicle
from .services import normalise_serial

TEMPLATE_COLUMNS = (
    "manufacturer_code",
    "manufacturer_name",
    "chassis_no",
    "motor_no",
    "model",
    "year",
    "colour",
    "seat_capacity",
    "battery_type",
    "battery_capacity_ah",
    "battery_voltage_v",
    "battery_brand",
    "battery_purchase_date",
    "battery_weight_kg",
    "battery_count",
)
MAX_ROWS = 5000
_BATTERY_TYPES = {
    "lead_acid": BatteryType.LEAD_ACID,
    "leadacid": BatteryType.LEAD_ACID,
    "lithium_ion": BatteryType.LITHIUM_ION,
    "lithiumion": BatteryType.LITHIUM_ION,
    "li_ion": BatteryType.LITHIUM_ION,
    "liion": BatteryType.LITHIUM_ION,
    "lifepo4": BatteryType.LIFEPO4,
    "other": BatteryType.OTHER,
}


@dataclass
class ImportReport:
    rows: int = 0
    create: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)
    new_manufacturers: list[str] = field(default_factory=list)
    batch_id: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


@dataclass
class _Row:
    number: int
    maker: Manufacturer | None
    maker_name: str
    maker_code: str
    chassis_no: str
    motor_no: str
    fields: dict[str, Any]
    battery: dict[str, Any]


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def read_rows(file_name: str, content: bytes) -> list[dict[str, Any]]:
    """Rows of an .xlsx or .csv file as dicts keyed by the (lower-cased) header."""
    try:
        if file_name.lower().endswith(".csv"):
            reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
            raw = [
                {str(k).strip().lower(): v for k, v in r.items() if k is not None} for r in reader
            ]
        else:
            from openpyxl import load_workbook

            ws = load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0]
            it = ws.iter_rows(values_only=True)
            head = [str(h or "").strip().lower() for h in next(it)]
            raw = [dict(zip(head, row, strict=False)) for row in it]
    except Exception as exc:  # unreadable or wrong format: one friendly error for every cause
        raise BusinessRuleError.from_code("CHASSIS_FILE_INVALID") from exc
    rows = [r for r in raw if any(_text(v) for v in r.values())]
    if len(rows) > MAX_ROWS:
        raise BusinessRuleError.from_code("CHASSIS_FILE_INVALID")
    return rows


_LATIN_DIGITS = str.maketrans("".join(chr(0x09E6 + n) for n in range(10)), "0123456789")


def _decimal(value: Any, problems: list[str], label: str) -> Decimal | None:
    text = _text(value)
    if not text:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        problems.append(f"{label}: not a number")
        return None
    if number < 0:
        problems.append(f"{label}: must not be negative")
        return None
    return number


def _date(value: Any, problems: list[str], label: str) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    if not text:
        return None
    try:
        # X18 B-009: a date typed in Bangla digits is the same date (numbers already read so)
        return date.fromisoformat(text[:10].translate(_LATIN_DIGITS))
    except ValueError:
        problems.append(f"{label}: use YYYY-MM-DD")
        return None


def _makers() -> tuple[dict[str, Manufacturer], dict[str, Manufacturer]]:
    by_code: dict[str, Manufacturer] = {}
    by_name: dict[str, Manufacturer] = {}
    for m in Manufacturer.objects.filter(is_active=True):
        if m.code:
            by_code[m.code.upper()] = m
        by_name[m.name_en.strip().lower()] = m
        by_name[m.name_bn.strip().lower()] = m
    return by_code, by_name


def _validate(
    rows: list[dict[str, Any]], *, create_missing: bool
) -> tuple[list[_Row], list[dict[str, Any]], list[str]]:
    by_code, by_name = _makers()
    wanted = {
        "chassis": {normalise_serial(_text(r.get("chassis_no"))) for r in rows} - {""},
        "motor": {normalise_serial(_text(r.get("motor_no"))) for r in rows} - {""},
    }
    taken = {
        "chassis": {
            *ChassisMaster.objects.filter(chassis_no__in=wanted["chassis"]).values_list(
                "chassis_no", flat=True
            ),
            *Vehicle.objects.filter(chassis_no__in=wanted["chassis"]).values_list(
                "chassis_no", flat=True
            ),
        },
        "motor": {
            *ChassisMaster.objects.filter(motor_no__in=wanted["motor"]).values_list(
                "motor_no", flat=True
            ),
            *Vehicle.objects.filter(motor_no__in=wanted["motor"]).values_list(
                "motor_no", flat=True
            ),
        },
    }
    good: list[_Row] = []
    errors: list[dict[str, Any]] = []
    new_makers: dict[str, str] = {}
    seen: dict[tuple[str, str], int] = {}
    this_year = timezone.localdate().year
    for i, row in enumerate(rows, start=2):
        problems: list[str] = []
        code = _text(row.get("manufacturer_code")).upper()
        name = _text(row.get("manufacturer_name"))
        maker = by_code.get(code) if code else None
        if maker is None and name:
            maker = by_name.get(name.lower())
        if maker is None:
            if not (code or name):
                problems.append("manufacturer: give a code or a name")
            elif not create_missing:
                problems.append(f"manufacturer: unknown ({code or name})")
            elif not name:
                problems.append(f"manufacturer {code}: a name is needed to add a new one")
            else:
                new_makers.setdefault(code or name.lower(), name)
        raw = {"chassis": _text(row.get("chassis_no")), "motor": _text(row.get("motor_no"))}
        norm = {k: normalise_serial(v) for k, v in raw.items()}
        for k in ("chassis", "motor"):
            if not norm[k]:
                problems.append(f"{k}_no: required")
            elif len(norm[k]) > 50:
                problems.append(f"{k}_no: too long")
            elif (k, norm[k]) in seen:
                problems.append(f"{k}_no: repeated in the file (row {seen[(k, norm[k])]})")
            else:
                seen[(k, norm[k])] = i
        for k in ("chassis", "motor"):
            if norm[k] in taken[k]:
                problems.append(f"{k}_no: already recorded")
        fields: dict[str, Any] = {
            "model": _text(row.get("model"))[:100],
            "colour": _text(row.get("colour"))[:50],
        }
        year_text = _text(row.get("year"))
        if year_text:
            if year_text.isdigit() and 1990 <= int(year_text) <= this_year + 1:
                fields["manufacture_year"] = int(year_text)
            else:
                problems.append("year: not a valid year")
        seats = _text(row.get("seat_capacity"))
        if seats:
            if seats.isdigit() and int(seats) in (2, 4):
                fields["seat_capacity"] = int(seats)
            else:
                problems.append("seat_capacity: use 2 or 4")
        battery: dict[str, Any] = {}
        type_text = _text(row.get("battery_type"))
        if type_text:
            kind = _BATTERY_TYPES.get(type_text.lower().replace("-", "_").replace(" ", "_"))
            if kind is None:
                problems.append("battery_type: use LEAD_ACID, LITHIUM_ION, LIFEPO4 or OTHER")
            else:
                battery["type"] = kind.value
        for column, key in (
            ("battery_capacity_ah", "capacity_ah"),
            ("battery_voltage_v", "voltage_v"),
            ("battery_weight_kg", "weight_kg"),
        ):
            value = _decimal(row.get(column), problems, column)
            if value is not None:
                battery[key] = value
        if _text(row.get("battery_brand")):
            battery["brand"] = _text(row.get("battery_brand"))[:80]
        purchased = _date(row.get("battery_purchase_date"), problems, "battery_purchase_date")
        if purchased:
            battery["purchase_date"] = purchased
        count = _text(row.get("battery_count"))
        if count:
            if count.isdigit() and int(count) >= 1:
                battery["count"] = int(count)
            else:
                problems.append("battery_count: use a whole number from 1")
        if problems:
            errors.append(row_problems.row_error(i, problems))
            continue
        good.append(_Row(i, maker, name, code, raw["chassis"], raw["motor"], fields, battery))
    return good, errors, sorted(new_makers.values())


def import_chassis(
    *,
    actor: Any,
    file_name: str,
    content: bytes,
    dry_run: bool,
    create_missing: bool = False,
    request: Any = None,
) -> ImportReport:
    rows = read_rows(file_name, content)
    good, errors, new_makers = _validate(rows, create_missing=create_missing)
    report = ImportReport(
        rows=len(rows), create=len(good), errors=errors, new_manufacturers=new_makers
    )
    if dry_run:
        return report
    if errors:
        raise BusinessRuleError.from_code(
            "CHASSIS_IMPORT_ERRORS", data={"report": report.as_dict()}
        )
    with transaction.atomic():
        batch = ChassisImportBatch(file_name=file_name[:200], rows=len(rows))
        batch.stamp(actor)
        batch.save()
        made: dict[str, Manufacturer] = {}
        created_makers: list[str] = []
        for r in good:
            maker = r.maker
            if maker is None:
                key = r.maker_code or r.maker_name.lower()
                maker = made.get(key)
                if maker is None:
                    maker = _create_maker(actor, r, request)
                    made[key] = maker
                    created_makers.append(str(maker.pk))
            chassis_services.create_chassis(
                actor=actor,
                manufacturer_id=maker.pk,
                chassis_no=r.chassis_no,
                motor_no=r.motor_no,
                battery=r.battery,
                import_batch=batch,
                request=request,
                **r.fields,
            )
        batch.created_count = len(good)
        batch.created_makers = created_makers
        batch.save()
        audit.record(
            actor=actor,
            action=AuditAction.IMPORT,
            entity="fleet.chassis_batch",
            entity_id=batch.pk,
            after={"file": batch.file_name, "created": len(good), "manufacturers": created_makers},
            request=request,
        )
        report.batch_id = str(batch.pk)
    return report


def _create_maker(actor: Any, row: _Row, request: Any) -> Manufacturer:
    from . import services

    return services.create_manufacturer(
        actor=actor,
        request=request,
        code=row.maker_code,
        name_bn=row.maker_name,
        name_en=row.maker_name,
        require_licence=False,  # made by a staff import: no licence, no portal until completed
    )


def rollback_batch(*, actor: Any, batch_id: Any, request: Any = None) -> ChassisImportBatch:
    """Undo an applied import. Allowed only while every chassis it added is still AVAILABLE; the
    records go (nothing used them) and manufacturers the import created are switched off."""
    with transaction.atomic():
        batch = ChassisImportBatch.objects.select_for_update().filter(pk=batch_id).first()
        if batch is None:
            raise BusinessRuleError.from_code("CHASSIS_BATCH_NOT_FOUND")
        if batch.status == ChassisBatchStatus.ROLLED_BACK:
            raise BusinessRuleError.from_code("CHASSIS_BATCH_DONE")
        members = ChassisMaster.objects.select_for_update().filter(import_batch=batch)
        if members.exclude(status=ChassisStatus.AVAILABLE).exists():
            raise BusinessRuleError.from_code("CHASSIS_ROLLBACK_BLOCKED")
        removed = members.count()
        for chassis in members:
            chassis_services.delete_chassis(actor=actor, chassis=chassis, request=request)
        for maker in Manufacturer.objects.filter(pk__in=batch.created_makers, chassis__isnull=True):
            maker.is_active = False
            maker.stamp(actor)
            maker.save()
        batch.status = ChassisBatchStatus.ROLLED_BACK
        batch.rolled_back_at = timezone.now()
        batch.stamp(actor)
        batch.save()
        audit.record(
            actor=actor,
            action=AuditAction.CANCEL,
            entity="fleet.chassis_batch",
            entity_id=batch.pk,
            after={"removed": removed},
            request=request,
        )
    return batch


def template_xlsx() -> bytes:
    """The import template: header row, an example row and an instructions sheet."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    if ws is None:  # a new workbook always has an active sheet; keeps the type checker honest
        raise RuntimeError("no active sheet")
    ws.title = "chassis"
    ws.append(list(TEMPLATE_COLUMNS))
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.append(
        [
            "ACME",
            "Acme Motors",
            "CH-0001",
            "MT-0001",
            "Rider 3",
            2026,
            "Green",
            4,
            "LITHIUM_ION",
            100,
            48,
            "Lithium Co",
            "2026-09-01",
            24,
            1,
        ]
    )
    help_ = wb.create_sheet("instructions")
    for line in (
        "One chassis per row. Save as .xlsx or .csv (UTF-8). Do not rename the header row.",
        "manufacturer_code or manufacturer_name: needed. The name may be English or Bangla.",
        "chassis_no and motor_no: needed and never repeated. Spaces, dashes and case are ignored.",
        "year: four digits. seat_capacity: 2 or 4 (needed).",
        "battery_type: LEAD_ACID, LITHIUM_ION, LIFEPO4 or OTHER. "
        "battery_count: batteries in the set.",
        "battery_purchase_date: YYYY-MM-DD.",
        "Use the dry run first: nothing is saved until you apply. "
        "An applied import can be rolled back while all its chassis are still available.",
    ):
        help_.append([line])
    help_.column_dimensions["A"].width = 110
    for col in range(1, len(TEMPLATE_COLUMNS) + 1):
        ws.column_dimensions[ws.cell(row=1, column=col).column_letter].width = 20
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
