"""Reports background jobs."""

from typing import Any

from celery import shared_task

from apps.core.exceptions import BusinessRuleError

from . import cache, services


@shared_task(name="reports.refresh_kpi_daily")
def refresh_kpi_daily() -> str:
    """Every 15 minutes: refresh ``rpt_kpi_daily`` and drop cached answers."""
    services.refresh_kpi_daily()
    cache.invalidate()
    return "refreshed"


@shared_task(name="reports.generate_export", bind=True, max_retries=3)
def generate_export_task(self: Any, export_id: Any, fmt: str) -> str:
    """Build an export file asynchronously: store it, mark READY, emit ``export.ready``. A rule
    refusal fails at once; another error is retried and fails the export only when the retries
    are used up (until then it is still PENDING for the person waiting)."""
    try:
        services.finalize_export(export_id, fmt)
    except BusinessRuleError as exc:
        services.fail_export(export_id, exc.code)
        return "failed"
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            services.fail_export(export_id, "REPORT_EXPORT_FAILED")
            raise
        raise self.retry(exc=exc, countdown=2**self.request.retries) from exc
    return "exported"


@shared_task(name="reports.purge_expired_exports")
def purge_expired_exports() -> int:
    """Daily: drop the files of exports whose time is over."""
    return services.purge_expired_exports()
