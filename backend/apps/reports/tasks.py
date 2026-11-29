"""Reports background jobs."""

from typing import Any

from celery import shared_task

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.reports.models import ExportStatus, ReportExport

from . import cache, services


@shared_task(name="reports.refresh_kpi_daily")
def refresh_kpi_daily() -> str:
    """Every 15 minutes: refresh ``rpt_kpi_daily`` and drop cached answers."""
    services.refresh_kpi_daily()
    cache.invalidate()
    return "refreshed"


@shared_task(name="reports.generate_export", bind=True, max_retries=3)
def generate_export_task(self: Any, export_id: Any, fmt: str) -> str:
    """Build an export file asynchronously: store it, mark READY, emit ``export.ready``."""
    try:
        services.finalize_export(export_id, fmt)
    except BusinessRuleError as exc:
        export = ReportExport.objects.get(pk=export_id)
        before = {"status": export.status}
        export.status = ExportStatus.FAILED
        export.error = str(exc)
        export.stamp(export.created_by)
        export.save(update_fields=["status", "error", "updated_at", "updated_by"])
        audit.record(
            actor=export.created_by,
            action=AuditAction.UPDATE,
            entity="reports.export",
            entity_id=export.pk,
            before=before,
            after={"status": export.status},
        )
        raise
    except Exception as exc:  # pragma: no cover - transient generator failure
        export = ReportExport.objects.get(pk=export_id)
        before = {"status": export.status}
        export.status = ExportStatus.FAILED
        export.error = str(exc)
        export.stamp(export.created_by)
        export.save(update_fields=["status", "error", "updated_at", "updated_by"])
        audit.record(
            actor=export.created_by,
            action=AuditAction.UPDATE,
            entity="reports.export",
            entity_id=export.pk,
            before=before,
            after={"status": export.status},
        )
        raise self.retry(exc=exc, countdown=2**self.request.retries) from exc
    return "exported"
