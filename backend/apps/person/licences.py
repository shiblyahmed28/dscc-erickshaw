"""Driver licence services (W9.2): apply for and issue a driver licence.

``apply_driver_licence`` creates a DRAFT application of type ``DRIVER_CARD`` (kind
``DRIVER_LICENCE``, number ``DLC-YYYY-NNNNNN``) and starts the DRIVER_CARD policy (one officer
step). ``issue_driver_licence`` is called once the application is APPROVED: it creates a
``person_driver_licence`` row (number ``DL-YYYY-NNNNNN``), renders the licence PDF and audits.
"""

from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, pdf, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.numbering import driver_licence_no
from apps.person.enums import LicenceStatus
from apps.person.models import DriverLicence, DriverProfile
from apps.workflow import engine, transitions
from apps.workflow.enums import (
    ApplicationKind,
    ApplicationState,
    ApplicationType,
    Channel,
    EventType,
)
from apps.workflow.models import Application
from apps.workflow.services import number_for, record_event


def _require_driver_profile(person) -> DriverProfile:
    profile = getattr(person, "driver_profile", None)
    if profile is None:
        raise BusinessRuleError.from_code("DRIVER_PROFILE_REQUIRED")
    return profile


def _validity_months() -> int:
    return int(settings_store.get_value("DRIVER_LICENCE_VALIDITY_MONTHS") or 12)


# Required items for a driver licence application, mapped to the data fields that prove them.
_REQUIRED_ITEM_FIELDS = {
    "photo": ("photo_file_id", lambda v: v is not None),
    "nid": ("nid_verified", lambda v: bool(v)),
    "training_certificate": ("training_certificate_file_id", lambda v: v is not None),
    "medical_certificate": ("medical_certificate_file_id", lambda v: v is not None),
    "brta_licence": ("brta_licence_no", lambda v: bool(v)),
    "training": ("training_status", lambda v: v not in (None, "", "NONE")),
}


def _required_items() -> list[str]:
    raw = settings_store.get_value("DRIVER_LICENCE_REQUIRED_ITEMS")
    if not raw:
        return []
    return list(raw)


def _check_required_items(data: dict[str, Any]) -> None:
    missing = [
        item
        for item in _required_items()
        if not _REQUIRED_ITEM_FIELDS.get(item, (None, lambda _: False))[1](
            data.get(_REQUIRED_ITEM_FIELDS[item][0])
        )
    ]
    if missing:
        raise BusinessRuleError.from_code("REQUIRED_ITEM_MISSING", item=", ".join(missing))


def _expiry_date() -> date:
    today = timezone.localdate()
    months = _validity_months()
    month = today.month - 1 + months
    year = today.year + month // 12
    month = month % 12 + 1
    day = min(today.day, 28)
    return date(year, month, day)


def apply_driver_licence(
    *,
    actor: Any,
    person: Any,
    data: dict[str, Any] | None = None,
    channel: str = Channel.COUNTER,
    request: Any = None,
) -> Application:
    """Apply for a driver licence: DRAFT application, DLC number, start the officer policy."""
    data = data or {}
    profile = _require_driver_profile(person)
    _check_required_items(data)

    today = timezone.localdate()
    with transaction.atomic():
        if Application.objects.filter(
            applicant_person=person,
            type=ApplicationType.DRIVER_CARD,
            state__in=(
                ApplicationState.DRAFT,
                ApplicationState.FORM_BOUGHT,
                ApplicationState.UNDER_DSCC_VERIFICATION,
                ApplicationState.AWAITING_FINAL_APPROVAL,
                ApplicationState.RETURNED,
            ),
        ).exists():
            raise BusinessRuleError.from_code("REQUEST_OPEN_EXISTS")

        kind = ApplicationKind.DRIVER_LICENCE
        app_no = number_for(kind)
        app = Application(
            application_no=app_no,
            type=ApplicationType.DRIVER_CARD,
            kind=kind,
            root_application=None,
            channel=Channel(channel),
            applicant_person=person,
            vehicle=None,
            registration_id=None,
            op_zone=None,
            form_data={
                "schema_version": 1,
                "request": {
                    **data,
                    "application_no": app_no,
                    "driver_profile_id": str(profile.pk),
                },
            },
            state=ApplicationState.DRAFT,
            submitted_at=timezone.now(),
            sla_due_on=timezone.localdate()
            + timedelta(days=int(settings_store.get_value("DECISION_SLA_WD", today) or 5)),
            assisted_by=actor if getattr(actor, "user_type", "") == "STAFF" else None,
        )
        app.stamp(actor)
        app.save()

        record_event(
            application=app,
            event=EventType.CREATED,
            actor=actor,
            data={"type": app.type, "application_no": app_no},
        )
        record_event(
            application=app,
            event=EventType.SUBMITTED,
            actor=actor,
            data={
                "type": app.type,
                "application_no": app_no,
                "sla_due_on": str(app.sla_due_on),
            },
        )
        audit.record(
            actor=actor,
            action=AuditAction.SUBMIT,
            entity="workflow.application",
            entity_id=app.pk,
            after={
                "application_no": app_no,
                "type": app.type,
                "applicant_person_id": str(person.pk),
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
                "applicant_person_id": str(person.pk),
            },
            actor=actor,
        )
    return app


