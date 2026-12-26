"""Reports services: refreshing the KPI materialised view and generating exports (W11.1)."""

import csv
import io
import logging
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import connection, transaction
from django.template.loader import render_to_string
from django.utils import timezone
from openpyxl import Workbook
from weasyprint import HTML  # type: ignore[import-untyped]

from apps.core import audit, events, files, settings_store, storage
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits
from apps.core.models import File
from apps.iam.models import User

from . import datasets, values
from . import filters as report_filters
from . import labels as report_labels
from .enums import ExportFormat, ExportStatus
from .models import ReportDefinition, ReportExport
from .tasks import generate_export_task

logger = logging.getLogger(__name__)


def export_kept_for() -> timedelta:
    """How long a finished export can be fetched (each download link itself lasts 5 minutes)."""
    return timedelta(hours=int(settings_store.get_value("EXPORT_KEPT_HOURS")))


def refresh_kpi_daily() -> None:
    """``REFRESH MATERIALIZED VIEW CONCURRENTLY`` (readers keep working; needs the unique index).
    Falls back to a plain refresh on a view that was never populated."""
    with connection.cursor() as cur:
        try:
            cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY rpt_kpi_daily")
        except Exception:  # not populated yet: CONCURRENTLY is refused, a plain refresh works
            logger.warning("concurrent refresh failed, refreshing without CONCURRENTLY")
            cur.execute("REFRESH MATERIALIZED VIEW rpt_kpi_daily")


# ------------------------------------------------------------------ export builders


def _cell(value: Any) -> Any:
    """A spreadsheet must show typed text, never run it: text that starts like a formula gets a
    leading apostrophe. Values a sheet cannot hold (ids) become text."""
    if isinstance(value, str):
        return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
    if isinstance(value, UUID):
        return str(value)
    return value


def _header_row(columns: tuple[str, ...], headings: list[tuple[str, str]] | None) -> list[str]:
    """The first row of an XLSX or CSV: the Bangla heading of each column (English when a column
    has no Bangla one), not the column's id. XR-4: only the PDF used the headings before."""
    if not headings or len(headings) != len(columns):
        return list(columns)
    return [bn or en or cid for (bn, en), cid in zip(headings, columns, strict=True)]


def _build_xlsx(
    columns: tuple[str, ...],
    rows: list[dict[str, Any]],
    headings: list[tuple[str, str]] | None = None,
) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append(_header_row(columns, headings))
    for row in rows:
        ws.append([_cell(row.get(cid)) for cid in columns])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _build_csv(
    columns: tuple[str, ...],
    rows: list[dict[str, Any]],
    headings: list[tuple[str, str]] | None = None,
) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_header_row(columns, headings))
    for row in rows:
        writer.writerow([_cell(row.get(cid)) for cid in columns])
    return buf.getvalue().encode("utf-8-sig")  # a BOM so Excel reads the Bangla (X1.5)


PORTRAIT_COLUMNS = 9  # what an upright A4 page holds at the export's text size


def _build_pdf(
    title_bn: str,
    title_en: str,
    headings: list[tuple[str, str]],
    columns: tuple[str, ...],
    rows: list[dict[str, Any]],
) -> bytes:
    html = render_to_string(
        "pdf/report_export.html",
        {
            "font_dir": settings.BASE_DIR / "static" / "fonts",
            "title_bn": title_bn,
            "title_en": title_en,
            "generated_on": bn_digits(timezone.localtime().strftime("%d/%m/%Y %H:%M")),
            "column_count": bn_digits(str(len(columns))),
            "row_count": bn_digits(str(len(rows))),
            # B-130: a wide table is cut off at the right edge of an upright page
            "wide": len(columns) > PORTRAIT_COLUMNS,
            "headings": headings,
            "rows": [[_text(row.get(cid)) for cid in columns] for row in rows],
        },
    )
    return HTML(string=html, base_url=str(settings.BASE_DIR)).write_pdf()


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def generate_export(
    *,
    definition: ReportDefinition,
    actor: User,
    fmt: str,
    request: Any = None,
) -> File:
    """Build an export file (XLSX/CSV/PDF) from a saved definition, store it and return the
    ``core_file`` row. Raises ``BusinessRuleError`` if the definition has no rows or the format is
    unknown."""
    dataset = definition.dataset
    columns = tuple(definition.columns or datasets.column_ids(dataset))
    invalid = [cid for cid in columns if cid not in set(datasets.column_ids(dataset))]
    if invalid:
        raise BusinessRuleError.from_code("INVALID_COLUMN", data={"columns": ",".join(invalid)})
    rows = datasets.run_definition(
        {
            "dataset": dataset,
            "columns": list(columns),
            "filters": definition.filters or {},
            "period": definition.period or {},
        },
        actor,
    )
    if not rows:
        raise BusinessRuleError.from_code("EMPTY_EXPORT")
    if len(rows) > datasets.EXPORT_MAX_ROWS:
        raise BusinessRuleError.from_code("REPORT_TOO_LARGE", max_rows=datasets.EXPORT_MAX_ROWS)

    # the headings in the order of the cells (the saved order), not of the column registry
    labels = {cid: (bn, en) for cid, bn, en in datasets.column_labels(dataset)}
    return _write_export(
        rows=rows,
        columns=columns,
        headings=[labels[cid] for cid in columns],
        title_bn=definition.name_bn,
        title_en=definition.name_en,
        fmt=fmt,
        actor=actor,
        request=request,
    )


