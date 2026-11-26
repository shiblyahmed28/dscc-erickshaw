"""Application write paths (AGENTS.md hard rules 4-6). Counter drafts now; the citizen form (P3.1)
and the approval engine (P3.2) reuse and extend these functions.

A draft is an ``Application`` in DRAFT whose ``form_data`` holds the wizard state. People, vehicles
and garages are created only by ``submit_application``, in one transaction (full rollback on any
failure), through the P2.1 / P2.2 services: nothing is duplicated here.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core import audit, calendar, events, numbering, rules
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.finance import invoices
from apps.finance.enums import InvoiceStatus
from apps.fleet import chassis_services
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.enums import AcquiredBy, ChassisSource
from apps.fleet.models import ChassisMaster
from apps.geo import place_services
from apps.geo import selectors as geo_selectors
from apps.person import selectors as person_selectors
from apps.person import services as person_services
from apps.person.models import Person

from . import billing, limits, steps, transitions
from .enums import (
    IN_PROGRESS_STATES,
    KIND_OF_TYPE,
    NUMBER_PREFIX,
    ApplicationKind,
    ApplicationState,
    ApplicationType,
    Channel,
    DocType,
    EventType,
    Flag,
)
from .models import Application, ApplicationDocument, ApplicationEvent
from .required_documents import by_key

SCHEMA_VERSION = 1
COUNTER_TYPES = (ApplicationType.NEW, ApplicationType.REGULARISE)


def record_event(
    *, application: Application, event: str, actor: Any = None, data: dict[str, Any] | None = None
) -> ApplicationEvent:
    """Append one row to the application timeline."""
    row = ApplicationEvent(
        application=application,
        event=EventType(event),
        actor=actor if getattr(actor, "pk", None) else None,
        actor_type="USER" if getattr(actor, "pk", None) else "SYSTEM",
        data=data or {},
    )
    row.save()
    return row


def number_for(kind: str) -> str:
    """The number of a new application of this kind: ``APP-…`` for a registration, its own
    prefix for each kind of later request (W5.1)."""
    year = timezone.localdate().year
    prefix = NUMBER_PREFIX.get(kind, "APP")
    return numbering.application_no(year) if prefix == "APP" else numbering.request_no(prefix, year)


def start_draft(
    *, actor: Any, type: str, channel: str = Channel.COUNTER, request: Any = None
) -> Application:
    """A new DRAFT with its application number (so it can be written on the paper form)."""
    if type not in COUNTER_TYPES:
        raise BusinessRuleError.from_code("APPLICATION_TYPE_INVALID")
    with transaction.atomic():
        kind = KIND_OF_TYPE.get(type, ApplicationKind.NEW_REGISTRATION)
        app = Application(
            application_no=number_for(kind),
            type=type,
            kind=kind,
            channel=Channel(channel),
            state=ApplicationState.DRAFT,
            assisted_by=actor if getattr(actor, "pk", None) else None,
            form_data={"schema_version": SCHEMA_VERSION, "valid": {}},
        )
        app.stamp(actor)
        app.save()
        record_event(application=app, event=EventType.CREATED, actor=actor, data={"type": type})
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="workflow.application",
            entity_id=app.pk,
            after={"application_no": app.application_no, "type": type, "channel": channel},
            request=request,
        )
    return app


def _lock_draft(
    application: Application, allowed: tuple[str, ...] = (ApplicationState.DRAFT,)
) -> Application:
    app = Application.objects.select_for_update().get(pk=application.pk)
    if app.state not in allowed:
        raise BusinessRuleError.from_code("APPLICATION_NOT_DRAFT")
    return app


def _restore_nids(saved: dict[str, Any] | None, data: dict[str, Any], step: str) -> dict[str, Any]:
    """The browser never receives a saved NID blob, so an unchanged new person comes back without
    ``nid``: reuse the stored encrypted NID when the last four digits match."""

    def restore(incoming: dict[str, Any] | None, stored: dict[str, Any] | None) -> None:
        if not isinstance(incoming, dict) or not isinstance(stored, dict):
            return
        if incoming.get("nid") or incoming.get("nid_encrypted"):
            return
        if stored.get("nid_encrypted") and incoming.get("nid_last4") == stored.get("nid_last4"):
            for key in ("nid_encrypted", "nid_hash", "nid_last4"):
                incoming[key] = stored[key]

    out = dict(data)
    saved = saved or {}
    if step == "owner" and out.get("mode") == "new":
        person = dict(out.get("person") or {})
        restore(person, (saved.get("person") if saved.get("mode") == "new" else None))
        out["person"] = person
    elif step == "drivers":
        old = saved.get("drivers") or []
        rows = []
        for i, entry in enumerate(out.get("drivers") or []):
            row = dict(entry)
            if row.get("who") == "new":
                person = dict(row.get("person") or {})
                stored = (
                    old[i].get("person") if i < len(old) and old[i].get("who") == "new" else None
                )
                restore(person, stored)
                row["person"] = person
            rows.append(row)
        out["drivers"] = rows
    return out


def _snapshot_registration_area(app: Application, address: Any) -> None:
    """R-D9: the owner's present-address area is the application's registration area; it decides
    the zone (the officers' queue scope). Without a structured address nothing changes."""
    if address is None:
        return
    app.registration_area = address.area
    app.registration_ward = address.ward
    app.registration_ward_overridden = address.ward_overridden
    if address.op_zone is not None:
        app.op_zone = address.op_zone


def correct_registration_area(
    *,
    actor: Any,
    application: Application,
    area_id: Any,
    ward_id: Any = None,
    reason: str,
    request: Any = None,
) -> Application:
    """An officer corrects the registration area during review (R1.3); the zone follows the area
    and the change is audited with the reason. Not possible once the application is decided."""
    from apps.geo import address as geo_address

    reason = reason.strip()
    if not reason:
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application.pk)
        if app.state not in (*IN_PROGRESS_STATES, ApplicationState.RETURNED):
            raise BusinessRuleError.from_code("APPLICATION_NOT_OPEN")
        resolved = geo_address.resolve_address(
            area_id=area_id, ward_id=ward_id, require_inside=True
        )
        before = {
            "area": str(app.registration_area_id or ""),
            "ward": str(app.registration_ward_id or ""),
            "zone": str(app.op_zone_id or ""),
        }
        _snapshot_registration_area(app, resolved)
        app.stamp(actor)
        app.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            before=before,
            after={
                "registration_area": str(app.registration_area_id),
                "registration_ward": str(app.registration_ward_id),
                "zone": str(app.op_zone_id),
                "reason": reason,
            },
            request=request,
        )
    return app


