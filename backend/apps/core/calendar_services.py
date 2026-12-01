"""Working-calendar administration (docs/BUSINESS_RULES.md §9, ADR-015, ADR-017).

Only exceptions to the default week (Friday and Saturday off) are stored. Past dates are locked
because deadlines already computed must not shift; a super administrator may change them with a
reason. A setting equal to the default week rule removes the exception instead of storing a
redundant row.
"""

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from . import audit, storage
from .calendar import WEEKEND_DAYS
from .enums import AuditAction, FilePurpose
from .exceptions import BusinessRuleError
from .models import File, WorkingDay
from .permissions import is_super_admin
from .rule_services import require_text

CSV_COLUMNS = ["date", "is_working_day", "note_bn", "note_en"]
MAX_CSV_ROWS = 2000
MAX_CSV_BYTES = 512 * 1024
NOTE_MAX = 200
_TRUE = {"true", "1", "yes", "y"}
_FALSE = {"false", "0", "no", "n"}


def default_is_working(day: date) -> bool:
    return day.weekday() not in WEEKEND_DAYS


def affected_deadlines(day: date) -> list[Any]:
    """Open deadlines a calendar change would move. Always empty: the system does not work this
    out yet (TODO.md, Follow-ups)."""
    return []


def _check_past(actor: Any, day: date, today: date) -> None:
    if day < today and not is_super_admin(actor):
        raise BusinessRuleError.from_code("CALENDAR_PAST_LOCKED")


def _snap(row: WorkingDay | None, day: date) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "date": day.isoformat(),
        "is_working_day": row.is_working_day,
        "note_bn": row.note_bn,
        "note_en": row.note_en,
    }


def _apply(
    *,
    actor: Any,
    day: date,
    is_working_day: bool,
    note_bn: str,
    note_en: str,
    reason: str,
    extra: dict[str, Any] | None = None,
) -> WorkingDay | None:
    """Write one date (inside the caller's transaction): upsert, or remove when it equals the
    default week rule. Returns the row, or ``None`` when no exception remains."""
    row = WorkingDay.objects.select_for_update().filter(pk=day).first()
    before = _snap(row, day)
    result: WorkingDay | None
    if is_working_day == default_is_working(day):
        if row is not None:
            row.delete()
        result = None
    else:
        if row is None:
            row = WorkingDay(date=day)
        row.is_working_day = is_working_day
        row.note_bn, row.note_en = note_bn[:NOTE_MAX], note_en[:NOTE_MAX]
        row.save()
        result = row
    after = _snap(result, day)
    if before != after:
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="core.working_day",
            entity_id=day.isoformat(),
            before=before,
            after={
                **(after or {"removed": True, "date": day.isoformat()}),
                "reason": reason,
                **(extra or {}),
            },
        )
    return result


def set_working_day(
    *,
    actor: Any,
    day: date,
    is_working_day: bool,
    reason: str,
    note_bn: str = "",
    note_en: str = "",
) -> WorkingDay | None:
    reason = require_text(reason, "REASON_REQUIRED")
    _check_past(actor, day, timezone.localdate())
    with transaction.atomic():
        return _apply(
            actor=actor,
            day=day,
            is_working_day=is_working_day,
            note_bn=note_bn,
            note_en=note_en,
            reason=reason,
        )


def remove_working_day(*, actor: Any, day: date, reason: str) -> None:
    """Back to the default week rule for this date."""
    set_working_day(actor=actor, day=day, is_working_day=default_is_working(day), reason=reason)


# ------------------------------------------------------------------ CSV import


@dataclass
class ImportRow:
    line: int
    raw_date: str
    day: date | None = None
    is_working_day: bool | None = None
    note_bn: str = ""
    note_en: str = ""
    errors: list[str] = field(default_factory=list)
    action: str = ""  # create | update | remove | unchanged

    def as_dict(self) -> dict[str, Any]:
        return {
            "line": self.line,
            "date": self.day.isoformat() if self.day else self.raw_date,
            "is_working_day": self.is_working_day,
            "note_bn": self.note_bn,
            "note_en": self.note_en,
            "status": "error" if self.errors else "ok",
            "action": self.action,
            "errors": self.errors,
        }


@dataclass
class ImportReport:
    rows: list[ImportRow]
    committed: bool = False

    @property
    def error_count(self) -> int:
        return sum(1 for r in self.rows if r.errors)

    def as_dict(self) -> dict[str, Any]:
        counts: dict[str, int] = {"create": 0, "update": 0, "remove": 0, "unchanged": 0}
        for r in self.rows:
            if not r.errors and r.action in counts:
                counts[r.action] += 1
        return {
            "rows": [r.as_dict() for r in self.rows],
            "errors": self.error_count,
            "counts": counts,
            "committed": self.committed,
        }


