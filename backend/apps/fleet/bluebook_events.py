"""Keep the current Blue Book up to date (X2.4, ADR-X27): after each of these events the live
sections of the affected vehicle's Blue Book are rebuilt and its PDF is rendered again
(``documents.refresh_blue_book``); the number does not change.

* ``registration.issued`` and ``registration.documents_needed`` (issuance, a transfer, a
  duplicate, every service that changes what the book shows) already regenerate the documents
  (``workflow.issuance``), and that path refreshes the records too, so they are not repeated here.
* Everything else that changes a section is here: a suspension, a reinstatement, a cancellation, a
  service done, a case filed, settled or reopened, the fitness result, an accident, an overdue
  year, and an invoice made, paid, cancelled, reversed or refunded (renewals and dues).

Subscribers are asynchronous (they run after the commit, in a Celery task) and carry ids only. An
error is logged and never reaches the caller; a second run of the same event gives the same book.
Other apps are looked up inside the functions: ``fleet`` is imported by all of them."""

import logging
from typing import Any

from apps.core import events

from .models import Registration

logger = logging.getLogger(__name__)

BY_REGISTRATION = (
    "registration.suspended",
    "registration.reinstated",
    "registration.cancelled",
    "registration.service_done",
    "renewal.overdue",  # X10.3 audit: the year's status changed
)
# event code -> the payload key that holds the vehicle id
BY_VEHICLE = {
    "fitness.passed": "vehicle",
    "fitness.failed": "vehicle",
    "fitness.countersigned": "vehicle",
    "fitness.expired": "vehicle_id",
    "accident.recorded": "vehicle_id",
}
BY_ACCIDENT = ("accident.status_changed",)  # X4.2: every vehicle in it
BY_CASE = (
    "enforcement.case_filed",
    "enforcement.case_settled",
    "enforcement.case_reopened",
    # X2 audit: a forwarded or withdrawn case changes the status and the open fines too
    "enforcement.case_forwarded",
    "enforcement.case_withdrawn",
)
# X10.3 audit: a new due and a reversed payment change what is owed too (a refund has no event:
# ``on_refund`` below)
BY_INVOICE = ("invoice.created", "invoice.paid", "invoice.cancelled", "payment.reversed")
OTHER = ("fitness.revoked",)
CODES = (*BY_REGISTRATION, *BY_VEHICLE, *BY_ACCIDENT, *BY_CASE, *BY_INVOICE, *OTHER)


def registration_ids(code: str, payload: dict[str, Any]) -> list[Any]:
    """The registrations whose Blue Book this event changes (empty when none is affected)."""
    if code in BY_REGISTRATION:
        rid = payload.get("registration_id")
        return [rid] if rid else []  # the licence service has none
    if code in BY_VEHICLE:
        return _of_vehicle(payload.get(BY_VEHICLE[code]))
    if code in BY_ACCIDENT:
        from apps.enforcement.models import EnfAccidentVehicle

        accident_id = payload.get("accident_id")
        vehicles = (
            EnfAccidentVehicle.objects.filter(
                accident_id=accident_id, vehicle__isnull=False
            ).values_list("vehicle_id", flat=True)
            if accident_id
            else []
        )
        return [rid for vehicle_id in vehicles for rid in _of_vehicle(vehicle_id)]
    if code in BY_CASE:
        from apps.enforcement.models import EnfCase

        case_id = payload.get("case_id")
        case = EnfCase.objects.filter(pk=case_id).first() if case_id else None
        if case is None:
            return []
        if case.registration_id:
            return [case.registration_id]
        return _of_vehicle(case.subject_id) if case.subject_type == "VEHICLE" else []
    if code in BY_INVOICE:
        from apps.finance.models import Invoice

        invoice_id = payload.get("invoice_id")
        rid = (
            Invoice.objects.filter(pk=invoice_id).values_list("registration_id", flat=True).first()
            if invoice_id
            else None
        )
        return [rid] if rid else []
    if code == "fitness.revoked":
        from apps.compliance.models import FitnessCertificate

        cert_id = payload.get("certificate")
        vid = (
            FitnessCertificate.objects.filter(pk=cert_id)
            .values_list("vehicle_id", flat=True)
            .first()
            if cert_id
            else None
        )
        return _of_vehicle(vid)
    return []


def _of_vehicle(vehicle_id: Any) -> list[Any]:
    if not vehicle_id:
        return []
    return list(
        Registration.objects.filter(vehicle_id=vehicle_id, blue_books__superseded_by__isnull=True)
        .distinct()
        .values_list("pk", flat=True)
    )


def refresh(registration_id: Any, *, current_use: bool = False) -> None:
    from . import documents

    reg = Registration.objects.filter(pk=registration_id).first()
    if reg is not None:
        documents.refresh_blue_book(reg, current_use=current_use)


def queue_current_use(vehicle_id: Any) -> None:
    """ADR-X94 (X10.3 audit): a driver or garage changed on the vehicle page shows in the current
    Blue Book, with the same number."""
    from functools import partial

    from django.db import transaction

    from . import tasks

    for rid in _of_vehicle(vehicle_id):
        send = partial(tasks.refresh_blue_book.delay, str(rid), current_use=True)
        transaction.on_commit(send, robust=True)


def on_event(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    try:
        ids = list(dict.fromkeys(registration_ids(code, payload)))  # each once, in order
    except Exception:
        logger.exception("the Blue Book was not refreshed after %s", code)
        return
    for rid in ids:  # X2 audit: one book's failure must not stop the others
        try:
            refresh(rid)
        except Exception:
            logger.exception("the Blue Book was not refreshed after %s", code)


def on_refund(invoice: Any) -> None:
    """X10.3 audit: money given back changes the dues. Runs inside the payout transaction, so the
    book is rebuilt by a task after the commit."""
    if not invoice.registration_id:
        return
    from django.db import transaction

    from . import tasks

    rid = str(invoice.registration_id)
    transaction.on_commit(lambda: tasks.refresh_blue_book.delay(rid), robust=True)


def register() -> None:
    from apps.finance import invoices

    invoices.register_refunded_hook(on_refund)
    for code in CODES:
        events.subscriber(code, asynchronous=True)(on_event)
