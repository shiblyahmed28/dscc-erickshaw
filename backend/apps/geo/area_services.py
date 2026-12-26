"""Area (mahalla) write paths and selectors (R1.2). Every change is audited.

Areas hang under wards; their colour zone is the ward's default unless overridden (R-D3). Nothing
is ever deleted: a removed area is deactivated and stays for history (AGENTS.md §5.6).
"""

import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core import audit, row_problems
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError

from . import area_text
from .enums import AreaSource, ImportBatchStatus, UnlistedStatus
from .models import WARD_COUNT, Area, AreaImportBatch, OpZone, UnlistedArea, Ward

AREA_FIELDS = (
    "ward_id",
    "name_en",
    "name_bn",
    "aliases",
    "op_zone_override_id",
    "source",
    "is_active",
)
SEARCH_LIMIT = 20
LIST_LIMIT = 2000  # the whole city's list in an address form
TEMPLATE_COLUMNS = ("ward_no", "name_en", "name_bn", "colour_zone", "aliases")


def _audit(actor: Any, area: Area, before: dict[str, Any] | None, action: str = "UPDATE") -> None:
    audit.record(
        actor=actor,
        action=AuditAction(action),
        entity="geo.area",
        entity_id=area.pk,
        before=before,
        after=audit.snapshot(area, AREA_FIELDS),
    )


def _snap(area: Area) -> dict[str, Any]:
    return audit.snapshot(area, AREA_FIELDS)


def _search_text(area: Area) -> str:
    parts = [area.name_en, area.name_bn, *area.aliases]
    return " ".join(p for p in (area_text.normalise(x) for x in parts) if p)


def _save(area: Area) -> None:
    area.search_text = _search_text(area)
    try:
        with transaction.atomic():
            area.save()
    except IntegrityError as exc:
        raise ConflictError.from_code("AREA_EXISTS") from exc


# ------------------------------------------------------------------ selectors


def areas_qs() -> QuerySet[Area]:
    """Areas with their effective colour zone (override, else the ward's default)."""
    return Area.objects.select_related("ward", "ward__op_zone", "op_zone_override").annotate(
        effective_op_zone_id=Coalesce("op_zone_override_id", "ward__op_zone_id"),
        effective_op_zone_code=Coalesce("op_zone_override__code", "ward__op_zone__code"),
    )


def search_areas(
    q: str,
    *,
    base: QuerySet[Area] | None = None,
    ward: Any = None,
    zone: Any = None,
    limit: int = SEARCH_LIMIT,
    include_inactive: bool = False,
) -> list[Area]:
    """Top matches for a typed query in English, Bangla or an alias; Bangla digits and spaces
    do not matter. Ranking: exact name, name starts with, word starts with, contains."""
    qs = base if base is not None else areas_qs()
    if not include_inactive:
        qs = qs.filter(is_active=True)
    if ward:
        qs = qs.filter(ward_id=ward)
    if zone:
        qs = qs.filter(
            Q(op_zone_override_id=zone) | Q(op_zone_override__isnull=True, ward__op_zone_id=zone)
        )
    key = area_text.normalise(q)
    if not key:
        return list(qs.order_by("ward__number", "name_en")[:limit])
    pool = list(qs.filter(search_text__contains=key)[: limit * 15])

    def rank(area: Area) -> tuple[int, int, str]:
        names = [area_text.normalise(n) for n in (area.name_en, area.name_bn, *area.aliases) if n]
        if key in names:
            tier = 0
        elif any(n.startswith(key) for n in names):
            tier = 1
        else:
            tier = 2
        shortest = min((len(n) for n in names if key in n), default=999)
        return (tier, shortest, area.name_en or area.name_bn)

    return sorted(pool, key=rank)[:limit]


# ------------------------------------------------------------------ single area


def _zone(zone_id: Any) -> OpZone | None:
    if zone_id is None:
        return None
    zone = OpZone.objects.filter(pk=str(zone_id), is_active=True).first()
    if zone is None:
        raise BusinessRuleError.from_code("ZONE_NOT_FOUND")
    return zone


def _clean_aliases(values: Iterable[str]) -> list[str]:
    out: list[str] = []
    for v in values:
        v = area_text.clean(str(v))
        if v and v not in out:
            out.append(v)
    return out


