"""Workflow background jobs."""

from typing import Any

from celery import shared_task

from . import engine


@shared_task(name="workflow.refresh_sla")
def refresh_sla() -> dict[str, Any]:
    """Hourly: recompute task deadlines' colours and emit one event per amber/red transition."""
    return dict(engine.refresh_sla())
