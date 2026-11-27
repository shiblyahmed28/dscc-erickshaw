"""Registration issuance (P3.4, ADR-030).

``issue_registration`` runs in one transaction. It locks the application, vehicle and zone, takes
the registration number and the zone's plate serial, and computes the dates from the rule values
**on the issue date**. It creates the registration, its first status row, the signed QR token, the
Blue Book snapshot and annual cycle 1; the vehicle becomes REGISTERED and the application ISSUED.
PDFs are made **after** the commit (``generate_documents``): a PDF error can never roll the
registration back, and missing PDFs are regenerated from the stored data. Compliance cannot import
workflow, so this orchestrator lives here (docs/ARCHITECTURE.md §2).
"""

import logging
from datetime import date, timedelta
from typing import Any

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from apps.compliance import selectors as compliance_selectors
from apps.compliance import services as compliance_services
from apps.compliance.documents import render_certificate
from apps.compliance.models import FitnessCertificate
from apps.core import audit, events, numbering, rules, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet import bluebook, chassis_services, documents, numbering_format, qr_services
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES, RegistrationStatus, VehicleStatus
from apps.fleet.models import BlueBook, QrToken, Registration, RegistrationStatusHistory
from apps.geo.models import OpZone
from apps.person.models import Person

from . import form1, limits, transitions
from .enums import ApplicationState, ApplicationType, EventType
from .models import Application
from .services import record_event

logger = logging.getLogger(__name__)
ISSUING_TYPES = (ApplicationType.NEW, ApplicationType.REGULARISE)


def _lock_and_check(app: Application) -> tuple[Any, OpZone]:
    """Lock the rows in the fixed order **person → zone → vehicle**, then re-check the per-NID limit
    and the zone quota on what is really registered (``registered_only``): of two parallel
    issuances that would both exceed a limit, the second waits on the lock, sees the first
    registration and is refused (BLOCK mode / quota). Raises before anything is written."""
    from apps.fleet.models import Vehicle

    person = None
    if app.applicant_person_id:
        person = Person.objects.select_for_update().get(pk=app.applicant_person_id)
    vehicle_zone = Vehicle.objects.only("op_zone_id").get(pk=str(app.vehicle_id)).op_zone_id
    ward = source_ward(app, app.vehicle, timezone.localdate())
    zone_id = ward.op_zone_id if ward is not None else (app.op_zone_id or vehicle_zone)
    if zone_id is None:
        raise BusinessRuleError.from_code("ISSUANCE_NO_ZONE")
    zone = OpZone.objects.select_for_update().get(pk=zone_id)
    vehicle = Vehicle.objects.select_for_update().get(pk=str(app.vehicle_id))
    if person is not None and person.has_nid:
        nid = limits.check_nid(person, exclude_application=app, registered_only=True)
        if nid.blocks:
            raise BusinessRuleError.from_code(
                "NID_LIMIT_EXCEEDED",
                count=nid.count,
                limit=nid.limit,
                data={"breakdown": nid.breakdown},
            )
    quota = limits.check_quota(zone, exclude_application=app, registered_only=True)
    if quota.full:
        raise BusinessRuleError.from_code("QUOTA_FULL", used=quota.used, quota=quota.quota)
    return vehicle, zone


def _dates(issue_date: date) -> tuple[date, date]:
    """(valid_until, economic_life_end) for a registration issued and first registered on
    ``issue_date``: rule values of that day, valid_until capped at the economic life."""
    years = rules.int_("REG_VALIDITY_YEARS", issue_date)
    life = rules.int_("ECONOMIC_LIFE_YEARS", issue_date)
    one_day = timedelta(days=1)
    valid_until = compliance_services.add_months(issue_date, 12 * years) - one_day
    life_end = compliance_services.add_months(issue_date, 12 * life) - one_day
    return min(valid_until, life_end), life_end


def zone_source() -> str:
    """DSCC setting ``ZONE_SOURCE``: ``GARAGE`` (default, Rule 9(2)) or ``OWNER_ADDRESS``."""
    return str(settings_store.get_value("ZONE_SOURCE", default="GARAGE"))


