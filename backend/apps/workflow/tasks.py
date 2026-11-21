"""Workflow background jobs."""

from typing import Any

from celery import shared_task

from . import engine, limits


@shared_task(name="workflow.refresh_sla")
def refresh_sla() -> dict[str, Any]:
    """Hourly: recompute task deadlines' colours and emit one event per amber/red transition."""
    return dict(engine.refresh_sla())


@shared_task(name="workflow.nid_limit_scan")
def nid_limit_scan() -> dict[str, int]:
    """02:00 Asia/Dhaka: flag owners above the per-NID limit and clear those who are back under."""
    return limits.scan_owners()