def save_area(*, actor: Any, instance: Area | None, data: dict[str, Any]) -> Area:
    """Create or update one area: names, aliases, colour-zone override, active flag.
    ``ward_id`` is set at creation only (an area does not move between wards)."""
    allowed = {"ward_id", "name_en", "name_bn", "aliases", "op_zone_override_id", "is_active"}
    if set(data) - allowed:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    with transaction.atomic():
        if instance is None:
            ward = Ward.objects.filter(pk=str(data.get("ward_id"))).first()
            if ward is None:
                raise BusinessRuleError.from_code("WARD_UNKNOWN")
            area = Area(ward=ward, source=AreaSource.MANUAL)
            before = None
        else:
            if "ward_id" in data and str(data["ward_id"]) != str(instance.ward_id):
                raise BusinessRuleError("VALIDATION", "ওয়ার্ড বদলানো যায় না।", "A ward cannot change.")
            area = Area.objects.select_for_update().get(pk=instance.pk)
            before = _snap(area)
        for key in ("name_en", "name_bn"):
            if key in data:
                setattr(area, key, area_text.clean(data[key] or ""))
        if "aliases" in data:
            area.aliases = _clean_aliases(data["aliases"] or [])
        if "op_zone_override_id" in data:
            zone = _zone(data["op_zone_override_id"])
            area.op_zone_override = zone
            if zone is not None and zone.pk == area.ward.op_zone_id:
                area.op_zone_override = None  # same as the default: no override
        if "is_active" in data:
            area.is_active = bool(data["is_active"])
        if not area.name_en and not area.name_bn:
            raise BusinessRuleError.from_code("AREA_NAME_REQUIRED")
        area.stamp(actor)
        creating = instance is None
        _save(area)
        _audit(actor, area, before, "CREATE" if creating else "UPDATE")
    return area


# ------------------------------------------------------------------ the per-ward text box


@dataclass
class TextPlan:
    """What saving the text box would do (shown to the person before applying)."""

    added: list[dict[str, str]] = field(default_factory=list)
    renamed: list[dict[str, str]] = field(default_factory=list)
    reactivated: list[dict[str, str]] = field(default_factory=list)
    deactivated: list[dict[str, str]] = field(default_factory=list)
    unchanged: int = 0
    duplicate_lines: list[int] = field(default_factory=list)
    invalid_lines: list[int] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _plan(ward: Ward, text: str) -> tuple[TextPlan, area_text.Diff, dict[str, Area]]:
    parsed = area_text.parse_text(text)
    areas = {str(a.pk): a for a in Area.objects.filter(ward=ward)}
    existing = [(str(a.pk), a.name_en, a.name_bn, a.is_active) for a in areas.values()]
    diff = area_text.diff_lines(existing, parsed.lines)

    def show(area: Area) -> dict[str, str]:
        return {"name_en": area.name_en, "name_bn": area.name_bn}

    plan = TextPlan(
        added=[{"name_en": line.name_en, "name_bn": line.name_bn} for line in diff.added],
        renamed=[
            {
                "from_en": areas[i].name_en,
                "from_bn": areas[i].name_bn,
                "name_en": line.name_en or areas[i].name_en,
                "name_bn": line.name_bn or areas[i].name_bn,
            }
            for i, line in diff.renamed
        ],
        reactivated=[show(areas[i]) for i, _ in diff.reactivated],
        deactivated=[show(areas[i]) for i in diff.deactivated],
        unchanged=diff.unchanged,
        duplicate_lines=parsed.duplicates,
        invalid_lines=parsed.invalid,
    )
    return plan, diff, areas


def preview_ward_text(*, ward: Ward, text: str) -> TextPlan:
    return _plan(ward, text)[0]


def apply_ward_text(*, actor: Any, ward: Ward, text: str) -> TextPlan:
    """Make the ward's active areas equal the typed list (added / renamed / re-activated /
    deactivated), in one transaction with one audit row per area."""
    with transaction.atomic():
        ward = Ward.objects.select_for_update().get(pk=ward.pk)
        plan, diff, areas = _plan(ward, text)
        for line in diff.added:
            area = Area(
                ward=ward, name_en=line.name_en, name_bn=line.name_bn, source=AreaSource.MANUAL
            )
            area.stamp(actor)
            _save(area)
            _audit(actor, area, None, "CREATE")
        for area_id, line in [*diff.renamed, *diff.reactivated]:
            area = areas[area_id]
            before = _snap(area)
            area.name_en = line.name_en or area.name_en
            area.name_bn = line.name_bn or area.name_bn
            area.is_active = True
            area.stamp(actor)
            _save(area)
            _audit(actor, area, before)
        for area_id in diff.deactivated:
            area = areas[area_id]
            before = _snap(area)
            area.is_active = False
            area.stamp(actor)
            _save(area)
            _audit(actor, area, before)
    return plan


