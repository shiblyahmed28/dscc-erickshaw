"""After a rejection: the letter PDF is made by an asynchronous subscriber (a PDF problem never
blocks or undoes the decision) and can be regenerated on demand."""

import logging
from typing import Any

from django.utils import timezone

from apps.core import events

from . import letters
from .models import Application

logger = logging.getLogger(__name__)


def generate_rejection_letter(application_id: Any, *, actor: Any = None) -> Application:
    app = Application.objects.select_related("applicant_person", "vehicle").get(pk=application_id)
    app.rejection_letter_file = letters.render_rejection_letter(app, actor=actor)
    app.rejection_letter_issued_at = timezone.now()
    app.save(update_fields=["rejection_letter_file", "rejection_letter_issued_at", "updated_at"])
    return app


@events.subscriber("application.rejected", asynchronous=True)
def on_application_rejected(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    try:
        generate_rejection_letter(payload["application_id"])
    except Exception:
        logger.exception("rejection letter failed for application %s", payload["application_id"])
        events.emit(
            "rejection.letter_failed", payload={"application_id": payload["application_id"]}
        )
