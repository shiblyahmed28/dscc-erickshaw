"""Finance background jobs (P4.2)."""

from typing import Any

from celery import shared_task


@shared_task(name="finance.poll_payments")
def poll_payments() -> dict[str, Any]:
    """Every 5 minutes: query online payments still waiting for the provider (idempotent)."""
    from . import payments

    return dict(payments.poll_pending())
