"""Reports background jobs."""

from celery import shared_task

from . import cache, services


@shared_task(name="reports.refresh_kpi_daily")
def refresh_kpi_daily() -> str:
    """Every 15 minutes: refresh ``rpt_kpi_daily`` and drop cached answers."""
    services.refresh_kpi_daily()
    cache.invalidate()
    return "refreshed"