def _parse_bool(text: str) -> bool | None:
    value = text.strip().lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    return None


def _read_csv(file: File) -> list[dict[str, str]]:
    if file.purpose != FilePurpose.IMPORT:
        raise BusinessRuleError.from_code("CSV_INVALID", data={"reason": "not an import file"})
    try:
        text = storage.read_object(file.object_key, max_bytes=MAX_CSV_BYTES).decode("utf-8-sig")
    except (UnicodeDecodeError, OSError) as exc:
        raise BusinessRuleError.from_code(
            "CSV_INVALID", data={"reason": "unreadable file"}
        ) from exc
    reader = csv.DictReader(io.StringIO(text))
    header = reader.fieldnames or []
    if header != CSV_COLUMNS:
        raise BusinessRuleError.from_code(
            "CSV_INVALID",
            data={
                "reason": "columns",
                "expected": CSV_COLUMNS,
                "found": header,
                "unknown": [h for h in header if h not in CSV_COLUMNS],
                "missing": [h for h in CSV_COLUMNS if h not in header],
            },
        )
    rows = [{k: (v or "") for k, v in r.items() if k is not None} for r in reader]
    if len(rows) > MAX_CSV_ROWS:
        raise BusinessRuleError.from_code(
            "CSV_INVALID", data={"reason": "too many rows", "max": MAX_CSV_ROWS}
        )
    return rows


def _validate(rows: list[dict[str, str]], actor: Any, today: date) -> list[ImportRow]:
    existing = {w.date: w for w in WorkingDay.objects.all()}
    seen: dict[date, int] = {}
    out: list[ImportRow] = []
    admin = is_super_admin(actor)
    for index, raw in enumerate(rows, start=2):  # line 1 is the header
        row = ImportRow(
            line=index,
            raw_date=raw["date"].strip(),
            note_bn=raw["note_bn"].strip(),
            note_en=raw["note_en"].strip(),
        )
        try:
            row.day = date.fromisoformat(row.raw_date)
        except ValueError:
            row.errors.append("date_invalid")
        flag = _parse_bool(raw["is_working_day"])
        if flag is None:
            row.errors.append("working_flag_invalid")
        row.is_working_day = flag
        if len(row.note_bn) > NOTE_MAX or len(row.note_en) > NOTE_MAX:
            row.errors.append("note_too_long")
        if row.day is not None:
            if row.day in seen:
                row.errors.append("date_duplicate")
            seen[row.day] = index
            if row.day < today and not admin:
                row.errors.append("date_past")
        if not row.errors and row.day is not None and flag is not None:
            current = existing.get(row.day)
            if flag == default_is_working(row.day):
                row.action = "remove" if current else "unchanged"
            elif current is None:
                row.action = "create"
            elif (current.is_working_day, current.note_bn, current.note_en) == (
                flag,
                row.note_bn,
                row.note_en,
            ):
                row.action = "unchanged"
            else:
                row.action = "update"
        out.append(row)
    return out


def import_calendar_csv(
    *, actor: Any, file_id: Any, commit: bool, reason: str = ""
) -> ImportReport:
    """Validate a CSV (``date,is_working_day,note_bn,note_en``) and, with ``commit``, apply it.

    The report lists every line with its action or errors. Committing is all-or-nothing and is
    refused while any line has an error.
    """
    file = File.objects.filter(pk=file_id).first()
    if file is None:
        raise BusinessRuleError.from_code("CSV_INVALID", data={"reason": "file not found"})
    today = timezone.localdate()
    report = ImportReport(rows=_validate(_read_csv(file), actor, today))
    if not commit:
        return report
    reason = require_text(reason, "REASON_REQUIRED")
    if report.error_count:
        raise BusinessRuleError.from_code("CSV_INVALID", data=report.as_dict())
    extra = {"import_file_id": str(file.pk), "import_sha256": file.sha256}
    with transaction.atomic():
        for row in report.rows:
            if (
                row.action in {"create", "update", "remove"}
                and row.day is not None
                and row.is_working_day is not None
            ):
                _apply(
                    actor=actor,
                    day=row.day,
                    is_working_day=row.is_working_day,
                    note_bn=row.note_bn,
                    note_en=row.note_en,
                    reason=reason,
                    extra=extra,
                )
    report.committed = True
    return report
