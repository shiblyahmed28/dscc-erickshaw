"""Requests made from an existing registration (P3.5): TRANSFER, DUPLICATE_PLATE,
DUPLICATE_BLUE_BOOK and CANCEL. They are short forms, not the six-step wizard: the application is
created and submitted in one transaction and then follows its seeded approval chain; the effect on
the records happens when it is approved (``effects``). The request's fee invoice is raised here
(``billing.ensure_request_invoice``); when DSCC has not decided the fee yet, the flag
``FEE_PENDING_DSCC`` is set and the request continues.
"""

from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, calendar, events, rules
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.finance import fees
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration
from apps.person import selectors as person_selectors
from apps.person.models import Person

from . import blocks, limits, transitions
from .enums import (
    KIND_OF_TYPE,
    LIMIT_COUNTING_STATES,
    ApplicationKind,
    ApplicationState,
    ApplicationType,
    Channel,
    DocType,
    EventType,
    Flag,
)
from .models import Application, ApplicationDocument
from .required_documents import by_key
from .services import SCHEMA_VERSION, number_for, record_event


def original_application(reg: Registration) -> Application | None:
    """The application that registered this vehicle (a later request links to it, W5.1)."""
    first = (
        Application.objects.filter(registration_id=reg.pk, type__in=("NEW", "REGULARISE"))
        .order_by("created_at")
        .first()
    )
    if first is None:
        return None
    return first.root_application or first


REQUEST_TYPES = (
    ApplicationType.TRANSFER,
    ApplicationType.DUPLICATE_PLATE,
    ApplicationType.DUPLICATE_BLUE_BOOK,
    ApplicationType.CANCEL,
    # W8.1: services after registration (owner data, vehicle/battery, ownership transfer,
    # driver change). TRANSFER is shared with P3.5; the other three are new here.
    ApplicationType.OWNER_CHANGE,
    ApplicationType.VEHICLE_CHANGE,
    ApplicationType.DRIVER_CHANGE,
)
FEE_OF: dict[str, str] = {
    ApplicationType.TRANSFER: "TRANSFER",
    ApplicationType.DUPLICATE_PLATE: "DUP_PLATE",
    ApplicationType.DUPLICATE_BLUE_BOOK: "DUP_BLUE_BOOK",
    # W8.1 service fees (default 500 + VAT each, DSCC settings; seeded by seed_fees)
    ApplicationType.OWNER_CHANGE: "OWNER_CHANGE",
    ApplicationType.VEHICLE_CHANGE: "VEHICLE_CHANGE",
    ApplicationType.DRIVER_CHANGE: "DRIVER_CHANGE",
}
REASONS = ("LOST", "DAMAGED")


def fee_flags(app_type: str) -> list[str]:
    code = FEE_OF.get(app_type)
    if code is None:
        return []
    try:
        fees.get_fee(code)
    except BusinessRuleError as exc:
        if exc.code == "FEE_NOT_CONFIGURED":
            return [Flag.FEE_PENDING_DSCC]
        raise
    return []


def _file(actor: Any, file_id: Any, error: str) -> File:
    """The caller's own application upload, never another purpose or another person's file."""
    mine = File.objects.filter(pk=file_id, uploaded_by=actor, purpose=FilePurpose.APPLICATION_DOC)
    file = mine.first() if file_id else None
    if file is None:
        raise BusinessRuleError.from_code(error)
    return file


def _transfer(
    actor: Any, registration: Registration, data: dict[str, Any], today: date
) -> tuple[Person, dict[str, Any], list[str], list[tuple[str, File]]]:
    """Validate a transfer: the new owner, the consent, the age and the new owner's NID limit."""
    if not (data.get("new_owner_id") or data.get("new_owner_nid")):
        raise BusinessRuleError.from_code("TRANSFER_NEW_OWNER_REQUIRED")
    # the papers are checked before anyone is looked up: otherwise a missing or bad file would
    # answer differently for a known and an unknown NID (rule 19, X1.5)
    consent = _file(actor, data.get("consent_file_id"), "TRANSFER_CONSENT_REQUIRED")
    docs = [("ownership_consent", consent)]
    if data.get("nid_copy_file_id"):
        docs.append(("nid_copy", _file(actor, data["nid_copy_file_id"], "APPEAL_FILE_INVALID")))
    new_owner: Person | None = None
    if data.get("new_owner_id"):
        new_owner = person_selectors.get_person(data["new_owner_id"])
    else:
        new_owner = person_selectors.lookup_by_nid(str(data["new_owner_nid"]))  # never echoed
    if new_owner is None:
        raise BusinessRuleError.from_code("TRANSFER_NEW_OWNER_NOT_FOUND")
    if str(new_owner.pk) == str(registration.owner_person_id):
        raise BusinessRuleError.from_code("OWNERSHIP_SAME_OWNER")
    if new_owner.age_on(today) < rules.int_("MIN_AGE", today):
        raise BusinessRuleError.from_code(
            "PERSON_TOO_YOUNG_OWNER", min_age=rules.int_("MIN_AGE", today)
        )
    flags: list[str] = []
    request: dict[str, Any] = {"new_owner_id": str(new_owner.pk)}
    if new_owner.has_nid:
        check = limits.check_nid(new_owner)
        if check.blocks:
            raise check.refusal()  # a citizen's request maps it to one neutral refusal
        if check.warns:
            flags.append(Flag.OVER_NID_LIMIT)
            request["nid_count"] = check.count
        if check.hub_warning:
            flags.append(Flag.HUB_UNAVAILABLE)
    else:
        flags.append(Flag.NID_MISSING)
    return new_owner, request, flags, docs


