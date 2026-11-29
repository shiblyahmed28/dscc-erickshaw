"""Reports services: refreshing the KPI materialised view and generating exports (W11.1)."""

import csv
import io
import logging
from datetime import timedelta
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db import connection
from django.template.loader import render_to_string
from django.utils import timezone
from openpyxl import Workbook
from weasyprint import HTML  # type: ignore[import-untyped]

from apps.core import audit, events, files
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.iam.models import User

from . import datasets
from .enums import ExportFormat, ExportStatus
from .models import ReportDefinition, ReportExport
from .tasks import generate_export_task

logger = logging.getLogger(__name__)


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


def _build_xlsx(columns: tuple[str, ...], rows: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append(list(columns))
    for row in rows:
        ws.append([_cell(row.get(cid)) for cid in columns])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _build_csv(columns: tuple[str, ...], rows: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(list(columns))
    for row in rows:
        writer.writerow([_cell(row.get(cid)) for cid in columns])
    return buf.getvalue().encode("utf-8")


def _build_pdf(
    definition: ReportDefinition,
    columns: tuple[str, ...],
    rows: list[dict[str, Any]],
) -> bytes:
    column_labels = [
        label for _cid, _lb, label in datasets.column_labels(definition.dataset) if _cid in columns
    ]
    rows_as_lists = [[row.get(cid) for cid in columns] for row in rows]
    html = render_to_string(
        "pdf/report_export.html",
        {
            "font_dir": settings.BASE_DIR / "static" / "fonts",
            "title": definition.name_en or definition.name_bn or "Report",
            "generated_on": timezone.now().strftime("%d %B %Y, %I:%M %p"),
            "column_count": len(columns),
            "row_count": len(rows),
            "column_labels": column_labels,
            "rows": rows_as_lists,
        },
    )
    return HTML(string=html, base_url=str(settings.BASE_DIR)).write_pdf()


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

    if fmt == ExportFormat.XLSX:
        data = _build_xlsx(columns, rows)
        name = f"{definition.name_en or definition.name_bn or 'report'}.xlsx"
    elif fmt == ExportFormat.CSV:
        data = _build_csv(columns, rows)
        name = f"{definition.name_en or definition.name_bn or 'report'}.csv"
    elif fmt == ExportFormat.PDF:
        data = _build_pdf(definition, columns, rows)
        name = f"{definition.name_en or definition.name_bn or 'report'}.pdf"
    else:
        raise BusinessRuleError.from_code("UNKNOWN_EXPORT_FORMAT", data={"format": fmt})

    file_row = files.store_generated(
        actor=actor,
        data=data,
        name=name,
        purpose=FilePurpose.REPORT_EXPORT,
        app="reports",
        request=request,
    )
    return file_row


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
    expires_at = timezone.now() + timedelta(seconds=settings.FILE_URL_EXPIRES_SECONDS)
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

    generate_export_task.delay(str(export.pk), fmt)
    return export


def finalize_export(export_id: Any, fmt: str) -> None:
    """Celery task body: build the file, store it, mark READY, emit ``export.ready``."""

    export = ReportExport.objects.select_related("definition", "created_by").get(pk=export_id)
    definition = export.definition
    actor = export.created_by
    if definition is None:
        raise BusinessRuleError.from_code("REPORT_DEFINITION_NOT_FOUND")
    if actor is None:
        raise RuntimeError("Report export has no requester")

    file_row = generate_export(definition=definition, actor=actor, fmt=fmt, request=None)
    export.file = file_row
    export.status = ExportStatus.READY
    export.expires_at = timezone.now() + timedelta(seconds=settings.FILE_URL_EXPIRES_SECONDS)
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
            "definition_id": str(definition.pk),
            "definition_name": definition.name_en or definition.name_bn,
            "format": fmt,
            "file_id": str(file_row.pk),
            "requester_id": str(actor.pk),
        },
        actor=actor,
    )
