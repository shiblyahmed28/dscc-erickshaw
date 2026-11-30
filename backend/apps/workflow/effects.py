"""What an approved request does to the records (P3.5), one atomic, idempotent function per type.

Locks are taken in the same order as issuance: **person → zone → vehicle**. After the effect the
application is ISSUED (done). Documents that change (Blue Book, plate) are made after commit by the
``registration.documents_needed`` subscriber, so a PDF problem never undoes the effect.
"""

import logging
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.compliance import cycles as compliance_cycles
from apps.core import audit, events, numbering
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet import bluebook
from apps.fleet import registration_services as fleet_registrations
from apps.fleet import services as fleet_services
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import BlueBook, Registration, Vehicle
from apps.geo.models import OpZone
from apps.person import services as person_services
from apps.person.models import Person

from . import issuance, limits, transitions
from .enums import ISSUED_STATES, ApplicationState, ApplicationType, EventType
from .models import Application
from .services import record_event

logger = logging.getLogger(__name__)
EFFECT_TYPES = (
    ApplicationType.TRANSFER,
    ApplicationType.DUPLICATE_PLATE,
    ApplicationType.DUPLICATE_BLUE_BOOK,
    ApplicationType.CANCEL,
)
# applied = done: nothing is printed for hand-over (W8 audit)
NOTHING_TO_COLLECT = (ApplicationType.TRANSFER, ApplicationType.CANCEL)


def new_blue_book(reg: Registration, actor: Any) -> BlueBook:
    """A new Blue Book row from the current records; the previous one is superseded."""
    today = timezone.localdate()
    previous = reg.blue_books.filter(superseded_by__isnull=True).first()
    snapshot = bluebook.build_snapshot(reg, today)
    book = BlueBook(
        registration=reg,
        blue_book_no=numbering.blue_book_no(today.year),
        garage_id=previous.garage_id if previous else None,
        snapshot=snapshot,
        issued_on=today,
    )
    book.stamp(actor)
    book.save()
    if previous is not None:
        previous.superseded_by = book
        previous.stamp(actor)
        previous.save()
    return book


def _transfer(app: Application, reg: Registration, actor: Any) -> None:
    new_owner_id = app.form_data["request"]["new_owner_id"]
    new_owner = Person.objects.select_for_update().get(pk=new_owner_id)  # lock 1: person
    OpZone.objects.select_for_update().get(pk=reg.op_zone_id)  # lock 2: zone
    vehicle = Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)  # lock 3: vehicle
    if new_owner.has_nid:
        check = limits.check_nid(new_owner, exclude_application=app, registered_only=True)
        if check.blocks:
            raise BusinessRuleError.from_code(
                "NID_LIMIT_EXCEEDED",
                count=check.count,
                limit=check.limit,
                data={"breakdown": check.breakdown},
            )
    old_owner_id = reg.owner_person_id
    person_services.ensure_owner_profile(actor=actor, person=new_owner)
    fleet_services.transfer_ownership(
        actor=actor, vehicle=vehicle, new_owner_id=new_owner.pk, application_id=app.pk
    )
    reg.owner_person = new_owner
    reg.stamp(actor)
    reg.save()
    # a driver who was the old owner drives for the old owner: that assignment ends
    fleet_services.end_assignments(
        actor=actor, vehicle=vehicle, reason="Ownership transferred", only_driver_id=old_owner_id
    )
    compliance_cycles.move_future_invoices(
        registration=reg, today=timezone.localdate(), actor=actor
    )
    new_blue_book(reg, actor)
    events.emit(
        "registration.transferred",
        payload={
            "registration_id": reg.pk,
            "from_person_id": old_owner_id,
            "to_person_id": new_owner.pk,
        },
        actor=actor,
    )


def _duplicate_plate(app: Application, reg: Registration, actor: Any) -> None:
    """Same number, a new QR (the old token stops working) and a new plate PDF."""
    issuance.reissue_qr(registration=reg, reason="Duplicate plate issued", actor=actor)


def _duplicate_blue_book(app: Application, reg: Registration, actor: Any) -> None:
    new_blue_book(reg, actor)


def _cancel(app: Application, reg: Registration, actor: Any) -> None:
    reason = app.form_data.get("request", {}).get("reason", "") or "Cancelled on request"
    OpZone.objects.select_for_update().get(pk=reg.op_zone_id)
    fleet_registrations.cancel_registration(actor=actor, registration=reg, reason=reason)
    compliance_cycles.close_cycles(
        registration=reg,
        reason="Registration cancelled",
        actor=actor,
        after=timezone.localdate(),
    )
    events.emit("registration.cancelled", payload={"registration_id": reg.pk}, actor=actor)


HANDLERS = {
    ApplicationType.TRANSFER: _transfer,
    ApplicationType.DUPLICATE_PLATE: _duplicate_plate,
    ApplicationType.DUPLICATE_BLUE_BOOK: _duplicate_blue_book,
    ApplicationType.CANCEL: _cancel,
}


def apply_effect(*, application_id: Any, actor: Any = None) -> Registration | None:
    """Apply the approved request to the registration (idempotent: an ISSUED one returns)."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application_id)
        if app.type not in EFFECT_TYPES:
            return None
        if app.state in ISSUED_STATES:
            return Registration.objects.filter(pk=str(app.registration_id)).first()
        if app.state != ApplicationState.REGISTERED:
            raise BusinessRuleError.from_code("ISSUANCE_NOT_APPROVED")
        reg = Registration.objects.select_for_update().get(pk=str(app.registration_id))
        if reg.status not in LIVE_REGISTRATION_STATUSES:
            raise BusinessRuleError.from_code("REGISTRATION_NOT_LIVE")
        HANDLERS[ApplicationType(app.type)](app, reg, actor)
        # a transfer and a cancellation have nothing to collect: no handover could ever end
        # them (it acts on the application that issued the registration)
        done = (
            ApplicationState.COLLECTED
            if app.type in NOTHING_TO_COLLECT
            else ApplicationState.READY_FOR_COLLECTION
        )
        transitions.set_state(app, done, actor=actor)
        app.stamp(actor)
        app.save()
        record_event(
            application=app,
            event=EventType.ISSUED,
            actor=actor,
            data={"registration_no": reg.registration_no, "type": app.type},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": ApplicationState.REGISTERED},
            after={"state": done, "effect": app.type},
        )
        if app.type != ApplicationType.CANCEL:
            events.emit("registration.documents_needed", payload={"registration_id": reg.pk})
    return reg


def effect_for_application(application_id: Any, *, actor: Any = None) -> Registration | None:
    """The subscriber entry: a failure is logged and announced, the application stays APPROVED."""
    try:
        return apply_effect(application_id=application_id, actor=actor)
    except Exception as exc:
        logger.exception("request effect failed for application %s", application_id)
        events.emit(
            "issuance.failed",
            payload={"application_id": application_id, "error": str(getattr(exc, "code", exc))},
            actor=actor,
        )
        return None
