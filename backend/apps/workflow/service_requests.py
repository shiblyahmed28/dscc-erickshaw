"""Services after registration (W8.1): owner data change, vehicle/battery change (never the
chassis) and driver change. Each is its own ``Application`` (own request number, ``OWN-…/VEH-…/
DRV-…``) linked to the vehicle's original application through ``root_application``. The flow is
``apply → pay → DSCC verification → done`` (no police, no CRO): the application is submitted
with an unpaid service-fee invoice, paying it opens a DSCC verification task, and approving the
task applies the change to the records (history kept) and ends the application.

Ownership transfer (TRANSFER) is not rebuilt here: it already exists via P3.5 (its own approval
chain and fee). NID is never changeable. Locks are taken in the order person → zone → vehicle.
"""

from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, calendar, events, rules
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES, Shift
from apps.fleet.models import Battery, Registration, Vehicle, VehicleBattery
from apps.geo.models import OpZone
from apps.person import services as person_services
from apps.person.models import Person

from . import billing, engine, transitions
from .enums import (
    KIND_OF_TYPE,
    ApplicationState,
    ApplicationType,
    Channel,
    EventType,
)
from .models import Application, ApplicationDocument
from .requests import original_application
from .required_documents import by_key

SERVICE_TYPES = (
    ApplicationType.OWNER_CHANGE,
    ApplicationType.VEHICLE_CHANGE,
    ApplicationType.DRIVER_CHANGE,
)

ADD, REMOVE = "ADD", "REMOVE"


def _validate_type(type: str) -> None:
    if type not in SERVICE_TYPES:
        raise BusinessRuleError.from_code("REQUEST_TYPE_INVALID")


def _lock(reg: Registration, current: Person) -> Vehicle:
    """Lock in the order person → zone → vehicle (AGENTS.md rule 16)."""
    Person.objects.select_for_update().get(pk=current.pk)
    OpZone.objects.select_for_update().get(pk=reg.op_zone_id)
    return Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)


def _owner_change_body(data: dict[str, Any]) -> dict[str, Any]:
    """Owner data change: name and address only; the NID is never changeable."""
    person_fields = (
        "name_bn",
        "name_en",
        "present_address",
        "permanent_address",
        "present_area_other_text",
        "permanent_area_other_text",
    )
    body: dict[str, Any] = {}
    for key in person_fields:
        value = data.get(key)
        if value is not None and str(value).strip() != "":
            body[key] = str(value).strip()
    if not body:
        raise BusinessRuleError.from_code("OWNER_CHANGE_NOTHING_TO_CHANGE")
    return body


def _vehicle_change_body(data: dict[str, Any]) -> dict[str, Any]:
    """Vehicle data change: battery only, never the chassis."""
    body: dict[str, Any] = {}
    for key in (
        "battery_type",
        "battery_count",
        "capacity_ah",
        "serial_no",
        "brand",
        "voltage_v",
    ):
        value = data.get(key)
        if value is not None and str(value).strip() != "":
            body[key] = str(value).strip()
    if not body:
        raise BusinessRuleError.from_code("VEHICLE_CHANGE_NOTHING_TO_CHANGE")
    try:
        if "battery_count" in body:
            body["battery_count"] = int(body["battery_count"])
        if "capacity_ah" in body:
            from decimal import Decimal

            body["capacity_ah"] = str(Decimal(body["capacity_ah"]))
    except Exception:
        raise BusinessRuleError.from_code("VEHICLE_CHANGE_INVALID_BATTERY") from None
    return body


def _driver_change_body(data: dict[str, Any]) -> dict[str, Any]:
    action = str(data.get("action", "")).upper()
    if action not in (ADD, REMOVE):
        raise BusinessRuleError.from_code("DRIVER_CHANGE_ACTION_REQUIRED")
    body: dict[str, Any] = {"action": action}
    if action == ADD:
        if not data.get("driver_person_id") or not data.get("shift"):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_DRIVER_AND_SHIFT_REQUIRED")
        body["driver_person_id"] = str(data["driver_person_id"])
        body["shift"] = str(data["shift"]).upper()
        if body["shift"] not in dict(Shift.choices):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_INVALID_SHIFT")
    else:
        if not data.get("driver_person_id"):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_DRIVER_REQUIRED")
        body["driver_person_id"] = str(data["driver_person_id"])
    return body


