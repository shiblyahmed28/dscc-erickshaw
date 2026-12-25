"""Fitness renewal (W6.3): the yearly fitness inspection of a registered vehicle.

It is an application of its own (``FTR-…`` number, linked to the vehicle's original application)
that follows the FITNESS_RENEWAL chain: fitness fee → inspection booking → inspection → Traffic
countersign → Form-4. There is no DSCC step and no decision: the countersigned certificate is the
result, and the application ends when its Form-4 is made. It never counts against the owner's NID
limit or a zone quota (it registers nothing).

A renewal may start from ``FITNESS_RENEWAL_REMINDER_DAYS`` (largest value, 60 by default) days
before the certificate ends and at any time after it has ended; an expired vehicle is not legal
to operate until the renewal is countersigned. The owner is reminded by
``compliance.jobs.fitness_renewal_reminders``.
"""

from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.compliance import renewals as fitness
from apps.core import audit, calendar, rules
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration

from . import blocks, engine, transitions
from .enums import (
    KIND_OF_TYPE,
    ApplicationState,
    ApplicationType,
    Channel,
    EventType,
)
from .models import Application
from .requests import original_application
from .services import SCHEMA_VERSION, number_for, record_event


def status(registration: Registration, today: date | None = None) -> dict[str, Any]:
    """What the owner and the counter see: the fitness state, the days left, whether a renewal
    can be started now (and why not), and the open renewal application if there is one."""
    day = today or timezone.localdate()
    state = fitness.state_of(registration.vehicle_id, day)
    open_app = fitness.open_renewal(registration.vehicle_id)
    reason = ""
    if registration.status not in LIVE_REGISTRATION_STATUSES:
        reason = "REGISTRATION_NOT_LIVE"
    elif open_app is not None:
        reason = "REQUEST_OPEN_EXISTS"
    elif state.state == fitness.VALID:
        reason = "FITNESS_RENEWAL_TOO_EARLY"
    opens = fitness.renewal_open_from(state.certificate, day) if state.certificate else None
    return {
        "state": state.state,
        "valid_until": state.valid_until,
        "days_left": state.days_left,
        "legal_to_operate": state.legal,
        "can_start": reason == "",
        "blocked_by": reason,
        "opens_on": opens,
        "open_application": (
            {"id": str(open_app.pk), "application_no": open_app.application_no}
            if open_app is not None
            else None
        ),
    }


def create_fitness_renewal(
    *,
    actor: Any,
    registration: Registration,
    channel: str = Channel.ONLINE,
    request: Any = None,
) -> Application:
    """Start the renewal of this registration's fitness. Refused when the registration is not
    live, a renewal is already open, there was never a certificate, or it is too early."""
    today = timezone.localdate()
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        blocked = status(reg, today)["blocked_by"]
        if blocked == "FITNESS_RENEWAL_TOO_EARLY":
            cert = fitness.latest_certificate(reg.vehicle_id)
            raise BusinessRuleError.from_code(
                blocked,
                opens_on=fitness.renewal_open_from(cert, today) if cert else "",
            )
        if blocked:
            raise BusinessRuleError.from_code(blocked)
        current = fleet_selectors.current_owner(reg.vehicle, today)
        if current is None:
            raise BusinessRuleError.from_code("OWNERSHIP_NOT_FOUND")
        blocks.require_clear(actor=actor, channel=channel, vehicle=reg.vehicle)
        cert = fitness.latest_certificate(reg.vehicle_id)
        kind = KIND_OF_TYPE[ApplicationType.FITNESS_RENEWAL]
        app = Application(
            application_no=number_for(kind),
            type=ApplicationType.FITNESS_RENEWAL,
            kind=kind,
            root_application=original_application(reg),
            channel=Channel(channel),
            applicant_person=current.person,
            vehicle=reg.vehicle,
            registration_id=reg.pk,
            op_zone=reg.op_zone,
            form_data={
                "schema_version": SCHEMA_VERSION,
                "requested_by": str(current.person_id),
                "request": {
                    "previous_certificate": cert.cert_no if cert else "",
                    "previous_valid_until": str(cert.valid_until) if cert else "",
                },
            },
            state=ApplicationState.DRAFT,
            submitted_at=timezone.now(),
            sla_due_on=calendar.add_working_days(today, rules.int_("DECISION_SLA_WD", today)),
            assisted_by=actor if getattr(actor, "user_type", "") == "STAFF" else None,
        )
        app.stamp(actor)
        app.save()
        record_event(
            application=app,
            event=EventType.CREATED,
            actor=actor,
            data={"type": app.type},
        )
        record_event(
            application=app,
            event=EventType.SUBMITTED,
            actor=actor,
            data={"registration_id": str(reg.pk), "sla_due_on": str(app.sla_due_on)},
        )
        audit.record(
            actor=actor,
            action=AuditAction.SUBMIT,
            entity="workflow.application",
            entity_id=app.pk,
            after={
                "application_no": app.application_no,
                "type": app.type,
                "registration_id": str(reg.pk),
            },
            request=request,
        )
        if not engine.start_workflow(app=app, actor=actor, request=request):
            raise BusinessRuleError.from_code("FITNESS_RENEWAL_NO_POLICY")
        # the first stage normally moves it on; a chain with nothing to pay opens the booking
        if app.state == ApplicationState.DRAFT:
            transitions.set_state(app, ApplicationState.FITNESS_FEE_DUE, actor=actor)
    return app
