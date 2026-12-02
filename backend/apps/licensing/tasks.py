"""Licensing Celery tasks (X3.1). They take ids, never objects, and are safe to repeat."""

import logging
from datetime import date
from typing import Any

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="licensing.make_licence_pdf", bind=True, max_retries=3, default_retry_delay=60)
def make_licence_pdf(self: Any, licence_id: str) -> str | None:
    """(Re)make a licence's PDF after the change that needs it was committed."""
    from . import pdf_service

    try:
        file = pdf_service.make_pdf(licence_id=licence_id, actor=None)
    except Exception as exc:
        logger.exception("licence %s: PDF failed", licence_id)
        raise self.retry(exc=exc) from exc
    return str(file.pk) if file else None


@shared_task(name="licensing.make_checklist_pdf", bind=True, max_retries=3, default_retry_delay=60)
def make_checklist_pdf(self: Any, run_id: str) -> str | None:
    """Make a signed checklist run's PDF after the signature was committed (X3.3)."""
    from . import pdf_service

    try:
        file = pdf_service.make_checklist_pdf(run_id=run_id, actor=None)
    except Exception as exc:
        logger.exception("checklist run %s: PDF failed", run_id)
        raise self.retry(exc=exc) from exc
    return str(file.pk) if file else None


@shared_task(
    name="licensing.make_committee_minutes", bind=True, max_retries=3, default_retry_delay=60
)
def make_committee_minutes(self: Any, round_id: str) -> str | None:
    """(Re)make the minutes of a decided committee round after the change was committed (X3.4)."""
    from . import committee_documents

    try:
        file = committee_documents.make_minutes(round_id=round_id, actor=None)
    except Exception as exc:
        logger.exception("committee round %s: minutes failed", round_id)
        raise self.retry(exc=exc) from exc
    return str(file.pk) if file else None


@shared_task(name="licensing.daily")
def daily(today: str | None = None) -> dict[str, int]:
    """Nightly: expire licences past their last day, then send the reminders."""
    from . import jobs

    day = date.fromisoformat(today) if today else None
    return {"expired": jobs.expire_due(day), "reminded": jobs.remind_expiring(day)}