def issue_driver_licence(*, application_id: Any, actor: Any) -> DriverLicence:
    """Issue the licence once the application is APPROVED: record, PDF, audit."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application_id)
        if app.state != ApplicationState.REGISTERED:
            raise BusinessRuleError.from_code("APPLICATION_NOT_APPROVED")
        if app.type != ApplicationType.DRIVER_CARD:
            raise BusinessRuleError.from_code("REQUEST_TYPE_INVALID")

        app_data = app.form_data.get("request", {}) if app.form_data else {}
        profile_id = app_data.get("driver_profile_id")
        if not profile_id:
            raise BusinessRuleError.from_code("DRIVER_PROFILE_REQUIRED")
        profile = DriverProfile.objects.select_for_update().get(pk=profile_id)

        today = timezone.localdate()
        expiry = _expiry_date()
        licence_no = driver_licence_no(today.year)

        if DriverLicence.objects.filter(
            driver_profile=profile, status=LicenceStatus.ACTIVE
        ).exists():
            raise BusinessRuleError.from_code("ACTIVE_LICENCE_EXISTS")

        name_bn = getattr(profile.person, "name_bn", "") or ""
        name_en = getattr(profile.person, "name_en", "") or ""

        file_row = pdf.render(
            "pdf/driver_licence.html",
            {
                "name_bn": name_bn,
                "name_en": name_en,
                "licence_no": licence_no,
                "driver_no": profile.driver_no,
                "issued_on_bn": "",
                "issued_on_en": today.strftime("%d %B %Y"),
                "expiry_on_bn": "",
                "expiry_on_en": expiry.strftime("%d %B %Y"),
                "validity_months": _validity_months(),
            },
            actor=actor,
            name=f"driver_licence_{licence_no}.pdf",
            app="person",
        )

        licence = DriverLicence(
            driver_profile=profile,
            application_id=app.pk,
            licence_no=licence_no,
            issue_date=today,
            expiry_date=expiry,
            status=LicenceStatus.ACTIVE,
            file=file_row,
        )
        licence.stamp(actor)
        licence.save()

        transitions.set_state(app, ApplicationState.COLLECTED, actor=actor)
        app.decision = "APPROVED"
        app.decided_at = timezone.now()
        app.stamp(actor)
        app.save(update_fields=["decision", "decided_at", "updated_by", "updated_at"])

        record_event(
            application=app,
            event=EventType.APPROVED,
            actor=actor,
            data={"type": app.type, "licence_no": licence_no},
        )
        audit.record(
            actor=actor,
            action=AuditAction.APPROVE,
            entity="workflow.application",
            entity_id=app.pk,
            before={"state": app.state, "decision": ""},
            after={"state": app.state, "decision": "APPROVED", "effect": "driver_licence"},
        )
        events.emit(
            "registration.service_done",
            payload={
                "application_id": app.pk,
                "type": app.type,
                "licence_no": licence_no,
            },
            actor=actor,
        )
    return licence