def ward_text(ward: Ward) -> str:
    """The text box content for a ward: its active areas, one per line."""
    rows = Area.objects.filter(ward=ward, is_active=True).order_by("name_en", "name_bn")
    return "\n".join(f"{a.name_en} | {a.name_bn}" if a.name_bn else a.name_en for a in rows)


# ------------------------------------------------------------------ import (Excel / CSV)


@dataclass
class ImportReport:
    rows: int = 0
    create: int = 0
    update: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)
    batch_id: str | None = None
    low_confidence: int = 0  # rows left out by ``min_confidence`` (kept in the file for review)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def read_rows(file_name: str, content: bytes) -> list[dict[str, str]]:
    """Rows of an .xlsx or .csv file as dicts keyed by the template headers (lower-cased)."""
    try:
        if file_name.lower().endswith(".csv"):
            text = content.decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            raw = [dict(r) for r in reader]
        else:
            from openpyxl import load_workbook

            ws = load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0]
            it = ws.iter_rows(values_only=True)
            head = [str(h or "").strip().lower() for h in next(it)]
            raw = [dict(zip(head, row, strict=False)) for row in it]
    except Exception as exc:  # unreadable or wrong format: one friendly error for every cause
        raise BusinessRuleError.from_code("AREA_FILE_INVALID") from exc
    rows = []
    for r in raw:
        row = {
            str(k or "").strip().lower(): ("" if v is None else str(v).strip())
            for k, v in r.items()
        }
        if any(row.values()):
            rows.append(row)
    return rows


def _zone_lookup() -> dict[str, OpZone]:
    out: dict[str, OpZone] = {}
    for z in OpZone.objects.filter(is_active=True):
        keys = [z.code, z.colour_name_en, z.colour_name_bn, z.name_en, z.name_bn, z.area_code_en]
        keys += [z.area_code_bn, str(z.zone_number or "")]
        for k in keys:
            if k:
                out[area_text.normalise(k)] = z
    return out


@dataclass
class _Row:
    number: int
    ward: Ward
    name_en: str
    name_bn: str
    zone: OpZone | None
    aliases: list[str]


def _validate(rows: list[dict[str, str]]) -> tuple[list[_Row], list[dict[str, Any]]]:
    wards = {w.number: w for w in Ward.objects.all()}
    zones = _zone_lookup()
    good: list[_Row] = []
    errors: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()
    for i, row in enumerate(rows, start=2):  # row 1 is the header
        problems: list[str] = []
        try:
            number = int(float(area_text.normalise(row.get("ward_no", "")) or "x"))
        except ValueError:
            number = -1
        if not 1 <= number <= WARD_COUNT or number not in wards:
            problems.append(f"ward_no must be a ward number from 1 to {WARD_COUNT}")
        name_en = area_text.clean(row.get("name_en", ""))
        name_bn = area_text.clean(row.get("name_bn", ""))
        if not name_en and not name_bn:
            problems.append("name_en or name_bn is required")
        zone = None
        zone_text = row.get("colour_zone", "").strip()
        if zone_text:
            zone = zones.get(area_text.normalise(zone_text))
            if zone is None:
                problems.append(f"unknown colour_zone '{zone_text}'")
        key = (number, area_text.normalise(name_en) or "bn:" + area_text.normalise(name_bn))
        if not problems and key in seen:
            problems.append("repeated in the file")
        seen.add(key)
        if problems:
            errors.append(row_problems.row_error(i, problems))
            continue
        aliases = _clean_aliases(row.get("aliases", "").split(";"))
        good.append(_Row(i, wards[number], name_en, name_bn, zone, aliases))
    return good, errors


def _find_existing(ward_id: Any, name_en: str, name_bn: str) -> Area | None:
    if name_en:
        return Area.objects.filter(ward_id=ward_id, name_en__iexact=name_en).first()
    return Area.objects.filter(ward_id=ward_id, name_en="", name_bn=name_bn).first()