def create_request(
    *,
    actor: Any,
    type: str,
    registration: Registration,
    data: dict[str, Any],
    channel: str = Channel.COUNTER,
    request: Any = None,
) -> Application:
    if type not in REQUEST_TYPES:
        raise BusinessRuleError.from_code("REQUEST_TYPE_INVALID")
    today = timezone.localdate()
    if channel != Channel.COUNTER or getattr(actor, "user_type", None) == "CITIZEN":
        # a paper receipt number is the counter operator's: from anyone else it would mark the
        # fee paid with no money taken (audit X1)
        data = {k: v for k, v in data.items() if k != "fee_receipt_no"}
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        if reg.status not in LIVE_REGISTRATION_STATUSES:
            raise BusinessRuleError.from_code("REGISTRATION_NOT_LIVE")
        if Application.objects.filter(
            registration_id=reg.pk,
            type=type,
            state__in=(*LIMIT_COUNTING_STATES, ApplicationState.DRAFT),
        ).exists():
            raise BusinessRuleError.from_code("REQUEST_OPEN_EXISTS")
        current = fleet_selectors.current_owner(reg.vehicle, today)
        if current is None:
            raise BusinessRuleError.from_code("OWNERSHIP_NOT_FOUND")
        blocks.require_clear(actor=actor, channel=channel, vehicle=reg.vehicle)
        flags = fee_flags(type)
        form: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "requested_by": str(current.person_id),
        }
        docs: list[tuple[str, File]] = []
        applicant = current.person
        if type == ApplicationType.TRANSFER:
            applicant, body, extra, docs = _transfer(actor, reg, data, today)
            flags += extra
            form["request"] = body
        elif type == ApplicationType.CANCEL:
            reason = str(data.get("reason", "")).strip()
            if not reason:
                raise BusinessRuleError.from_code("REQUEST_REASON_REQUIRED")
            form["request"] = {"reason": reason}
        else:
            reason = str(data.get("reason", "")).strip().upper()
            if reason not in REASONS:
                raise BusinessRuleError.from_code("REQUEST_REASON_INVALID")
            gd_number = str(data.get("gd_number", "")).strip()
            if reason == "LOST" and not gd_number:
                raise BusinessRuleError.from_code("REQUEST_GD_REQUIRED")
            form["request"] = {"reason": reason, "gd_number": gd_number}
        kind = KIND_OF_TYPE.get(type, ApplicationKind.TRANSFER)
        app = Application(
            application_no=number_for(kind),
            type=type,
            kind=kind,
            # W5.1: a later request is linked to the vehicle's original application
            root_application=original_application(reg),
            channel=Channel(channel),
            applicant_person=applicant,
            vehicle=reg.vehicle,
            registration_id=reg.pk,
            op_zone=reg.op_zone,
            form_data=form,
            state=ApplicationState.DRAFT,
            flags=flags,
            submitted_at=timezone.now(),
            sla_due_on=calendar.add_working_days(today, rules.int_("DECISION_SLA_WD", today)),
            assisted_by=actor if getattr(actor, "user_type", "") == "STAFF" else None,
        )
        app.stamp(actor)
        app.save()
        for key, file in docs:
            spec = by_key(type, key)
            row = ApplicationDocument(
                application=app,
                doc_type=spec.doc_type if spec else DocType.OTHER,
                subtype=spec.subtype if spec else "",
                file=file,
            )
            row.stamp(actor)
            row.save()
        if data.get("fee_receipt_no"):
            row = ApplicationDocument(
                application=app, doc_type=DocType.FEE_RECEIPT, reference=str(data["fee_receipt_no"])
            )
            row.stamp(actor)
            row.save()
        from . import billing  # billing imports this module's FEE_OF

        billing.ensure_request_invoice(
            actor=actor,
            app=app,
            receipt_no=str(data.get("fee_receipt_no", "")),
            request=request,
        )
        record_event(application=app, event=EventType.CREATED, actor=actor, data={"type": type})
        record_event(
            application=app,
            event=EventType.SUBMITTED,
            actor=actor,
            data={
                "flags": flags,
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
                "flags": flags,
            },
            request=request,
        )
        from . import engine  # the engine imports this module's neighbours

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
        if Flag.OVER_NID_LIMIT in flags:
            events.emit(
                "nid_limit.flagged",
                payload={"application_id": app.pk, "person_id": applicant.pk},
                actor=actor,
            )
    return app