def save_step(
    *, actor: Any, application: Application, step: str, data: dict[str, Any], request: Any = None
) -> tuple[Application, steps.StepResult]:
    """Validate one step and store its normalised data (even when it still has errors, so a
    half-filled draft can be resumed). Returns the draft and the step's result."""
    if step not in steps.VALIDATORS:
        raise BusinessRuleError.from_code("STEP_UNKNOWN")
    with transaction.atomic():
        app = _lock_draft(application)
        data = _restore_nids((app.form_data or {}).get(step), data, step)
        result = steps.validate_step(app, step, data)
        form = dict(app.form_data or {})
        form[step] = result.data
        valid = dict(form.get("valid") or {})
        valid[step] = result.valid
        form["valid"] = valid
        form["schema_version"] = SCHEMA_VERSION
        app.form_data = form
        if step == "zone_garage" and result.data.get("op_zone_id"):
            app.op_zone = geo_selectors.get_op_zone(result.data["op_zone_id"])
        if step == "owner":
            _snapshot_registration_area(app, steps.owner_registration(result.data))
        app.flags = steps.flags_of(steps.evaluate(app))
        app.stamp(actor)
        app.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            after={"step": step, "valid": result.valid, "flags": app.flags},
            request=request,
        )
    return app, result


def validate_all(application: Application) -> dict[str, steps.StepResult]:
    """Every step re-validated from its saved data."""
    return steps.evaluate(application)


def withdraw_draft(
    *,
    actor: Any,
    application: Application,
    reason: str,
    request: Any = None,
    allowed: tuple[str, ...] = (ApplicationState.DRAFT,),
) -> Application:
    """Discard a draft or an application waiting for its form fee (state WITHDRAWN, kept as
    history)."""
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        app = _lock_draft(application, allowed)
        before_state = app.state
        transitions.set_state(app, ApplicationState.WITHDRAWN, actor=actor, note=reason.strip())
        app.stamp(actor)
        app.save()
        record_event(
            application=app, event=EventType.WITHDRAWN, actor=actor, data={"reason": reason.strip()}
        )
        audit.record(
            actor=actor,
            action=AuditAction.CANCEL,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": before_state},
            after={"state": ApplicationState.WITHDRAWN, "reason": reason.strip()},
            request=request,
        )
        from . import engine

        engine.cancel_workflow(app)  # a submitted application may have open tasks
        chassis_services.release_for_application(
            actor=actor, application_id=app.pk, request=request
        )
        billing.cancel_unpaid(
            actor=actor, app=app, reason=reason.strip() or "withdrawn", request=request
        )
        events.emit(
            "application.withdrawn",
            payload={"application_id": app.pk, "reason": reason.strip()},
            actor=actor,
        )
    return app