def source_ward(app: Application, vehicle: Any, today: date) -> Any:
    """The ward that decides the zone and the two ward digits of the number (W7.2): the garage's
    ward by default, the ward of the owner's registration address (R1.3) when the setting says so;
    each falls back to the other when it is not known (old data)."""
    garage = fleet_selectors.current_garage(vehicle, today) if vehicle is not None else None
    garage_ward = getattr(getattr(garage, "garage", None), "ward", None) if garage else None
    owner_ward = app.registration_ward
    if zone_source() == "OWNER_ADDRESS":
        return owner_ward or garage_ward
    return garage_ward or owner_ward


def _ward_number(app: Application, vehicle: Any, today: date) -> int:
    """The two digits of the number: the ward of the application's registration area (R1.3,
    R5.1); an application without one falls back to the zone source's ward, then to 00. Only the
    *zone* follows ``ZONE_SOURCE`` (the letter, colour and quota); the ward digits keep their
    own rule."""
    ward = app.registration_ward or source_ward(app, vehicle, today)
    return int(ward.number) if ward is not None else 0


def issue_registration(*, application_id: Any, actor: Any = None) -> Registration | None:
    """Issue (or return the existing) registration of an approved NEW/REGULARISE application."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application_id)
        if app.registration_id:
            return Registration.objects.filter(pk=app.registration_id).first()
        if app.type not in ISSUING_TYPES:
            return None
        if app.state != ApplicationState.REGISTERED:
            raise BusinessRuleError.from_code("ISSUANCE_NOT_APPROVED")
        vehicle, zone = _lock_and_check(app)
        if vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).exists():
            raise BusinessRuleError.from_code("ISSUANCE_ALREADY_REGISTERED")
        owner = fleet_selectors.current_owner(vehicle)
        if owner is None:
            raise BusinessRuleError.from_code("ISSUANCE_NO_OWNER")

        today = timezone.localdate()
        now = timezone.now()
        valid_until, life_end = _dates(today)
        fmt = numbering_format.get_format()
        serial = numbering_format.next_serial(fmt)  # one global sequence, rolled back on failure
        ward_number = _ward_number(app, vehicle, today)
        number_bn, number_en = numbering_format.format_number(
            fmt,
            letter_bn=zone.area_code_bn,
            letter_en=zone.area_code_en,
            zone_number=zone.zone_number,
            ward_number=ward_number,
            serial=serial,
        )
        reg = Registration(
            registration_no=numbering.registration_no(today.year),
            vehicle=vehicle,
            owner_person=owner.person,
            op_zone=zone,
            application_id=app.pk,
            area_code_bn=zone.area_code_bn,
            area_code_en=zone.area_code_en,
            plate_serial=serial,
            plate_no_bn=number_bn,
            plate_no_en=number_en,
            first_registered_on=today,
            valid_from=today,
            valid_until=valid_until,
            economic_life_end=life_end,
            status=RegistrationStatus.ACTIVE,
        )
        reg.stamp(actor)
        reg.save()
        RegistrationStatusHistory.objects.create(
            registration=reg,
            from_status="",
            to_status=RegistrationStatus.ACTIVE,
            reason="Issued",
            actor=actor if getattr(actor, "pk", None) else None,
            at=now,
        )
        vehicle.status = VehicleStatus.REGISTERED
        vehicle.op_zone = zone
        vehicle.stamp(actor)
        vehicle.save()
        if vehicle.chassis_master_id:
            # R3.2: the chassis becomes USED in this same transaction; it must be the one this
            # application reserved (or the record made when the approver added it to the master)
            chassis_services.mark_chassis_used(
                actor=actor,
                chassis=vehicle.chassis_master,
                vehicle=vehicle,
                application_id=app.pk,
                request=None,
            )

        qr_services.issue_vehicle_token(reg)
        link = fleet_selectors.current_garage(vehicle, today)
        BlueBook.objects.create(
            registration=reg,
            blue_book_no=numbering.blue_book_no(today.year),
            garage=link.garage if link else None,
            snapshot=bluebook.build_snapshot(reg, today),
            issued_on=today,
        )
        compliance_services.create_first_cycle(actor=actor, registration=reg)

        app.registration_id = reg.pk
        app.stamp(actor)
        app.save()
        transitions.set_state(app, ApplicationState.READY_FOR_COLLECTION, actor=actor)
        from . import engine  # the engine imports issuance's neighbours

        engine.complete_system_step(app=app, code="ISSUANCE", actor=actor)
        record_event(
            application=app,
            event=EventType.ISSUED,
            actor=actor,
            data={"registration_no": reg.registration_no, "plate_no_en": reg.plate_no_en},
        )
        audit.record(
            actor=actor,
            action=AuditAction.ISSUE,
            entity="fleet.registration",
            entity_id=reg.pk,
            after={
                "registration_no": reg.registration_no,
                "plate_no_en": reg.plate_no_en,
                "valid_until": valid_until.isoformat(),
                "application": str(app.pk),
            },
        )
        events.emit(
            "registration.issued",
            payload={"registration_id": reg.pk, "application_id": app.pk},
            actor=actor,
        )
    return reg


def regenerate_documents(*, registration: Registration, actor: Any = None) -> Registration:
    """(Re)make the Blue Book PDF and the certificate PDF from stored data. The plate is not made
    here any more: it is printed on request after the payment checks (R5.2, ``plate_print``)."""
    book = registration.blue_books.filter(superseded_by__isnull=True).first()
    if book is None:
        raise BusinessRuleError.from_code("ISSUANCE_NO_BLUE_BOOK")
    book.file = documents.render_blue_book(book, actor=actor)
    book.save()
    cert = compliance_selectors.valid_certificate(registration.vehicle_id) or (
        FitnessCertificate.objects.filter(vehicle_id=registration.vehicle_id)
        .exclude(status="REVOKED")
        .order_by("-created_at")
        .first()
    )
    if cert is not None:  # back-fill: the registration number and QR appear on the certificate
        cert.file = render_certificate(cert, actor=actor)
        cert.save(update_fields=["file", "updated_at"])
    app = (
        Application.objects.filter(pk=registration.application_id).first()
        if registration.application_id
        else None
    )
    if app is not None and app.form1_file_id:  # Form-1 gets the registration number too (W7.2)
        try:
            with transaction.atomic():
                form1.render(app, actor=actor)
        except Exception:
            logger.exception("Form-1 of %s could not be made again", app.pk)
    return registration


def reissue_qr(*, registration: Registration, reason: str, actor: Any) -> QrToken:
    """Revoke the live token and issue a new one (a lost or copied plate); documents follow."""
    if not reason.strip():
        raise BusinessRuleError.from_code("CERT_REASON_REQUIRED")
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        now = timezone.now()
        reg.qr_tokens.filter(revoked_at__isnull=True).update(
            revoked_at=now, revoke_reason=reason.strip()[:300]
        )
        fresh = qr_services.issue_vehicle_token(reg)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.registration",
            entity_id=reg.pk,
            after={"qr_reissued": True, "reason": reason.strip()},
        )
        events.emit("registration.qr_reissued", payload={"registration_id": reg.pk}, actor=actor)
    return fresh


# ---------------------------------------------------------------- events and tasks


@events.subscriber("application.approved", asynchronous=True)
def on_application_approved(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """Issue the registration (NEW/REGULARISE) or apply the request (transfer, duplicate, cancel)
    when an application is approved; a failure leaves it APPROVED with ``issuance.failed``."""
    if payload.get("type") in ISSUING_TYPES:
        issue_for_application(payload["application_id"])
    else:
        from . import effects

        effects.effect_for_application(payload["application_id"])


def issue_for_application(application_id: Any, *, actor: Any = None) -> Registration | None:
    try:
        return issue_registration(application_id=application_id, actor=actor)
    except Exception as exc:
        logger.exception("issuance failed for application %s", application_id)
        code = getattr(exc, "code", exc.__class__.__name__)
        events.emit(
            "issuance.failed",
            payload={"application_id": application_id, "error": str(code)},
            actor=actor,
        )
        return None


@events.subscriber("registration.issued", asynchronous=True)
def on_registration_issued(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    generate_documents(payload["registration_id"])


@events.subscriber("registration.documents_needed", asynchronous=True)
def on_documents_needed(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    generate_documents(payload["registration_id"])


def generate_documents(registration_id: Any) -> None:
    """After commit: PDFs. A failure is logged and announced; the registration stays intact."""
    reg = Registration.objects.select_related("op_zone", "vehicle").get(pk=registration_id)
    try:
        regenerate_documents(registration=reg)
    except Exception as exc:
        logger.exception("document generation failed for %s", reg.registration_no)
        events.emit(
            "issuance.documents_failed",
            payload={"registration_id": registration_id, "error": str(getattr(exc, "code", exc))},
        )


@shared_task(name="workflow.issue_registration")
def issue_registration_task(application_id: str) -> None:
    """Retry entry point (idempotent: an already issued application returns its registration)."""
    issue_for_application(application_id)