def generate_fixed_export(
    *,
    report_key: str,
    actor: User,
    fmt: str,
    filters: Mapping[str, Any] | None = None,
    request: Any = None,
) -> File:
    """X8.1: build an export file from one of the thirteen pre-built reports.

    The rows come from the catalogue, so the exported file is exactly what the screen shows —
    the same builder, the same filters and the same scope."""
    from . import catalogue

    spec = catalogue.get_report(report_key)
    if spec is None:
        raise BusinessRuleError.from_code("REPORT_DEFINITION_NOT_FOUND")
    if not spec.may_run(actor):
        raise BusinessRuleError.from_code("REPORT_FORBIDDEN")
    # the stored filters are the echo of the filters the screen used; a period of "today" is the
    # default only when the caller gave none. A bad stored filter is a business error, not a
    # crash — the export row is marked FAILED with a code.
    try:
        parsed = report_filters.parse({"period": "today", **(filters or {})})
    except ValueError as exc:
        raise BusinessRuleError.from_code("REPORT_FILTER_INVALID") from exc
    result = catalogue.run(report_key, actor, parsed)
    rows = list(result.get("rows") or [])
    columns = tuple(spec.columns)
    if not rows:
        raise BusinessRuleError.from_code("EMPTY_EXPORT")
    if len(rows) > datasets.EXPORT_MAX_ROWS:
        raise BusinessRuleError.from_code("REPORT_TOO_LARGE", max_rows=datasets.EXPORT_MAX_ROWS)
    headings = _fixed_headings(spec, columns)
    return _write_export(
        rows=rows,
        columns=columns,
        headings=headings,
        title_bn=spec.title_bn,
        title_en=spec.title_en,
        fmt=fmt,
        actor=actor,
        request=request,
    )


def _fixed_headings(spec: Any, columns: tuple[str, ...]) -> list[tuple[str, str]]:
    """The headings of a pre-built report's columns.

    The report's own columns have no dataset, so their labels come from the **one** registry
    (``apps.reports.labels``) — the same registry the saved definitions' datasets use. So a
    fixed report's Bangla export is in Bangla, not the English column id twice."""
    return [report_labels.label(cid) for cid in columns]


def _write_export(
    *,
    rows: list[dict[str, Any]],
    columns: tuple[str, ...],
    headings: list[tuple[str, str]],
    title_bn: str,
    title_en: str,
    fmt: str,
    actor: User,
    request: Any = None,
) -> File:
    """Write the rows as XLSX, CSV or PDF and store the file."""
    name_base = title_en or title_bn or "report"
    rows = values.localise(rows)
    if fmt == ExportFormat.XLSX:
        data = _build_xlsx(columns, rows, headings)
        name = f"{name_base}.xlsx"
    elif fmt == ExportFormat.CSV:
        data = _build_csv(columns, rows, headings)
        name = f"{name_base}.csv"
    elif fmt == ExportFormat.PDF:
        data = _build_pdf(title_bn, title_en, headings, columns, rows)
        name = f"{name_base}.pdf"
    else:
        raise BusinessRuleError.from_code("UNKNOWN_EXPORT_FORMAT", data={"format": fmt})

    return files.store_generated(
        actor=actor,
        data=data,
        name=name,
        purpose=FilePurpose.REPORT_EXPORT,
        app="reports",
        request=request,
    )


def create_export(
    *,
    definition_id: Any,
    actor: User,
    fmt: str,
    request: Any = None,
) -> ReportExport:
    """Create a PENDING export row and queue the async generation task."""
    from apps.core.exceptions import BusinessRuleError

    try:
        definition = ReportDefinition.objects.get(pk=definition_id)
    except ReportDefinition.DoesNotExist as exc:
        raise BusinessRuleError.from_code("REPORT_DEFINITION_NOT_FOUND") from exc

    # scope check handled by the view before calling here
    expires_at = timezone.now() + export_kept_for()
    export = ReportExport(
        definition=definition,
        format=fmt,
        status=ExportStatus.PENDING,
        expires_at=expires_at,
        created_by=actor,
    )
    export.stamp(actor)
    export.save()
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="reports.export",
        entity_id=export.pk,
        after={"definition_id": str(definition.pk), "format": fmt, "status": export.status},
        request=request,
    )

    # after the commit: the worker must find the row
    transaction.on_commit(lambda: generate_export_task.delay(str(export.pk), fmt))
    return export