def import_areas(
    *,
    actor: Any,
    file_name: str,
    content: bytes,
    dry_run: bool,
    source: str = AreaSource.IMPORT,
    skip_errors: bool = False,
    min_confidence: float | None = None,
) -> ImportReport:
    """Validate an Excel/CSV file and (unless ``dry_run``) apply it as one batch that can be
    rolled back. Any error stops the whole import: nothing is applied (the report lists them).
    ``skip_errors`` (command line only, W0.1) applies the valid rows and leaves the others
    in the report. ``min_confidence`` (command line only) leaves out the rows of an extracted draft
    whose ``confidence`` column is lower (the map reader's own certainty): they stay in the file."""
    rows = read_rows(file_name, content)
    low = 0
    if min_confidence is not None:
        kept = []
        for raw in rows:
            try:
                sure = float(raw.get("confidence") or 1)
            except ValueError:
                sure = 1.0
            if sure < min_confidence:
                low += 1
            else:
                kept.append(raw)
        rows = kept
    good, errors = _validate(rows)
    report = ImportReport(rows=len(rows), errors=errors, low_confidence=low)
    plan = [(r, _find_existing(r.ward.pk, r.name_en, r.name_bn)) for r in good]
    report.create = sum(1 for _, a in plan if a is None)
    report.update = len(plan) - report.create
    if dry_run or (errors and not skip_errors):
        if errors and not dry_run:
            raise BusinessRuleError.from_code(
                "AREA_IMPORT_ERRORS", data={"report": report.as_dict()}
            )
        return report
    with transaction.atomic():
        batch = AreaImportBatch(file_name=file_name[:200], rows=len(rows))
        batch.stamp(actor)
        batch.save()
        created: list[str] = []
        updated: dict[str, dict[str, Any]] = {}
        for r, existing in plan:
            if existing is None:
                area = Area(
                    ward=r.ward,
                    name_en=r.name_en,
                    name_bn=r.name_bn,
                    aliases=r.aliases,
                    op_zone_override=_override(r.zone, r.ward),
                    source=source,
                    import_batch=batch,
                )
                area.stamp(actor)
                _save(area)
                created.append(str(area.pk))
                _audit(actor, area, None, "CREATE")
                continue
            before = _snap(existing)
            updated[str(existing.pk)] = {**before, "import_batch_id": str(existing.import_batch_id)}
            if r.name_bn:
                existing.name_bn = r.name_bn
            if r.name_en and not existing.name_en:
                existing.name_en = r.name_en
            if r.aliases:
                existing.aliases = _clean_aliases([*existing.aliases, *r.aliases])
            if r.zone is not None:
                existing.op_zone_override = _override(r.zone, r.ward)
            existing.is_active = True
            existing.import_batch = batch
            existing.stamp(actor)
            _save(existing)
            _audit(actor, existing, before)
        batch.created_count, batch.updated_count = len(created), len(updated)
        batch.changes = {"created": created, "updated": updated}
        batch.save()
        audit.record(
            actor=actor,
            action=AuditAction.IMPORT,
            entity="geo.area_batch",
            entity_id=batch.pk,
            after={"file": batch.file_name, "created": len(created), "updated": len(updated)},
        )
        report.batch_id = str(batch.pk)
    return report


def seed_areas(*, file_name: str, content: bytes) -> ImportReport | None:
    """Load an official list once per file (None: loaded before, so a name an administrator changed
    or switched off since stays that way). An area the ward already has, in either language, is
    left as it is; only the missing ones are created, as a batch that can be rolled back."""
    if AreaImportBatch.objects.filter(file_name=file_name).exists():
        return None
    known: dict[int, set[str]] = {}
    for number, *names in Area.objects.values_list("ward__number", "name_en", "name_bn"):
        known.setdefault(number, set()).update(area_text.normalise(n) for n in names if n)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["ward_no", "name_en", "name_bn"])
    for row in read_rows(file_name, content):
        keys = {area_text.normalise(row["name_en"]), area_text.normalise(row["name_bn"])}
        if not keys & known.get(int(row["ward_no"]), set()):
            writer.writerow([row["ward_no"], row["name_en"], row["name_bn"]])
    return import_areas(
        actor=None, file_name=file_name, content=out.getvalue().encode(), dry_run=False
    )


def _override(zone: OpZone | None, ward: Ward) -> OpZone | None:
    return None if zone is None or zone.pk == ward.op_zone_id else zone


