"""Excel/CSV import of synthetic NID records. All or nothing: any problem stops the whole file."""

import csv
import io
from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.db import transaction

from .matching import normalise_nid
from .models import NidRecord

COLUMNS = (
    "nid", "name_bn", "name_en", "father_name_bn", "father_name_en", "mother_name_bn",
    "mother_name_en", "date_of_birth", "gender", "present_address", "permanent_address", "status",
)  # fmt: skip


class ImportProblem(Exception):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def read_rows(name: str, content: bytes) -> list[dict]:
    try:
        if name.lower().endswith(".csv"):
            reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
            raw = [{(k or "").strip().lower(): v for k, v in r.items()} for r in reader]
        else:
            from openpyxl import load_workbook

            ws = load_workbook(
                io.BytesIO(content), read_only=True, data_only=True
            ).worksheets[0]
            it = ws.iter_rows(values_only=True)
            head = [str(h or "").strip().lower() for h in next(it)]
            raw = [dict(zip(head, row, strict=False)) for row in it]
    except Exception as exc:
        raise ImportProblem(
            ["The file could not be read (use .xlsx or UTF-8 .csv)."]
        ) from exc
    return [r for r in raw if any(str(v or "").strip() for v in r.values())]


def _text(value: object) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value if value is not None else "").strip()


def import_records(name: str, content: bytes) -> int:
    rows = read_rows(name, content)
    problems: list[str] = []
    records: list[NidRecord] = []
    for line, row in enumerate(rows, start=2):
        data = {c: _text(row.get(c)) for c in COLUMNS}
        data["nid"] = normalise_nid(data["nid"])
        dob = row.get("date_of_birth")
        try:
            data["date_of_birth"] = (
                dob.date() if isinstance(dob, datetime) else dob
                if isinstance(dob, date) else date.fromisoformat(_text(dob)[:10])
            )  # fmt: skip
        except ValueError:
            problems.append(f"row {line}: date_of_birth must be YYYY-MM-DD")
            continue
        data["gender"] = (data["gender"] or "MALE").upper()
        data["status"] = (data["status"] or "ACTIVE").upper()
        record = NidRecord.objects.filter(nid=data["nid"]).first() or NidRecord()
        for key, value in data.items():
            setattr(record, key, value)
        try:
            record.full_clean(
                exclude=["nid"]
            )  # nid has its own check below (and a unique rule)
            from .models import validate_nid

            validate_nid(data["nid"])
        except ValidationError as exc:
            problems.append(f"row {line}: {'; '.join(exc.messages)}")
            continue
        records.append(record)
    if problems:
        raise ImportProblem(problems[:50])
    with transaction.atomic():
        for record in records:
            record.save()
    return len(records)


def template_xlsx() -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "records"
    ws.append(list(COLUMNS))
    ws.append(
        ["9990000000001", "রহিম উদ্দিন", "Rahim Uddin", "করিম উদ্দিন", "Karim Uddin", "রহিমা বেগম",
         "Rahima Begum", "1985-03-12", "MALE", "ঢাকা", "কুমিল্লা", "ACTIVE"]
    )  # fmt: skip
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