def create_service_request(
    *,
    actor: Any,
    type: str,
    registration: Registration,
    data: dict[str, Any],
    channel: str = Channel.COUNTER,
    request: Any = None,
) -> Application:
    """Submit a service request: DRAFT application, its number, the service-fee invoice and the
    workflow (payment → DSCC verification). Returns the application."""
    _validate_type(type)
    today = timezone.localdate()
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        if reg.status not in LIVE_REGISTRATION_STATUSES:
            raise BusinessRuleError.from_code("REGISTRATION_NOT_LIVE")
        if Application.objects.filter(
            registration_id=reg.pk,
            type=type,
            state__in=(
                ApplicationState.FORM_BOUGHT,
                ApplicationState.FITNESS_FEE_DUE,
                ApplicationState.FITNESS_FEE_PAID,
                ApplicationState.INSPECTION_SCHEDULED,
                ApplicationState.AWAITING_COUNTERSIGN,
                ApplicationState.FITNESS_COMPLETED,
                ApplicationState.REGISTRATION_FEE_DUE,
                ApplicationState.REGISTRATION_FEE_PAID,
                ApplicationState.UNDER_DSCC_VERIFICATION,
                ApplicationState.AWAITING_FINAL_APPROVAL,
                ApplicationState.RETURNED,
                ApplicationState.FITNESS_FAILED,
                ApplicationState.REGISTERED,
            ),
        ).exists():
            raise BusinessRuleError.from_code("REQUEST_OPEN_EXISTS")
        current = fleet_selectors.current_owner(reg.vehicle, today)
        if current is None:
            raise BusinessRuleError.from_code("OWNERSHIP_NOT_FOUND")
        vehicle = _lock(reg, current.person)

        body: dict[str, Any] = {}
        if type == ApplicationType.OWNER_CHANGE:
            body = _owner_change_body(data)
        elif type == ApplicationType.VEHICLE_CHANGE:
            body = _vehicle_change_body(data)
        elif type == ApplicationType.DRIVER_CHANGE:
            body = _driver_change_body(data)

        kind = KIND_OF_TYPE[type]
        app = Application(
            application_no=number_for(kind),
            type=type,
            kind=kind,
            root_application=original_application(reg),
            channel=Channel(channel),
            applicant_person=current.person,
            vehicle=vehicle,
            registration_id=reg.pk,
            op_zone=reg.op_zone,
            form_data={
                "schema_version": 1,
                "requested_by": str(current.person_id),
                "request": {**body, "application_no": ""},
            },
            state=ApplicationState.DRAFT,
            submitted_at=timezone.now(),
            sla_due_on=calendar.add_working_days(today, rules.int_("DECISION_SLA_WD", today)),
            assisted_by=actor if getattr(actor, "user_type", "") == "STAFF" else None,
        )
        app.stamp(actor)
        app.save()
        # the request number is now known: keep it on the request payload
        form = dict(app.form_data or {})
        form["request"]["application_no"] = app.application_no
        app.form_data = form
        app.save(update_fields=["form_data", "updated_at"])

        for key, file_id in (data.get("files") or {}).items():
            spec = by_key(type, key)
            if spec is None:
                continue
            from apps.core.models import File

            file = File.objects.filter(pk=file_id, uploaded_by=actor).first() if file_id else None
            if file is None:
                raise BusinessRuleError.from_code("FILE_NOT_FOUND")
            row = ApplicationDocument(
                application=app,
                doc_type=spec.doc_type,
                subtype=spec.subtype,
                file_id=file_id,
            )
            row.stamp(actor)
            row.save()

        billing.ensure_request_invoice(actor=actor, app=app, receipt_no="", request=request)
        record_event(application=app, event=EventType.CREATED, actor=actor, data={"type": type})
        record_event(
            application=app,
            event=EventType.SUBMITTED,
            actor=actor,
            data={
                "type": type,
                "registration_id": str(reg.pk),
                "sla_due_on": str(app.sla_due_on),
            },
        )
        audit.record(
            actor=actor,
            action=AuditAction.SUBMIT,
            entity="workflow.application",
            entity_id=app.pk,
            after={
                "application_no": app.application_no,
                "type": type,
                "registration_id": str(reg.pk),
                "request": body,
            },
            request=request,
        )
        if not engine.start_workflow(app=app, actor=actor, request=request):
            transitions.set_state(app, ApplicationState.UNDER_DSCC_VERIFICATION, actor=actor)
        events.emit(
            "application.submitted",
            payload={
                "application_id": app.pk,
                "type": app.type,
                "channel": app.channel,
                "vehicle_id": app.vehicle_id,
                "applicant_person_id": app.applicant_person_id,
            },
            actor=actor,
        )
    return app


def number_for(kind: str) -> str:
    """The request number of a service kind (OWN-/VEH-/DRV-…)."""
    from .services import number_for as _number_for

    return _number_for(kind)


