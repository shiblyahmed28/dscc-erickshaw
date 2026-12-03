"""Manufacturer module tasks (X5.2). They take ids and are safe to repeat."""

import logging
from typing import Any

from celery import shared_task

from apps.core import events
from apps.core.exceptions import BusinessRuleError
from apps.iam.exceptions import ServiceUnavailable

logger = logging.getLogger(__name__)


@shared_task(name="manufacturing.issue_licence", bind=True, max_retries=5, default_retry_delay=300)
def issue_licence(self: Any, application_id: str) -> str | None:
    """Issue a paid application when the officer's step is switched off. When it cannot be done,
    the application stays waiting and the issuing officers are told."""
    from apps.workflow.models import Application

    from . import issue

    app = Application.objects.filter(pk=application_id).first()
    if app is None or (issue.company_licence(app) is None and issue.waiting_step(app) is None):
        return None
    try:
        return str(issue.issue_licence(actor=None, application=app).pk)
    except ServiceUnavailable as exc:
        if self.request.retries >= self.max_retries:
            _tell_officers(application_id)
        raise self.retry(exc=exc) from exc
    except BusinessRuleError as exc:
        logger.warning("application %s: automatic issue refused (%s)", application_id, exc.code)
        _tell_officers(application_id)
        return None
    except Exception as exc:  # the class only: a message could carry the applicant's data
        logger.error(
            "application %s: automatic issue failed (%s)", application_id, type(exc).__name__
        )
        _tell_officers(application_id)
        return None


def _tell_officers(application_id: str) -> None:
    events.emit("manufacturer.awaiting_issue", payload={"application_id": application_id})
