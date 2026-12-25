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
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import File
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet import chassis_policy, chassis_services, protection
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.enums import AcquiredBy, ChassisSource
from apps.fleet.models import ChassisMaster
from apps.geo import selectors as geo_selectors
from apps.person import selectors as person_selectors
from apps.person import services as person_services
from apps.person.models import Person

from . import billing, form1, forms, limits, steps, transitions
from .enums import (
    AREA_CORRECTABLE_STATES,
    DRAFT_STATES,
    NUMBER_PREFIX,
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
    *,
    actor: Any,
    type: str,
    basic: dict[str, Any],
    channel: str = Channel.COUNTER,
    applicant: Any = None,
    request: Any = None,
) -> Application:
    """A new DRAFT with its basic details and the invoice of the form fee (W5.2). The application
    number is issued when the fee is paid or marked paid, not here (``workflow.forms``)."""
    return forms.start_form(
        actor=actor, type=type, channel=channel, basic=basic, applicant=applicant, request=request
    )


def _lock_draft(
    application: Application, allowed: tuple[str, ...] = (ApplicationState.FORM_BOUGHT,)
) -> Application:
    """Lock the application and check it is in one of ``allowed`` (Form-1 is filled and submitted
    from FORM_BOUGHT, W5.2). A draft whose form fee is not paid is told to buy the form first."""
    app = Application.objects.select_for_update().get(pk=application.pk)
    if app.state not in allowed:
        if app.state == ApplicationState.DRAFT:
            raise BusinessRuleError.from_code("FORM_NOT_BOUGHT")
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
    elif step == "drivers" and "drivers" in out:
        # without the key there is nothing to rebuild: the validator keeps the saved list (X1.1)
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
        if app.state not in AREA_CORRECTABLE_STATES:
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
        if step == "documents":
            steps.normalise_pictures(app, data.get("items"), actor=actor, request=request)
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
        app.flags = forms.keeps_flags(app.flags, steps.flags_of(steps.evaluate(app)))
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
    allowed: tuple[str, ...] = DRAFT_STATES,
) -> Application:
    """Discard a draft or a bought form (state WITHDRAWN, kept as history)."""
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        # a payment locks the invoice and then the application (its paid hook): lock in the same
        # order, or a withdraw racing a payment could deadlock
        list(
            Invoice.objects.select_for_update()
            .filter(application_id=application.pk, status=InvoiceStatus.UNPAID)
            .values_list("pk", flat=True)
        )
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

        engine.cancel_workflow(app, actor=actor)  # a submitted application may have open tasks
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
    actor: Any, block: dict[str, Any], *, as_owner: bool, request: Any, online: bool = False
) -> Person:
    """The existing person of a block, or the new one created now (with the needed profile). A NID
    that became known after the step check is told to staff; a citizen (``online``) gets the
    neutral refusal, with nothing about that person."""
    if block["mode"] == "existing":
        person = person_selectors.get_person(block["person_id"])
        if person is None:
            raise BusinessRuleError.from_code("PERSON_NOT_FOUND")
        if as_owner:
            person_services.ensure_owner_profile(actor=actor, person=person, request=request)
        return person
    data = block["person"]
    try:
        return person_services.create_person(
            actor=actor,
            nid=steps.decrypt_nid(data),
            as_owner=as_owner,
            request=request,
            **_person_kwargs(data),
        )
    except ConflictError:
        if not online:
            raise
        err = steps.neutral_issue("nid")
        raise BusinessRuleError(err["code"], err["message_bn"], err["message_en"]) from None


def _check_vehicle_belongs(app: Application, vehicle: Any, owner: Any) -> None:
    """S2 (X1.1): an existing vehicle may be used only by its current owner's application; a
    citizen never names one. Refused with the neutral text (nothing about the vehicle)."""
    if app.channel == Channel.ONLINE:
        err = steps.neutral_issue("vehicle_id")
        raise BusinessRuleError(err["code"], err["message_bn"], err["message_en"])
    if vehicle is None:
        raise BusinessRuleError.from_code("VEHICLE_NOT_FOUND")
    if not steps.vehicle_belongs_to_owner(app, vehicle, owner.pk):
        raise BusinessRuleError.from_code("VEHICLE_NOT_OWNERS")


def _create_manual_vehicle(
    *,
    actor: Any,
    app: Application,
    owner: Any,
    zone: Any,
    vehicle_data: dict[str, Any],
    request: Any,
) -> Any:
    """X16: a vehicle whose chassis the master does not have. No chassis is reserved; the vehicle
    carries ``chassis_source = MANUAL`` and the approver decides at the end whether it joins the
    master. A number that was taken in the meantime is refused as ever (nothing is told to a
    citizen)."""
    v = vehicle_data["vehicle"]
    extras = {k: v[k] for k in fleet_services.VEHICLE_FIELDS if k in v}
    numbers = [fleet_services.normalise_serial(v[k]) for k in ("chassis_no", "motor_no")]
    fleet_services.lock_serials(*numbers)  # a manufacturer may be entering the same number now
    try:
        chassis_services.check_numbers_free(chassis_no=numbers[0], motor_no=numbers[1])
    except BusinessRuleError:
        if app.channel != Channel.ONLINE:
            raise
        err = steps.neutral_issue("manual.chassis_no")
        raise BusinessRuleError(err["code"], err["message_bn"], err["message_en"]) from None
    try:
        vehicle = fleet_services.create_vehicle(
            actor=actor,
            owner_person_id=owner.pk,
            chassis_no=v["chassis_no"],
            motor_no=v["motor_no"],
            passenger_capacity=v.get("passenger_capacity"),
            op_zone_id=zone.pk if zone else None,
            acquired_by=(
                AcquiredBy.MIGRATION if app.type == ApplicationType.REGULARISE else AcquiredBy.NEW
            ),
            request=request,
            **extras,
        )
    except ConflictError:
        if app.channel != Channel.ONLINE:
            raise
        err = steps.neutral_issue("manual.chassis_no")
        raise BusinessRuleError(err["code"], err["message_bn"], err["message_en"]) from None
    for view, file_id in vehicle_data.get("photos", {}).items():
        fleet_services.set_vehicle_photo(
            actor=actor, vehicle=vehicle, view=view, file_id=file_id, request=request
        )
    return chassis_services.link_vehicle(
        actor=actor, vehicle=vehicle, source=ChassisSource.MANUAL, chassis=None, request=request
    )