def rollback_batch(*, actor: Any, batch_id: Any) -> AreaImportBatch:
    """Undo an applied import: areas it created are deactivated, areas it updated get their
    earlier values back. History stays (nothing is deleted)."""
    with transaction.atomic():
        batch = AreaImportBatch.objects.select_for_update().filter(pk=batch_id).first()
        if batch is None:
            raise BusinessRuleError.from_code("AREA_BATCH_NOT_FOUND")
        if batch.status == ImportBatchStatus.ROLLED_BACK:
            raise ConflictError.from_code("AREA_BATCH_DONE")
        for area_id in batch.changes.get("created", []):
            area = Area.objects.select_for_update().get(pk=area_id)
            before = _snap(area)
            area.is_active = False
            area.stamp(actor)
            _save(area)
            _audit(actor, area, before)
        for area_id, old in batch.changes.get("updated", {}).items():
            area = Area.objects.select_for_update().get(pk=area_id)
            before = _snap(area)
            area.name_en, area.name_bn = old["name_en"], old["name_bn"]
            area.aliases = old["aliases"]
            area.op_zone_override_id = old["op_zone_override_id"]
            area.is_active = old["is_active"]
            area.import_batch_id = (
                None if old["import_batch_id"] == "None" else old["import_batch_id"]
            )
            area.stamp(actor)
            _save(area)
            _audit(actor, area, before)
        batch.status = ImportBatchStatus.ROLLED_BACK
        batch.rolled_back_at = timezone.now()
        batch.stamp(actor)
        batch.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="geo.area_batch",
            entity_id=batch.pk,
            after={"status": "ROLLED_BACK"},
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
    ws.title = "areas"
    ws.append(list(TEMPLATE_COLUMNS))
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.append([15, "Dhanmondi", "ধানমন্ডি", "", "Dhanmondi R/A; Dhanmondi Residential Area"])
    help_ = wb.create_sheet("instructions")
    for line in (
        "One area per row. Save as .xlsx or .csv (UTF-8).",
        "ward_no: 1 to 75. name_en or name_bn: at least one. Names are unique inside a ward.",
        "colour_zone (optional): Z1..Z4, a colour name (Purple, Green, Blue, Orange) "
        "or a zone number. Leave empty to use the ward's colour zone.",
        "aliases (optional): other spellings separated by ;",
        "An area that already exists in the ward is updated (Bangla name, aliases, zone), "
        "not repeated.",
        "Use the dry run first: nothing is saved until you apply. "
        "An applied import can be rolled back.",
    ):
        help_.append([line])
    help_.column_dimensions["A"].width = 110
    for col, width in zip("ABCDE", (9, 32, 32, 14, 48), strict=True):
        ws.column_dimensions[col].width = width
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------------ unlisted ("Other") areas


def report_unlisted(
    *, actor: Any, ward: Ward | None, text: str, source_ref: str = ""
) -> UnlistedArea:
    """Called by address forms (R1.3) when someone types an area under "Other"."""
    text = area_text.clean(text)
    if not text:
        raise BusinessRuleError.from_code("AREA_NAME_REQUIRED")
    existing = UnlistedArea.objects.filter(
        ward=ward, text__iexact=text, status=UnlistedStatus.PENDING
    ).first()
    if existing:
        return existing
    item = UnlistedArea(ward=ward, text=text[:150], source_ref=source_ref[:80])
    item.stamp(actor)
    item.save()
    return item


def _unlisted_pending(pk: Any) -> UnlistedArea:
    item = UnlistedArea.objects.select_for_update().filter(pk=pk).first()
    if item is None:
        raise BusinessRuleError.from_code("UNLISTED_NOT_FOUND")
    if item.status != UnlistedStatus.PENDING:
        raise ConflictError.from_code("UNLISTED_RESOLVED")
    return item


def add_unlisted_to_ward(
    *, actor: Any, unlisted_id: Any, ward_id: Any, name_en: str, name_bn: str = ""
) -> Area:
    """One click: turn an "Other" text into a real area of a ward (source OFFICER_ADDED)."""
    with transaction.atomic():
        item = _unlisted_pending(unlisted_id)
        ward = Ward.objects.filter(pk=ward_id).first()
        if ward is None:
            raise BusinessRuleError.from_code("WARD_UNKNOWN")
        existing = _find_existing(ward.pk, area_text.clean(name_en), area_text.clean(name_bn))
        if existing is not None:
            area = existing
            if not area.is_active:
                before = _snap(area)
                area.is_active = True
                area.stamp(actor)
                _save(area)
                _audit(actor, area, before)
        else:
            area = Area(
                ward=ward,
                name_en=area_text.clean(name_en),
                name_bn=area_text.clean(name_bn),
                source=AreaSource.OFFICER_ADDED,
            )
            if not area.name_en and not area.name_bn:
                raise BusinessRuleError.from_code("AREA_NAME_REQUIRED")
            area.stamp(actor)
            _save(area)
            _audit(actor, area, None, "CREATE")
        item.status, item.area, item.resolved_at = UnlistedStatus.ADDED, area, timezone.now()
        item.stamp(actor)
        item.save()
    return area


def dismiss_unlisted(*, actor: Any, unlisted_id: Any) -> UnlistedArea:
    with transaction.atomic():
        item = _unlisted_pending(unlisted_id)
        item.status, item.resolved_at = UnlistedStatus.DISMISSED, timezone.now()
        item.stamp(actor)
        item.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="geo.unlisted_area",
            entity_id=item.pk,
            after={"status": "DISMISSED", "text": item.text},
        )
    return item
