"""Driver licence services (W9.2): apply for and issue a driver licence.

``apply_driver_licence`` creates an application of type ``DRIVER_CARD`` (kind
``DRIVER_LICENCE``, number ``DLC-YYYY-NNNNNN``) and starts the DRIVER_CARD policy (one officer
step). ``issue_driver_licence`` is called once the application is APPROVED: it creates a
``person_driver_licence`` row (number ``DL-YYYY-NNNNNN``), renders the licence PDF and audits.

**X6.3 retires this system for new work.** The driving licence module (X6) issues the licence
now: the learner permit first, the DRIVING licence after the exam. A new driver card application
is refused (``DRIVER_CARD_RETIRED``); the rows that are already there stay readable — the
licence PDF of an old card still opens, and the old table is kept.
"""

from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, calendar, events, pdf, rules, settings_store
from apps.core.bangla_calendar import format_gregorian_bn
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.core.numbering import driver_licence_no
from apps.person.enums import (
    DocumentStatus,
    DocumentType,
    LicenceStatus,
    NidVerifyStatus,
    TrainingStatus,
)
from apps.person.models import DriverLicence, DriverProfile, Person
from apps.person.services import add_document, assert_driver_eligible
from apps.workflow import engine, transitions
from apps.workflow.enums import (
    RETIRED_TYPES,
    TERMINAL_STATES,
    ApplicationKind,
    ApplicationState,
    ApplicationType,
    Channel,
    EventType,
)
from apps.workflow.models import Application
from apps.workflow.services import number_for, record_event

# X6.3: the type is retired for new work (the list is the workflow's own). The rows stay readable;
# the applications cannot be started any more (ADR-X54).


def _require_driver_profile(person) -> DriverProfile:
    profile = getattr(person, "driver_profile", None)
    if profile is None:
        raise BusinessRuleError.from_code("DRIVER_PROFILE_REQUIRED")
    return profile


def _validity_months() -> int:
    return int(settings_store.get_value("DRIVER_LICENCE_VALIDITY_MONTHS") or 12)


# Required items (``DRIVER_LICENCE_REQUIRED_ITEMS``). Every fact comes from the records; the
# caller only supplies the files it uploads now.
UPLOADS = {
    "photo_file_id": DocumentType.PHOTO,
    "training_certificate_file_id": DocumentType.TRAINING_CERT,
    "medical_certificate_file_id": DocumentType.MEDICAL,
}
_NID_VERIFIED = (NidVerifyStatus.MANUAL_VERIFIED, NidVerifyStatus.API_VERIFIED)


def _has_document(person: Any, doc_type: str) -> bool:
    return bool(
        person.documents.filter(doc_type=doc_type).exclude(status=DocumentStatus.REJECTED).exists()
    )


def _satisfied(item: str, person: Any, profile: DriverProfile, files: dict[str, File]) -> bool:
    today = timezone.localdate()
    if item == "photo":
        return bool(
            "photo_file_id" in files
            or person.photo_file_id
            or _has_document(person, DocumentType.PHOTO)
        )
    if item == "nid":
        return person.nid_verify_status in _NID_VERIFIED
    if item == "training_certificate":
        return "training_certificate_file_id" in files or _has_document(
            person, DocumentType.TRAINING_CERT
        )
    if item == "medical_certificate":
        return "medical_certificate_file_id" in files or _has_document(person, DocumentType.MEDICAL)
    if item == "brta_licence":
        expiry = profile.brta_licence_expiry
        return bool(profile.brta_licence_no) and (expiry is None or expiry >= today)
    if item == "training":
        return profile.training_status == TrainingStatus.COMPLETED
    return False  # an item nothing can prove is never satisfied


def _required_items() -> list[str]:
    return list(settings_store.get_value("DRIVER_LICENCE_REQUIRED_ITEMS") or [])


def _uploads(actor: Any, person: Any, data: dict[str, Any]) -> dict[str, File]:
    """The files sent with the request: the caller's own person-document uploads, or documents
    this person already has. Any other id is refused."""
    found: dict[str, File] = {}
    for key in UPLOADS:
        file_id = data.get(key)
        if not file_id:
            continue
        file = File.objects.filter(pk=file_id, purpose=FilePurpose.PERSON_DOC).first()
        if file is None or not (
            file.uploaded_by_id == actor.pk or person.documents.filter(file_id=file.pk).exists()
        ):
            raise BusinessRuleError.from_code("DOCUMENT_NOT_FOUND")
        found[key] = file
    return found


def _check_required_items(person: Any, profile: DriverProfile, files: dict[str, File]) -> None:
    missing = [i for i in _required_items() if not _satisfied(i, person, profile, files)]
    if missing:
        raise BusinessRuleError.from_code("REQUIRED_ITEM_MISSING", item=", ".join(missing))