def apply_service_effect(*, application_id: Any, actor: Any = None) -> None:
    """Apply an approved service request to the records (idempotent). Called once when the
    DSCC verification task completes; keeps history and audits everything."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application_id)
        if app.decision == "APPROVED":
            return  # already applied
        if app.type not in SERVICE_TYPES:
            return
        reg = Registration.objects.select_for_update().get(pk=str(app.registration_id))
        if reg.status not in LIVE_REGISTRATION_STATUSES:
            raise BusinessRuleError.from_code("REGISTRATION_NOT_LIVE")
        request = app.form_data.get("request", {}) if app.form_data else {}
        if app.type == ApplicationType.OWNER_CHANGE:
            _apply_owner_change(app, reg, actor, request)
        elif app.type == ApplicationType.VEHICLE_CHANGE:
            _apply_vehicle_change(app, reg, actor, request)
        elif app.type == ApplicationType.DRIVER_CHANGE:
            _apply_driver_change(app, reg, actor, request)
        transitions.set_state(app, ApplicationState.COLLECTED, actor=actor)
        app.decision = "APPROVED"
        app.decided_at = timezone.now()
        app.stamp(actor)
        app.save(update_fields=["decision", "decided_at", "updated_by", "updated_at"])
        record_event(
            application=app,
            event=EventType.APPROVED,
            actor=actor,
            data={"type": app.type, "registration_no": reg.registration_no},
        )
        audit.record(
            actor=actor,
            action=AuditAction.APPROVE,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": app.state, "decision": ""},
            after={"state": app.state, "decision": "APPROVED", "effect": app.type},
        )
        events.emit(
            "registration.service_done",
            payload={
                "application_id": app.pk,
                "type": app.type,
                "registration_id": str(reg.pk),
                "application_no": app.application_no,
            },
            actor=actor,
        )


def _apply_owner_change(app: Application, reg: Registration, actor: Any, request: dict) -> None:
    person = Person.objects.select_for_update().get(pk=reg.owner_person_id)
    person_services.update_person(
        actor=actor,
        person=person,
        reason="Owner data change (service " + str(app.application_no) + ")",
        **{
            k: v
            for k, v in request.items()
            if k
            in (
                "name_bn",
                "name_en",
                "present_address",
                "permanent_address",
                "present_area_other_text",
                "permanent_area_other_text",
            )
            and v
        },
    )
    person_services.ensure_owner_profile(actor=actor, person=person)


def _apply_vehicle_change(app: Application, reg: Registration, actor: Any, request: dict) -> None:
    vehicle = Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)
    updates: dict[str, Any] = {}
    if "battery_type" in request:
        updates["battery_type"] = request["battery_type"]
    if "battery_count" in request:
        updates["battery_count"] = int(request["battery_count"])
    if updates:
        before = {"battery_type": vehicle.battery_type, "battery_count": vehicle.battery_count}
        for name, value in updates.items():
            setattr(vehicle, name, value)
        vehicle.stamp(actor)
        vehicle.save(update_fields=[*list(updates), "updated_at"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.vehicle",
            entity_id=vehicle.pk,
            before=before,
            after=updates,
        )
    # battery history: end the current battery and start the new one when a serial is given
    serial = request.get("serial_no")
    if serial:
        today = timezone.localdate()
        current = (
            VehicleBattery.objects.select_for_update()
            .filter(vehicle=vehicle, removed_on__isnull=True)
            .first()
        )
        if current is not None and current.installed_on <= today:
            current.removed_on = today
            current.stamp(actor)
            current.save(update_fields=["removed_on", "updated_at"])
        battery, _ = Battery.objects.get_or_create(
            serial_no=serial,
            defaults={
                "type": request.get("battery_type", "OTHER"),
                "capacity_ah": request.get("capacity_ah"),
                "brand": request.get("brand", ""),
            },
        )
        vb = VehicleBattery(
            vehicle=vehicle,
            battery=battery,
            installed_on=today,
            reason="Service: " + str(app.application_no),
        )
        vb.stamp(actor)
        vb.save()


def _apply_driver_change(app: Application, reg: Registration, actor: Any, request: dict) -> None:
    vehicle = Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)
    today = timezone.localdate()
    driver_id = request.get("driver_person_id")
    driver = None
    if driver_id:
        driver = Person.objects.select_for_update().get(pk=driver_id)
    if request.get("action") == ADD:
        shift = str(request.get("shift") or "")
        fleet_services.assign_driver(
            actor=actor,
            vehicle=vehicle,
            driver_person_id=driver_id,
            shift=shift,
            start=today,
        )
        if driver is not None:
            person_services.ensure_driver_profile(actor=actor, person=driver)
    else:
        fleet_services.end_assignments(
            actor=actor,
            vehicle=vehicle,
            reason="Service: " + str(app.application_no),
            only_driver_id=driver_id,
            on=today,
        )


def record_event(
    *, application: Application, event: str, actor: Any = None, data: dict[str, Any] | None = None
) -> Any:
    """Append one row to the application timeline (thin wrapper so this module is importable
    without importing engine at module load)."""
    from .services import record_event as _record_event

    return _record_event(application=application, event=event, actor=actor, data=data or {})
