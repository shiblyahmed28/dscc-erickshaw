"""The open requests of a registration that is cancelled or changes hands (W8 audit).

A request nobody has paid for is withdrawn, so its invoice stops being owed and it stops blocking
the next one. A request that holds money (paid, part paid, or a payment still on its way) is left
for an officer: approving it is refused by its gates, and the officer rejects it.
"""

import logging
from typing import Any

from django.db import transaction

from apps.core import events
from apps.finance.enums import OPEN_PAYMENT_STATUSES, InvoiceStatus
from apps.finance.models import Invoice

from . import services
from .enums import TERMINAL_STATES, ApplicationType
from .models import Application
from .service_requests import SERVICE_TYPES

logger = logging.getLogger(__name__)

# requests that only make sense on a live registration
ON_REGISTRATION = (
    *SERVICE_TYPES,
    ApplicationType.TRANSFER,
    ApplicationType.DUPLICATE_PLATE,
    ApplicationType.DUPLICATE_BLUE_BOOK,
    ApplicationType.CANCEL,
    ApplicationType.FITNESS_RENEWAL,
)
# what the former owner asked for dies with a transfer; a fitness renewal is the vehicle's
OF_THE_OWNER = (
    *SERVICE_TYPES,
    ApplicationType.DUPLICATE_PLATE,
    ApplicationType.DUPLICATE_BLUE_BOOK,
    ApplicationType.CANCEL,
)


def holds_money(app: Application) -> bool:
    rows = Invoice.objects.filter(application_id=app.pk)
    return (
        rows.filter(status__in=(InvoiceStatus.PAID, InvoiceStatus.PARTIAL)).exists()
        or rows.filter(payments__status__in=OPEN_PAYMENT_STATUSES).exists()
    )


def withdraw_unpaid(
    *, registration_id: Any, types: tuple[str, ...], reason: str, applicant_id: Any = None
) -> int:
    """Withdraw the unpaid open requests of a registration. One that fails is logged and left;
    the others still go. Returns how many were withdrawn."""
    rows = Application.objects.filter(registration_id=str(registration_id), type__in=types).exclude(
        state__in=TERMINAL_STATES
    )
    if applicant_id is not None:
        rows = rows.filter(applicant_person_id=applicant_id)
    done = 0
    for app in rows:
        try:
            with transaction.atomic():
                if holds_money(app):
                    continue
                services.withdraw_draft(
                    actor=None, application=app, reason=reason, allowed=(app.state,)
                )
                done += 1
        except Exception:
            logger.exception("open request %s could not be withdrawn", app.pk)
    return done


@events.subscriber("registration.cancelled", asynchronous=True)
def on_registration_cancelled(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    withdraw_unpaid(
        registration_id=payload["registration_id"],
        types=ON_REGISTRATION,
        reason="The registration was cancelled",
    )


@events.subscriber("registration.transferred", asynchronous=True)
def on_registration_transferred(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    withdraw_unpaid(
        registration_id=payload["registration_id"],
        types=OF_THE_OWNER,
        reason="The ownership was transferred",
        applicant_id=payload["from_person_id"],
    )