def _expiry_date(issued_on: date) -> date:
    """Valid for the set number of months, ending the day before (as registrations are)."""
    from apps.compliance.services import add_months

    return add_months(issued_on, _validity_months()) - timedelta(days=1)


def _unexpired_licence(profile: DriverProfile, today: date) -> bool:
    return bool(
        DriverLicence.objects.filter(
            driver_profile=profile, status=LicenceStatus.ACTIVE, expiry_date__gte=today
        ).exists()
    )


def apply_driver_licence(
    *,
    actor: Any,
    person: Any,
    data: dict[str, Any] | None = None,
    channel: str = Channel.COUNTER,
    request: Any = None,
) -> Application:
    """Apply for a driver licence: DRAFT application, DLC number, start the officer policy.

    **X6.3: this type is retired.** The driving licence module issues the licence now. The
    refusal is neutral and the old rows stay readable (ADR-X54)."""
    if ApplicationType.DRIVER_CARD in RETIRED_TYPES:
        raise BusinessRuleError.from_code("DRIVER_CARD_RETIRED")
    data = data or {}
    _require_driver_profile(person)
    today = timezone.localdate()
    assert_driver_eligible(person, today)
    with transaction.atomic():
        # the person row first (lock order): two requests cannot both pass the checks below
        person = Person.objects.select_for_update().get(pk=person.pk)
        profile = _require_driver_profile(person)
        files = _uploads(actor, person, data)
        _check_required_items(person, profile, files)
        if _unexpired_licence(profile, today):
            raise BusinessRuleError.from_code("ACTIVE_LICENCE_EXISTS")
        if (
            Application.objects.filter(
                applicant_person=person,
                type=ApplicationType.DRIVER_CARD,
                kind=ApplicationKind.DRIVER_LICENCE,
            )
            .exclude(state__in=TERMINAL_STATES)
            .exists()
        ):
            raise BusinessRuleError.from_code("REQUEST_OPEN_EXISTS")
        for key, file in files.items():
            if not person.documents.filter(file_id=file.pk).exists():
                add_document(
                    actor=actor,
                    person=person,
                    doc_type=UPLOADS[key],
                    file_id=file.pk,
                    request=request,
                )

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
                    **{key: str(file.pk) for key, file in files.items()},
                    "application_no": app_no,
                    "driver_profile_id": str(profile.pk),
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
    """Issue the licence of an approved request: record, PDF, COLLECTED. Called by the workflow
    when the verification step finishes (``engine.complete_application``)."""
    with transaction.atomic():
        app = Application.objects.select_for_update().get(pk=application_id)
        if app.type != ApplicationType.DRIVER_CARD or app.kind != ApplicationKind.DRIVER_LICENCE:
            raise BusinessRuleError.from_code("REQUEST_TYPE_INVALID")
        if app.state != ApplicationState.REGISTERED:
            raise BusinessRuleError.from_code("APPLICATION_NOT_APPROVED")
        profile_id = ((app.form_data or {}).get("request") or {}).get("driver_profile_id")
        if not profile_id:
            raise BusinessRuleError.from_code("DRIVER_PROFILE_REQUIRED")
        profile = DriverProfile.objects.select_related("person").get(pk=profile_id)
        Person.objects.select_for_update().get(pk=profile.person_id)

        today = timezone.localdate()
        if _unexpired_licence(profile, today):
            raise BusinessRuleError.from_code("ACTIVE_LICENCE_EXISTS")
        # an old licence that ran out is closed, never deleted
        for old in DriverLicence.objects.filter(
            driver_profile=profile, status=LicenceStatus.ACTIVE
        ):
            old.status = LicenceStatus.EXPIRED
            old.stamp(actor)
            old.save()
            audit.record(
                actor=actor,
                action=AuditAction.UPDATE,
                entity="person.driver_licence",
                entity_id=old.pk,
                before={"status": LicenceStatus.ACTIVE},
                after={"status": LicenceStatus.EXPIRED},
            )

        expiry = _expiry_date(today)
        licence_no = driver_licence_no(today.year)
        person = profile.person
        file_row = pdf.render(
            "pdf/driver_licence.html",
            {
                "name_bn": person.name_bn or "",
                "name_en": person.name_en or "",
                "licence_no": licence_no,
                "driver_no": profile.driver_no,
                "issued_on_bn": format_gregorian_bn(today),
                "issued_on_en": today.strftime("%d %B %Y"),
                "expiry_on_bn": format_gregorian_bn(expiry),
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
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="person.driver_licence",
            entity_id=licence.pk,
            after={
                "licence_no": licence_no,
                "application_id": str(app.pk),
                "expiry_date": str(expiry),
                "status": LicenceStatus.ACTIVE,
            },
        )
        events.emit(
            "registration.service_done",
            payload={"application_id": app.pk, "type": app.type, "licence_no": licence_no},
            actor=actor,
        )
    return licence
