"""Services after registration (W8.1): owner data change, vehicle/battery change (never the
chassis) and driver change. Each is its own ``Application`` (own request number, ``OWN-…/VEH-…/
DRV-…``) linked to the vehicle's original application through ``root_application``. The flow is
``apply → pay → DSCC verification → done`` (no police, no CRO): the application is submitted
with an unpaid service-fee invoice, paying it opens a DSCC verification task, and approving the
task applies the change to the records (history kept) and ends the application.

Ownership transfer (TRANSFER) is created by P3.5 (``requests.py``) and uses the same service
chain since ADR-W-035: fee, then verification. NID is never changeable.
Locks are taken in the order person → zone → vehicle.
"""

from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from apps.core import audit, calendar, events, language, rules
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.fleet import chassis_services, registration_services
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES, BatteryType, Shift
from apps.fleet.models import Battery, Registration, Vehicle, VehicleBattery
from apps.geo.models import OpZone
from apps.person import addresses
from apps.person import selectors as person_selectors
from apps.person import services as person_services
from apps.person.models import Person

from . import billing, blocks, engine, service_view, transitions
from .enums import (
    KIND_OF_TYPE,
    TERMINAL_STATES,
    ApplicationState,
    ApplicationType,
    Channel,
    EventType,
)
from .models import Application, ApplicationDocument
from .requests import fee_flags, original_application
from .required_documents import NAME_PROOF, OWNER_NAME_FIELDS, by_key

SERVICE_TYPES = (
    ApplicationType.OWNER_CHANGE,
    ApplicationType.VEHICLE_CHANGE,
    ApplicationType.DRIVER_CHANGE,
)

ADD, REMOVE = "ADD", "REMOVE"

# what the Blue Book prints and these requests change (it does not show the battery)
DOCUMENT_CHANGING = (ApplicationType.OWNER_CHANGE, ApplicationType.DRIVER_CHANGE)


def _validate_type(type: str) -> None:
    if type not in SERVICE_TYPES:
        raise BusinessRuleError.from_code("REQUEST_TYPE_INVALID")


def _lock(reg: Registration, current: Person) -> Vehicle:
    """Lock in the order person → zone → vehicle (AGENTS.md rule 16)."""
    Person.objects.select_for_update().get(pk=current.pk)
    OpZone.objects.select_for_update().get(pk=reg.op_zone_id)
    return Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)


OWNER_ADDRESS_FIELDS = (
    "present_address",
    "permanent_address",
    "present_area_other_text",
    "permanent_area_other_text",
    # the structured present address: choosing an area also sets the ward (R1.3); an area typed
    # under "other" needs a ward chosen by hand
    "present_area",
    "present_ward",
    "present_address_line",
)
# any of these in a request means the present address, and perhaps the ward, changes
WARD_MOVING_FIELDS = frozenset({"present_area", "present_area_other_text", "present_ward"})
_ID_FIELDS = {"present_area": "ADDRESS_AREA_UNKNOWN", "present_ward": "ADDRESS_WARD_UNKNOWN"}
OWNER_FIELDS = (*OWNER_NAME_FIELDS, *OWNER_ADDRESS_FIELDS)
_ADDRESS_MAX = 500  # a sanity limit of a free-text address, not a regulated value


def _column_size(model: type, field: str) -> int | None:
    return getattr(model._meta.get_field(field), "max_length", None)  # type: ignore[attr-defined]


def _owner_change_body(data: dict[str, Any], person: Person) -> dict[str, Any]:
    """Owner data change: name and address only; the NID is never changeable. The same checks as
    the person form (type, length, Bangla fields), made now and not after the fee is paid."""
    body: dict[str, Any] = {}
    for key in OWNER_FIELDS:
        value = data.get(key)
        if value is None:
            continue
        if not isinstance(value, str):
            raise BusinessRuleError.from_code("OWNER_CHANGE_INVALID_VALUE", field=key)
        value = value.strip()
        if not value:
            continue
        if key in _ID_FIELDS:  # an id, not typed text
            try:
                body[key] = str(UUID(value))
            except ValueError:
                raise BusinessRuleError.from_code(_ID_FIELDS[key]) from None
            continue
        limit = _ADDRESS_MAX
        if key in OWNER_NAME_FIELDS or key.endswith(("_other_text", "_line")):
            limit = _column_size(Person, key) or _ADDRESS_MAX
        if len(value) > limit:
            raise BusinessRuleError.from_code("OWNER_CHANGE_INVALID_VALUE", field=key)
        if key != "name_en" and language.violates(value):
            raise BusinessRuleError.from_code("OWNER_CHANGE_BANGLA_ONLY", field=key)
        body[key] = value
    if not body:
        raise BusinessRuleError.from_code("OWNER_CHANGE_NOTHING_TO_CHANGE")
    addresses.expand(_person_fields(body), person)  # raises if it cannot be saved later
    return body