def create_fixed_export(
    *,
    report_key: str,
    actor: User,
    fmt: str,
    filters: Mapping[str, Any] | None = None,
    request: Any = None,
) -> ReportExport:
    """X8.1: queue an export of one of the thirteen pre-built reports.

    The **filters are kept on the row** so the worker builds the file from the same rows the
    screen showed — the export is not "today" and the export is not the whole report either."""
    from . import catalogue

    spec = catalogue.get_report(report_key)
    if spec is None:
        raise BusinessRuleError.from_code("REPORT_DEFINITION_NOT_FOUND")
    if not spec.may_run(actor):
        raise BusinessRuleError.from_code("REPORT_FORBIDDEN")

    export = ReportExport(
        definition=None,
        report_key=spec.key,
        filters=dict(filters or {}),
        format=fmt,
        status=ExportStatus.PENDING,
        expires_at=timezone.now() + export_kept_for(),
        created_by=actor,
    )
    export.stamp(actor)
    export.save()
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="reports.export",
        entity_id=export.pk,
        after={"report_key": spec.key, "format": fmt, "status": export.status},
        request=request,
    )
    transaction.on_commit(lambda: generate_export_task.delay(str(export.pk), fmt))
    return export


def finalize_export(export_id: Any, fmt: str) -> None:
    """Celery task body: build the file, store it, mark READY, emit ``export.ready``."""

    export = ReportExport.objects.select_related("definition", "created_by").get(pk=export_id)
    if export.status != ExportStatus.PENDING:
        return  # already done (the task may be delivered twice)
    definition = export.definition
    actor = export.created_by
    if definition is None and not export.report_key:
        raise BusinessRuleError.from_code("REPORT_DEFINITION_NOT_FOUND")
    if actor is None:
        raise RuntimeError("Report export has no requester")

    if export.report_key:
        file_row = generate_fixed_export(
            report_key=export.report_key,
            actor=actor,
            fmt=fmt,
            filters=export.filters,
            request=None,
        )
        name = export.report_key
    elif definition is not None:
        file_row = generate_export(definition=definition, actor=actor, fmt=fmt, request=None)
        name = definition.name_en or definition.name_bn
    else:  # pragma: no cover — the guard above already refused this
        raise BusinessRuleError.from_code("REPORT_DEFINITION_NOT_FOUND")

    export.file = file_row
    export.status = ExportStatus.READY
    export.expires_at = timezone.now() + export_kept_for()
    export.stamp(actor)
    export.save(update_fields=["file", "status", "expires_at", "updated_at", "updated_by"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="reports.export",
        entity_id=export.pk,
        before={"status": ExportStatus.PENDING},
        after={
            "status": export.status,
            "file_id": str(file_row.pk),
            "expires_at": export.expires_at.isoformat(),
        },
    )

    events.emit(
        "export.ready",
        payload={
            "export_id": str(export.pk),
            "definition_id": str(definition.pk) if definition else "",
            "definition_name": name,
            "report_key": export.report_key,
            "format": fmt,
            "file_id": str(file_row.pk),
            "requester_id": str(actor.pk),
        },
        actor=actor,
    )


def fail_export(export_id: Any, code: str) -> None:
    """The export will not be made. Only a message code is kept: an exception's text may hold
    data."""
    export = ReportExport.objects.get(pk=export_id)
    before = {"status": export.status}
    export.status = ExportStatus.FAILED
    export.error = code
    export.stamp(export.created_by)
    export.save(update_fields=["status", "error", "updated_at", "updated_by"])
    audit.record(
        actor=export.created_by,
        action=AuditAction.UPDATE,
        entity="reports.export",
        entity_id=export.pk,
        before=before,
        after={"status": export.status, "error": code},
    )


def purge_expired_exports(now: datetime | None = None) -> int:
    """Remove the stored files of exports whose time is over; the export rows stay as history.
    A file that cannot be removed is kept for the next run."""
    moment = now or timezone.now()
    removed = 0
    rows = ReportExport.objects.select_related("file").filter(
        status=ExportStatus.READY, expires_at__lte=moment, file__isnull=False
    )
    for export in rows:
        stored = export.file
        if stored is None:
            continue
        try:
            storage.delete_object(stored.object_key)
        except Exception:
            logger.exception("export file not removed for export %s", export.pk)
            continue
        export.file = None
        export.save(update_fields=["file", "updated_at"])
        audit.record(
            actor=None,
            action=AuditAction.DELETE,
            entity="reports.export_file",
            entity_id=export.pk,
            after={"file_id": str(stored.pk)},
        )
        removed += 1
    return removed
