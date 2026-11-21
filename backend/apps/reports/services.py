"""Reports services: refreshing the KPI materialised view."""

import logging

from django.db import connection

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