def _person_fields(request: dict[str, Any]) -> dict[str, Any]:
    """The request as fields of the person. A new area (listed or "other") replaces the whole
    present block: otherwise the saved area, ward or text would win and the address would not
    move. A ward on its own keeps the area and overrides its ward (R1.3)."""
    fields = {k: v for k, v in request.items() if k in OWNER_FIELDS and v}
    if {"present_area", "present_area_other_text"} & fields.keys():
        fields.setdefault("present_area", None)
        fields.setdefault("present_ward", None)
        fields.setdefault("present_area_other_text", "")
        fields.setdefault("present_address_line", "")
    return fields


def _positive_number(value: str, *, below: int) -> str:
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise BusinessRuleError.from_code("VEHICLE_CHANGE_INVALID_BATTERY") from None
    if not number.is_finite() or not 0 < number < below:
        raise BusinessRuleError.from_code("VEHICLE_CHANGE_INVALID_BATTERY")
    return str(number)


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
    if "battery_type" in body and body["battery_type"] not in BatteryType.values:
        raise BusinessRuleError.from_code("VEHICLE_CHANGE_INVALID_BATTERY")
    for key in ("serial_no", "brand"):
        if key in body and len(body[key]) > (_column_size(Battery, key) or 80):
            raise BusinessRuleError.from_code("VEHICLE_CHANGE_INVALID_BATTERY")
    if "battery_count" in body:
        count = body["battery_count"]
        if not (count.isascii() and count.isdigit() and 0 < int(count) <= 100):
            raise BusinessRuleError.from_code("VEHICLE_CHANGE_INVALID_BATTERY")
        body["battery_count"] = int(count)
    # the limits of the columns (NUMERIC(7,2) and NUMERIC(6,2))
    if "capacity_ah" in body:
        body["capacity_ah"] = _positive_number(body["capacity_ah"], below=100_000)
    if "voltage_v" in body:
        body["voltage_v"] = _positive_number(body["voltage_v"], below=10_000)
    return body


def _driver(driver_id: str) -> Person:
    try:
        driver = person_selectors.get_person(UUID(driver_id))
    except ValueError:
        driver = None
    if driver is None:
        raise BusinessRuleError.from_code("PERSON_NOT_FOUND")
    return driver


def _driver_change_body(data: dict[str, Any], vehicle: Vehicle) -> dict[str, Any]:
    """Everything that would stop the change is refused now, before a fee is charged."""
    action = str(data.get("action", "")).upper()
    if action not in (ADD, REMOVE):
        raise BusinessRuleError.from_code("DRIVER_CHANGE_ACTION_REQUIRED")
    body: dict[str, Any] = {"action": action}
    if action == ADD:
        if not data.get("driver_person_id") or not data.get("shift"):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_DRIVER_AND_SHIFT_REQUIRED")
        shift = str(data["shift"]).upper()
        if shift not in dict(Shift.choices):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_INVALID_SHIFT")
        driver = _driver(str(data["driver_person_id"]))
        person_services.assert_driver_eligible(driver, timezone.localdate())
        fleet_services.assert_shift_free(
            vehicle=vehicle, driver=driver, shift=shift, start=timezone.localdate()
        )
        body["driver_person_id"] = str(driver.pk)
        body["shift"] = shift
    else:
        if not data.get("driver_person_id"):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_DRIVER_REQUIRED")
        driver = _driver(str(data["driver_person_id"]))
        if not _drives(vehicle, driver.pk):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_NOT_ASSIGNED")
        body["driver_person_id"] = str(driver.pk)
    return body