def move_to_awaiting_payment(
    *, actor: Any, application: Application, request: Any = None
) -> Application:
    """Online applications: once every step is valid the draft waits for its form fee (it stays a
    DRAFT with an unpaid application invoice, W5.1). Nothing is created yet (owner, vehicle and
    the rest are made at submit, after payment)."""
    with transaction.atomic():
        app = _lock_draft(application)
        results = steps.evaluate(app)
        invalid = {name: res.errors for name, res in results.items() if res.errors}
        if invalid:
            raise BusinessRuleError.from_code("STEP_INVALID", data={"steps": invalid})
        app.flags = steps.flags_of(results)
        app.stamp(actor)
        app.save()
        billing.ensure_application_invoice(
            actor=actor, app=app, payer=getattr(actor, "person", None), request=request
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": ApplicationState.DRAFT},
            after={"state": ApplicationState.DRAFT, "awaiting_form_fee": True, "flags": app.flags},
            request=request,
        )
    return app


# ------------------------------------------------------------------ submit


@contextmanager
def _in_step(name: str) -> Iterator[None]:
    """Tag a business-rule failure with the wizard step it came from."""
    try:
        yield
    except BusinessRuleError as exc:
        exc.data = {**(exc.data or {}), "step": name}
        raise


def _person_kwargs(block: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in person_services.PERSON_FIELDS:
        if key not in block:
            continue
        value = block[key]
        if key == "date_of_birth" and isinstance(value, str):
            value = date.fromisoformat(value)
        elif key == "present_ward":
            value = geo_selectors.get_ward(value) if value else None
        elif key == "photo_file":
            continue
        out[key] = value
    return out


def _resolve_person(
    actor: Any, block: dict[str, Any], *, as_owner: bool, as_driver: bool, request: Any
) -> Person:
    """The existing person of a block, or the new one created now (with the needed profile)."""
    if block["mode"] == "existing":
        person = person_selectors.get_person(block["person_id"])
        if person is None:
            raise BusinessRuleError.from_code("PERSON_NOT_FOUND")
        if as_owner:
            person_services.ensure_owner_profile(actor=actor, person=person, request=request)
        if as_driver:
            person_services.ensure_driver_profile(actor=actor, person=person, request=request)
        return person
    data = block["person"]
    return person_services.create_person(
        actor=actor,
        nid=steps.decrypt_nid(data),
        as_owner=as_owner,
        as_driver=as_driver,
        request=request,
        **_person_kwargs(data),
    )


def _counter_receipt_ref(documents: dict[str, Any]) -> str:
    """What the counter wrote for this payment: the receipt number, or, when only a scan of the
    receipt was uploaded (the wizard accepts either), a reference to that file."""
    number = str(documents.get("receipt_no", "")).strip()
    if number:
        return number
    for item in documents.get("items", []):
        if item.get("key") == "fee_receipt" and item.get("file_id"):
            return f"SCAN-{str(item['file_id'])[:8]}"
    return ""


def submit_application(*, actor: Any, application: Application, request: Any = None) -> Application:
    """Submit a counter draft. One transaction: every step is re-validated, the owner, vehicle,
    garage, drivers and assignments are created or reused, the documents attached, the SLA date set
    and the workflow starts (the state is the one of the first stage that waits, W5.1). Any
    failure rolls everything back."""
    with transaction.atomic():
        app = _lock_draft(application, (ApplicationState.DRAFT,))
        previous_state = app.state
        results = steps.evaluate(app)
        invalid = {name: res.errors for name, res in results.items() if res.errors}
        if invalid:
            raise BusinessRuleError.from_code("STEP_INVALID", data={"steps": invalid})
        flags = steps.flags_of(results)
        form = dict(app.form_data)
        today = timezone.localdate()

        with _in_step("owner"):
            owner = _resolve_person(
                actor, form["owner"], as_owner=True, as_driver=False, request=request
            )

        # the per-NID limit is decided under a lock on the person row (a concurrent submission of
        # the same owner waits here), with the rule mode read now (docs/BUSINESS_RULES.md §6)
        Person.objects.select_for_update().get(pk=owner.pk)
        nid_check = limits.check_nid(owner, exclude_application=app) if owner.has_nid else None
        if nid_check is not None and nid_check.blocks:
            raise BusinessRuleError.from_code(
                "NID_LIMIT_EXCEEDED",
                count=nid_check.count,
                limit=nid_check.limit,
                data={"breakdown": nid_check.breakdown},
            )
        if nid_check is not None and nid_check.warns and Flag.OVER_NID_LIMIT not in flags:
            flags = [*flags, Flag.OVER_NID_LIMIT]

        zone = geo_selectors.get_op_zone(form["zone_garage"]["op_zone_id"])
        registration = steps.owner_registration({"mode": "existing", "person_id": str(owner.pk)})
        if registration is not None:
            _snapshot_registration_area(app, registration)
            zone = registration.op_zone or zone
        vehicle = None
        vehicle_data = results["vehicle"].data
        with _in_step("vehicle"):
            if vehicle_data["mode"] == "existing":
                vehicle = fleet_selectors.get_vehicle(vehicle_data["vehicle_id"])
            elif not vehicle_data.get("duplicate_vehicle_ids"):
                master_id = vehicle_data.get("chassis_master_id")
                chassis = None
                if master_id:
                    # reserved first, under a row lock: of two applications that picked the same
                    # chassis the second fails here and its whole submission rolls back (R3.2)
                    chassis = ChassisMaster.objects.filter(pk=master_id).first()
                    if chassis is None:
                        raise BusinessRuleError.from_code("CHASSIS_NOT_FOUND")
                    chassis_services.reserve_chassis(
                        actor=actor, chassis=chassis, application_id=app.pk, request=request
                    )
                v = vehicle_data["vehicle"]
                extras = {k: v[k] for k in fleet_services.VEHICLE_FIELDS if k in v}
                vehicle = fleet_services.create_vehicle(
                    actor=actor,
                    owner_person_id=owner.pk,
                    chassis_no=v["chassis_no"],
                    motor_no=v["motor_no"],
                    model_id=v.get("model"),
                    passenger_capacity=v.get("passenger_capacity"),
                    op_zone_id=zone.pk if zone else None,
                    acquired_by=(
                        AcquiredBy.MIGRATION
                        if app.type == ApplicationType.REGULARISE
                        else AcquiredBy.NEW
                    ),
                    request=request,
                    **extras,
                )
                for view, file_id in vehicle_data.get("photos", {}).items():
                    fleet_services.set_vehicle_photo(
                        actor=actor, vehicle=vehicle, view=view, file_id=file_id, request=request
                    )
                if chassis is not None:
                    chassis_services.link_vehicle(
                        actor=actor,
                        vehicle=vehicle,
                        source=ChassisSource.MASTER,
                        chassis=chassis,
                        edits=vehicle_data.get("edits", []),
                        request=request,
                    )
                else:
                    chassis_services.link_vehicle(
                        actor=actor, vehicle=vehicle, source=ChassisSource.MANUAL, request=request
                    )

        with _in_step("zone_garage"):
            garage_block = form["zone_garage"]["garage"]
            if garage_block["mode"] == "existing":
                garage = geo_selectors.get_garage(garage_block["garage_id"])
            else:
                g = dict(garage_block["garage"])
                lon, lat = g.pop("lon"), g.pop("lat")
                ward_id, reason = g.pop("ward", None), g.pop("ward_override_reason", "")
                valid_to = g.get("charging_licence_valid_to")
                g["charging_licence_valid_to"] = date.fromisoformat(valid_to) if valid_to else None
                garage = place_services.create_place(
                    actor=actor,
                    kind="garage",
                    lon=lon,
                    lat=lat,
                    ward_id=ward_id or None,
                    ward_override_reason=reason,
                    owner_person_id=owner.pk
                    if form["zone_garage"].get("owner_is_garage_owner")
                    else None,
                    request=request,
                    **{k: v for k, v in g.items() if k in place_services.FIELDS["garage"]},
                )
            if vehicle is not None and garage is not None:
                fleet_services.assign_garage(
                    actor=actor, vehicle=vehicle, garage_id=garage.pk, request=request
                )

        with _in_step("drivers"):
            for entry in form["drivers"]["drivers"]:
                who = entry["who"]
                block = (
                    {"mode": "existing", "person_id": str(owner.pk)}
                    if who == "owner"
                    else {
                        "mode": who,
                        **{k: entry[k] for k in ("person_id", "person") if k in entry},
                    }
                )
                driver = _resolve_person(
                    actor, block, as_owner=False, as_driver=True, request=request
                )
                if vehicle is not None:
                    fleet_services.assign_driver(
                        actor=actor,
                        vehicle=vehicle,
                        driver_person_id=driver.pk,
                        shift=entry["shift"],
                        start=today,
                        request=request,
                    )
                if who == "new":  # the stored NID is no longer needed once the person exists
                    entry.pop("person", None)
                    entry["who"] = "existing"
                    entry["person_id"] = str(driver.pk)

        with _in_step("documents"):
            docs = form["documents"]
            for item in docs["items"]:
                spec = by_key(app.type, item["key"])
                if spec is None:  # validated above; never reached with valid data
                    continue
                row = ApplicationDocument(
                    application=app,
                    doc_type=spec.doc_type,
                    subtype=spec.subtype,
                    file=File.objects.get(pk=item["file_id"]),
                    reference=docs["receipt_no"] if spec.key == "fee_receipt" else "",
                )
                row.stamp(actor)
                row.save()
            if docs["receipt_no"] and not any(i["key"] == "fee_receipt" for i in docs["items"]):
                row = ApplicationDocument(
                    application=app, doc_type=DocType.FEE_RECEIPT, reference=docs["receipt_no"]
                )
                row.stamp(actor)
                row.save()

        # the applicant now exists: keep references, drop the saved encrypted NID
        form["owner"] = {
            "mode": "existing",
            "person_id": str(owner.pk),
            "summary": form["owner"].get("summary", {}),
        }
        app.form_data = form
        app.applicant_person = owner
        app.vehicle = vehicle
        app.op_zone = zone
        if app.channel == Channel.COUNTER:
            # counter: the invoice is raised now and the receipt number records it as paid
            invoice = billing.ensure_application_invoice(
                actor=actor, app=app, payer=owner, request=request
            )
            if invoice is not None and invoice.status != InvoiceStatus.PAID:
                invoices.record_counter_payment(
                    actor=actor,
                    invoice=invoice,
                    receipt_no=_counter_receipt_ref(form["documents"]),
                    request=request,
                )
        app.submitted_at = timezone.now()
        app.sla_due_on = calendar.add_working_days(today, rules.int_("DECISION_SLA_WD", today))
        app.flags = flags
        app.stamp(actor)
        app.save()
        record_event(
            application=app,
            event=EventType.SUBMITTED,
            actor=actor,
            data={
                "flags": flags,
                "vehicle_id": str(vehicle.pk) if vehicle else None,
                "duplicate_vehicle_ids": vehicle_data.get("duplicate_vehicle_ids", []),
                "sla_due_on": app.sla_due_on.isoformat(),
            },
        )
        from . import checks, engine  # the engine imports this module for ``record_event``

        checks.run_all(app)  # stored; an auto-skip rule and the officers read them
        if not engine.start_workflow(app=app, actor=actor, request=request):
            # no active policy for the type: an officer handles it by hand
            transitions.set_state(app, ApplicationState.UNDER_DSCC_VERIFICATION, actor=actor)
        audit.record(
            actor=actor,
            action=AuditAction.SUBMIT,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": previous_state},
            after={
                "state": app.state,
                "flags": flags,
                "applicant_person_id": str(owner.pk),
                "vehicle_id": str(vehicle.pk) if vehicle else None,
                "sla_due_on": app.sla_due_on.isoformat(),
            },
            request=request,
        )
        if nid_check is not None and nid_check.warns:
            events.emit(
                "nid_limit.flagged",
                payload={
                    "application_id": app.pk,
                    "person_id": owner.pk,
                    "count": nid_check.count,
                    "limit": nid_check.limit,
                    "breakdown": nid_check.breakdown,
                },
                actor=actor,
            )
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
        _schedule_counter_account(app, owner, actor)
    return app


def _schedule_counter_account(app: Application, owner: Person, actor: Any) -> None:
    """W2.1: a counter application gives its owner a citizen account (no code) and a one-time
    link to choose a password. Runs after the commit, off the request (Keycloak and SMS), and a
    failure there never undoes the application."""
    if app.channel != Channel.COUNTER or not settings.COUNTER_ACCOUNTS_ENABLED:
        return
    from apps.iam.tasks import create_counter_account  # local: iam imports workflow lazily

    person_id = str(owner.pk)
    actor_id = str(actor.pk) if getattr(actor, "pk", None) else None
    transaction.on_commit(lambda: create_counter_account.delay(person_id, actor_id))