def submit_application(*, actor: Any, application: Application, request: Any = None) -> Application:
    """Submit a counter draft. One transaction: every step is re-validated, the owner, vehicle,
    garage, drivers and assignments are created or reused, the documents attached, the SLA date set
    and the workflow starts (the state is the one of the first stage that waits, W5.1). Any
    failure rolls everything back. The chassis policy is read once, here (X16): a switch changed
    during the submit cannot mix two policies."""
    with chassis_policy.pinned(), transaction.atomic():
        app = _lock_draft(application)
        previous_state = app.state
        steps.normalise_pictures(
            app,
            ((app.form_data or {}).get("documents") or {}).get("items"),
            actor=actor,
            request=request,
        )
        results = steps.evaluate(app)
        invalid = {name: res.errors for name, res in results.items() if res.errors}
        if invalid:
            raise BusinessRuleError.from_code("STEP_INVALID", data={"steps": invalid})
        flags = forms.keeps_flags(app.flags, steps.flags_of(results))
        form = dict(app.form_data)
        today = timezone.localdate()

        with _in_step("owner"):
            online = app.channel == Channel.ONLINE
            owner = _resolve_person(
                actor, form["owner"], as_owner=True, request=request, online=online
            )

        # the per-NID limit is decided under a lock on the person row (a concurrent submission of
        # the same owner waits here), with the rule mode read now (docs/BUSINESS_RULES.md §6)
        Person.objects.select_for_update().get(pk=owner.pk)
        nid_check = limits.check_nid(owner, exclude_application=app) if owner.has_nid else None
        if nid_check is not None and nid_check.blocks:
            # a citizen gets the neutral refusal, an officer the counts per part and city (X2.6)
            raise nid_check.refusal(citizen=app.channel == Channel.ONLINE)
        if nid_check is not None and nid_check.warns and Flag.OVER_NID_LIMIT not in flags:
            flags = [*flags, Flag.OVER_NID_LIMIT]
        if nid_check is not None and nid_check.hub_warning and Flag.HUB_UNAVAILABLE not in flags:
            flags = [*flags, Flag.HUB_UNAVAILABLE]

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
                _check_vehicle_belongs(app, vehicle, owner)
            elif vehicle_data.get("chassis_source") == "MANUAL":
                vehicle = _create_manual_vehicle(
                    actor=actor,
                    app=app,
                    owner=owner,
                    zone=zone,
                    vehicle_data=vehicle_data,
                    request=request,
                )
            elif vehicle_data.get("duplicate_vehicle_ids"):
                # X5.4: another vehicle carries these numbers: the chassis is frozen and DSCC
                # and Police are told; the application goes on, flagged, with no vehicle
                chassis = ChassisMaster.objects.filter(pk=vehicle_data["chassis_master_id"]).first()
                if chassis is not None:
                    protection.freeze_for_duplicate(
                        chassis=chassis,
                        duplicate_vehicle_ids=vehicle_data["duplicate_vehicle_ids"],
                        actor=actor,
                    )
            else:
                # reserved first, under a row lock: of two applications that picked the same
                # chassis the second fails here and its whole submission rolls back (R3.2)
                chassis = ChassisMaster.objects.filter(pk=vehicle_data["chassis_master_id"]).first()
                if chassis is None:
                    raise BusinessRuleError.from_code("CHASSIS_NOT_FOUND")
                try:
                    chassis_services.reserve_chassis(
                        actor=actor, chassis=chassis, application_id=app.pk, request=request
                    )
                except BusinessRuleError:
                    if app.channel != Channel.ONLINE:
                        raise
                    err = steps.neutral_issue("chassis_master_id")  # S2: say nothing about it
                    raise BusinessRuleError(
                        err["code"], err["message_bn"], err["message_en"]
                    ) from None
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
                chassis_services.link_vehicle(
                    actor=actor,
                    vehicle=vehicle,
                    source=ChassisSource.MASTER,
                    chassis=chassis,
                    edits=vehicle_data.get("edits", []),
                    request=request,
                )

        with _in_step("zone_garage"):
            garage_block = form["zone_garage"]["garage"]
            # X2.2: a garage is always picked from the master (APPROVED, with a free place)
            garage = geo_selectors.get_garage(garage_block["garage_id"])
            if vehicle is not None and garage is not None:
                fleet_services.assign_garage(
                    actor=actor, vehicle=vehicle, garage_id=garage.pk, request=request
                )

        with _in_step("drivers"):
            for entry in (form.get("drivers") or {}).get("drivers") or []:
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
                    actor, block, as_owner=False, request=request, online=online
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
        transaction.on_commit(lambda: checks.run_nid_check(app.pk))  # the outside NID service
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
        transaction.on_commit(lambda: form1.render_after_commit(app.pk))  # the Form-1 PDF (W5.3)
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
