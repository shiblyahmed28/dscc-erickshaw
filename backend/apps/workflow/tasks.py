"""Workflow background jobs."""

import logging
from typing import Any

from celery import shared_task

from . import engine, limits

logger = logging.getLogger(__name__)


@shared_task(name="workflow.refresh_sla")
def refresh_sla() -> dict[str, Any]:
    """Hourly: recompute task deadlines' colours and emit one event per amber/red transition."""
    return dict(engine.refresh_sla())


@shared_task(name="workflow.decision_clock")
def decision_clock() -> dict[str, int]:
    """Daily: warnings on the 30-working-day decision clock and, by setting, the overdue alarm."""
    from . import clock

    return clock.run()


@shared_task(name="workflow.registration_fee_deadlines")
def registration_fee_deadlines() -> dict[str, int]:
    """Daily (W7.1): the registration-fee reminder and, by setting, the automatic cancellation."""
    from . import regfee

    return regfee.run()


@shared_task(name="workflow.nid_limit_scan")
def nid_limit_scan() -> dict[str, int]:
    """02:00 Asia/Dhaka: flag owners above the per-NID limit and clear those who are back under."""
    return limits.scan_owners()


@shared_task(name="workflow.expire_forms")
def expire_forms() -> int:
    """Daily: a bought form not submitted by its validity date is cancelled (setting
    ``FORM_EXPIRY_DAYS``; nothing happens while it is 0)."""
    from . import forms, typed_vehicles

    try:
        typed_vehicles.void_after_appeal_window()
    except Exception:  # the forms expire tonight whatever happened to the typed vehicles
        logger.exception("typed vehicles not given up tonight")
    return forms.expire_forms()


@shared_task(name="workflow.resume_stalled_payments")
def resume_stalled_payments() -> dict[str, int]:
    """Every 15 minutes: finish payment stages whose invoice was paid but whose step did not move
    on (the paid hook failed once; the money is safe)."""
    return engine.resume_stalled_payments()
