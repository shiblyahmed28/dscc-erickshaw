"""When the vehicle of a typed chassis is given up (decided 2026-12-24): at once on withdrawal or
cancellation; after a rejection only once no appeal can bring the application back."""

import logging
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.fleet import services as fleet_services

from . import letters
from .enums import ISSUING_TYPES, TERMINAL_STATES, AppealDecision
from .enums import ApplicationState as S
from .models import Appeal, Application

logger = logging.getLogger(__name__)


def void(app: Application, actor: Any = None) -> bool:
    if app.type not in ISSUING_TYPES or app.vehicle_id is None:
        return False
    others = Application.objects.filter(vehicle_id=app.vehicle_id).exclude(pk=app.pk)
    if others.exclude(state__in=TERMINAL_STATES).exists():
        return False
    return fleet_services.void_typed_vehicle(
        actor=actor, vehicle_id=app.vehicle_id, application_no=app.application_no or ""
    )


def on_end(app: Application, state: str, actor: Any) -> None:
    if state in (S.WITHDRAWN, S.CANCELLED):
        void(app, actor)


def void_after_appeal_window(today: date | None = None) -> int:
    """Daily: rejected applications nobody can bring back any more."""
    today = today or timezone.localdate()
    rows = Application.objects.filter(
        state=S.REJECTED,
        type__in=ISSUING_TYPES,
        vehicle__chassis_source="MANUAL",
        vehicle__chassis_master__isnull=True,
        vehicle__status="DRAFT",
    )
    done = 0
    for app in rows:
        try:
            with transaction.atomic():
                if _is_final(app, today) and void(app):
                    done += 1
        except Exception:  # one record never stops the others of the night
            logger.exception("typed vehicle of application %s not given up", app.pk)
    return done


def _is_final(app: Application, today: date) -> bool:
    appeal = Appeal.objects.filter(application=app).first()
    if appeal is not None:
        return appeal.decision == AppealDecision.UPHELD
    return today > letters.appeal_deadline(app)