def _drives(vehicle: Vehicle, driver_id: Any) -> bool:
    return any(
        str(a.driver_person_id) == str(driver_id)
        for a in fleet_selectors.current_drivers(vehicle, timezone.localdate())
    )


def _attach_files(app: Application, type: str, files: Any, actor: Any) -> None:
    """``files`` maps a document key of this type to the id of the caller's own upload."""
    for key, file_id in (files or {}).items():
        spec = by_key(type, str(key))
        if spec is None:
            raise BusinessRuleError.from_code("REQUEST_DOCUMENT_UNKNOWN", key=str(key)[:40])
        file = File.objects.filter(
            pk=file_id, uploaded_by=actor, purpose=FilePurpose.APPLICATION_DOC
        ).first()
        if file is None:
            raise BusinessRuleError.from_code("FILE_NOT_FOUND")
        row = ApplicationDocument(
            application=app, doc_type=spec.doc_type, subtype=spec.subtype, file=file
        )
        row.stamp(actor)
        row.save()


def _assert_can_ask(reg: Registration, type: str) -> None:
    if reg.status not in LIVE_REGISTRATION_STATUSES:
        raise BusinessRuleError.from_code("REGISTRATION_NOT_LIVE")
    # every request of this kind that is not over, an unpaid (DRAFT) one included
    if (
        Application.objects.filter(registration_id=reg.pk, type=type)
        .exclude(state__in=TERMINAL_STATES)
        .exists()
    ):
        raise BusinessRuleError.from_code("REQUEST_OPEN_EXISTS")


def assert_driver_can_be_added(*, actor: Any, reg: Registration, shift: str, channel: str) -> None:
    """What stops a new driver whoever that person is: the vehicle's own state. The portal calls
    it before it looks the NID up, so the owner reads the real reason (X11, I-40)."""
    _assert_can_ask(reg, ApplicationType.DRIVER_CHANGE)
    blocks.require_clear(actor=actor, channel=channel, vehicle=reg.vehicle)
    fleet_services.assert_vehicle_shift_free(
        vehicle=reg.vehicle, shift=shift, start=timezone.localdate()
    )


def create_service_request(
    *,
    actor: Any,
    type: str,
    registration: Registration,
    data: dict[str, Any],
    files: dict[str, Any] | None = None,
    channel: str = Channel.COUNTER,
    request: Any = None,
) -> Application:
    """Submit a service request: DRAFT application, its number, the service-fee invoice and the
    workflow (payment → DSCC verification). Returns the application."""
    _validate_type(type)
    today = timezone.localdate()
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        _assert_can_ask(reg, type)
        current = fleet_selectors.current_owner(reg.vehicle, today)
        if current is None:
            raise BusinessRuleError.from_code("OWNERSHIP_NOT_FOUND")
        vehicle = _lock(reg, current.person)
        blocks.require_clear(actor=actor, channel=channel, vehicle=vehicle)

        body: dict[str, Any] = {}
        before: dict[str, str] = {}
        if type == ApplicationType.OWNER_CHANGE:
            body = _owner_change_body(data, current.person)
            if set(OWNER_NAME_FIELDS) & body.keys() and not (files or {}).get(NAME_PROOF.key):
                raise BusinessRuleError.from_code("OWNER_CHANGE_NAME_PROOF_REQUIRED")
            before = service_view.owner_before(current.person, body)
        elif type == ApplicationType.VEHICLE_CHANGE:
            body = _vehicle_change_body(data)
            before = service_view.battery_before(vehicle)
        elif type == ApplicationType.DRIVER_CHANGE:
            body = _driver_change_body(data, vehicle)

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
            flags=fee_flags(type),  # FEE_PENDING_DSCC when DSCC has not set the fee (X1.5)
            form_data={
                "schema_version": 1,
                "requested_by": str(current.person_id),
                "request": {**body, "application_no": ""},
                "before": before,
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

        _attach_files(app, type, files, actor)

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
    """The request number of a service kind (OWC-/VEH-/DRC-…)."""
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
        if str(reg.owner_person_id) != str(app.applicant_person_id):
            raise BusinessRuleError.from_code("REQUEST_OWNER_CHANGED")
        request = app.form_data.get("request", {}) if app.form_data else {}
        if app.type == ApplicationType.OWNER_CHANGE:
            _apply_owner_change(app, reg, actor, request)
        elif app.type == ApplicationType.VEHICLE_CHANGE:
            _apply_vehicle_change(app, reg, actor, request)
        elif app.type == ApplicationType.DRIVER_CHANGE:
            _apply_driver_change(app, reg, actor, request)
        if app.type in DOCUMENT_CHANGING:
            from . import effects

            # the Blue Book shows the owner and the drivers: a new one supersedes the old
            effects.new_blue_book(reg, actor)
            events.emit("registration.documents_needed", payload={"registration_id": reg.pk})
        state_before = app.state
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
            before={"state": state_before, "decision": ""},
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
    ward_before = person.present_ward_id
    reason = "Owner data change (service " + str(app.application_no) + ")"
    person = person_services.update_person(
        actor=actor, person=person, reason=reason, **_person_fields(request)
    )
    person_services.ensure_owner_profile(actor=actor, person=person)
    ward = person.present_ward
    if WARD_MOVING_FIELDS & request.keys() and ward is not None and ward.pk != ward_before:
        registration_services.move_ward(
            actor=actor,
            registration=reg,
            ward_number=ward.number,
            reason=reason,
            application_id=app.pk,
        )


def _apply_vehicle_change(app: Application, reg: Registration, actor: Any, request: dict) -> None:
    vehicle = Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)
    chassis_services.replace_battery(
        actor=actor,
        vehicle=vehicle,
        battery=_new_battery(vehicle, request),
        reason="Service: " + str(app.application_no),
    )


def _new_battery(vehicle: Vehicle, request: dict) -> dict[str, Any]:
    """The battery set after the change. What the request does not say is carried over from the
    current set, but only while the type stays the same (another type has other ratings). A serial
    number is never carried over: it names one physical battery."""
    row = (
        VehicleBattery.objects.select_related("battery")
        .filter(vehicle=vehicle, removed_on__isnull=True)
        .first()
    )
    current = row.battery if row else None
    kind = request.get("battery_type") or (current.type if current else vehicle.battery_type)
    values: dict[str, Any] = {
        "type": kind or BatteryType.OTHER,
        "count": request.get("battery_count")
        or (current.count if current else vehicle.battery_count)
        or 1,
    }
    if current is not None and current.type == values["type"]:
        values.update(
            capacity_ah=current.capacity_ah, voltage_v=current.voltage_v, brand=current.brand
        )
    for name in ("capacity_ah", "voltage_v", "brand", "serial_no"):
        if request.get(name):
            values[name] = request[name]
    return values


def _apply_driver_change(app: Application, reg: Registration, actor: Any, request: dict) -> None:
    driver_id = str(request.get("driver_person_id") or "")
    # person before vehicle (AGENTS.md rule 16); an unknown driver is refused below
    if driver_id:
        Person.objects.select_for_update().filter(pk=driver_id).first()
    vehicle = Vehicle.objects.select_for_update().get(pk=reg.vehicle_id)
    today = timezone.localdate()
    if request.get("action") == ADD:
        fleet_services.assign_driver(
            actor=actor,
            vehicle=vehicle,
            driver_person_id=driver_id,
            shift=str(request.get("shift") or ""),
            start=today,
        )
    else:
        ended = fleet_services.end_assignments(
            actor=actor,
            vehicle=vehicle,
            reason="Service: " + str(app.application_no),
            only_driver_id=driver_id,
            on=today,
        )
        if not ended:
            raise BusinessRuleError.from_code("DRIVER_CHANGE_NOT_ASSIGNED")


def record_event(
    *, application: Application, event: str, actor: Any = None, data: dict[str, Any] | None = None
) -> Any:
    """Append one row to the application timeline (thin wrapper so this module is importable
    without importing engine at module load)."""
    from .services import record_event as _record_event

    return _record_event(application=application, event=event, actor=actor, data=data or {})
