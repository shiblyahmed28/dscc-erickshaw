"""Citizen Portal services: link an account to a person, update contact details and run an online
application. Business rules live in ``workflow``; this module only adds who the citizen is and the
form-fee step (docs/prompts/P3.1)."""

from datetime import date
from typing import Any

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, pii
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices as finance_invoices
from apps.finance import tax
from apps.finance.enums import FeeCode, InvoiceStatus
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import Shift
from apps.iam import contact
from apps.iam.models import User
from apps.person import nid_limits
from apps.person import services as person_services
from apps.person.enums import NidLimitKind
from apps.person.models import Person
from apps.workflow import approvals, billing, forms
from apps.workflow import services as workflow_services
from apps.workflow.enums import ApplicationState, ApplicationType, Channel
from apps.workflow.models import Application

from . import selectors

IDENTITY_FIELDS = ("name_bn", "name_en", "father_name", "mother_name", "date_of_birth", "gender")
CONTACT_FIELDS = (
    "mobile",
    "email",
    "occupation",
    "education",
    "education_other",
    "marital_status",
    "dependants_count",
    "present_address",
    "permanent_address",
    "present_ward",
    # R1.3 structured addresses
    "present_area",
    "present_area_other_text",
    "present_address_line",
    "permanent_area",
    "permanent_area_other_text",
    "permanent_ward",
    "permanent_address_line",
    "permanent_is_outside_dscc",
    "permanent_outside_text",
)
CREATE_FIELDS = (*IDENTITY_FIELDS, "spouse_name", *CONTACT_FIELDS)


def _refuse() -> BusinessRuleError:
    """One answer for every refusal, so it never tells whether the NID is registered."""
    return BusinessRuleError.from_code("PROFILE_LINK_FAILED")


def _add_account_contacts(fields: dict[str, Any], user: User) -> None:
    """A new person starts with the contacts the account proved at sign-up: without them the
    owner has no e-mail or mobile and the handover code cannot be sent (manual testing)."""
    email = user.email or ""
    if not fields.get("email") and email and not email.endswith("@" + contact.PLACEHOLDER_DOMAIN):
        fields["email"] = email
    if not fields.get("mobile") and user.phone:
        fields["mobile"] = user.phone


def link_or_create_person(
    *, user: User, nid: str, data: dict[str, Any], request: Any = None
) -> Person:
    """First profile setup. NID unknown → create the person and link it. Known, not linked to any
    account and the date of birth matches → link it (``person_link_verified`` stays False until an
    officer checks the NID copy). Linked to another account or date of birth different → the same
    neutral refusal, with nothing about the NID in it."""
    if user.person_id:
        raise BusinessRuleError.from_code("PROFILE_ALREADY_LINKED")
    normalised = pii.validate_nid(nid)  # a malformed NID is reported without echoing it
    digest = pii.nid_hash(normalised)
    fields = {k: data[k] for k in CREATE_FIELDS if k in data}
    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=user.pk)
        if locked.person_id:
            raise BusinessRuleError.from_code("PROFILE_ALREADY_LINKED")
        person = Person.objects.select_for_update().filter(nid_hash=digest).first()
        if person is None:
            _add_account_contacts(fields, locked)
            try:
                person = person_services.create_person(
                    actor=locked, nid=normalised, request=request, **fields
                )
            except BusinessRuleError as exc:
                if exc.code == "PERSON_EXISTS":  # lost a race with another sign-up: same answer
                    raise _refuse() from None
                raise
            outcome = "created"
        else:
            dob = fields.get("date_of_birth")
            taken = User.objects.filter(person=person).exists()
            if taken or dob is None or _as_date(dob) != person.date_of_birth:
                raise _refuse()
            outcome = "linked"
        locked.person = person
        locked.person_link_verified = False
        try:
            locked.save(update_fields=["person", "person_link_verified"])
        except IntegrityError:  # two accounts raced for the same person
            raise _refuse() from None
        audit.record(
            actor=locked,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=locked.pk,
            after={"person_id": str(person.pk), "link": outcome, "verified": False},
            request=request,
        )
    user.person = person
    user.person_link_verified = False
    return person


def _as_date(value: Any) -> date | None:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def identity_locked(user: User) -> bool:
    return bool(user.person_id) and selectors.person_has_submitted(user.person_id)


def update_profile(*, user: User, data: dict[str, Any], request: Any = None) -> Person:
    """Contact details always; identity details (names, parents, date of birth, gender) only until
    the first application is submitted. The NID itself is never changed here."""
    if not user.person_id:
        raise BusinessRuleError.from_code("PROFILE_INCOMPLETE")
    person = Person.objects.get(pk=user.person_id)
    changes = {k: v for k, v in data.items() if k in (*CONTACT_FIELDS, *IDENTITY_FIELDS)}
    if identity_locked(user):
        for key in IDENTITY_FIELDS:
            if key in changes and changes[key] != getattr(person, key):
                raise BusinessRuleError.from_code("PROFILE_IDENTITY_LOCKED")
            changes.pop(key, None)
    return person_services.update_person(actor=user, person=person, request=request, **changes)


# ------------------------------------------------------------------ online application


def _require_profile(user: User) -> None:
    if not user.person_id:
        raise BusinessRuleError.from_code("PROFILE_INCOMPLETE")


def _default_basic(person: Person, data: dict[str, Any] | None) -> dict[str, Any]:
    """The basic details of the form: what the profile knows, overridden by what was typed."""
    base = {
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "mobile": person.mobile or "",
        "email": person.email or "",
    }
    return {**base, **{k: v for k, v in (data or {}).items() if v}}


def start_online_draft(
    *, user: User, type: str, basic: dict[str, Any] | None = None, request: Any = None
) -> Application:
    """Save the basic details and raise the form-fee invoice (W5.2). The number comes when the
    citizen pays (or at once when no form fee is active)."""
    _require_profile(user)
    person = Person.objects.get(pk=str(user.person_id))
    # refused before the form is paid for, as the licences are; the submit checks again (B-104)
    limit = nid_limits.NidLimitService.check(person, NidLimitKind.ERICKSHAW)
    if limit.blocks:
        raise limit.refusal(citizen=True)
    app = workflow_services.start_draft(
        actor=user,
        type=type,
        channel=Channel.ONLINE,
        basic=_default_basic(person, basic),
        applicant=person,
        request=request,
    )
    return Application.objects.get(pk=app.pk)


def update_basic(
    *, user: User, application: Application, basic: dict[str, Any], request: Any = None
) -> Application:
    return forms.update_basic(actor=user, application=application, basic=basic, request=request)


def save_online_step(
    *, user: User, application: Application, step: str, data: dict[str, Any], request: Any = None
) -> tuple[Application, Any]:
    return workflow_services.save_step(
        actor=user,
        application=application,
        step=step,
        data={} if step == "owner" else data,  # whatever is sent for the owner is ignored
        request=request,
    )


def form_fee_due(app: Application | None = None) -> str | None:
    """What the form costs today (or what its invoice says), as text; None when no fee is active."""
    if app is None:
        try:
            return f"{tax.quote_lines([(FeeCode.FORM, 1)]).total:.2f}"
        except BusinessRuleError:
            return None
    invoice = billing.form_invoice(app)
    if invoice is not None:
        return f"{invoice.total:.2f}"
    lines = billing.application_lines(app)
    return f"{tax.quote_lines(lines).total:.2f}" if lines else None


def form_fee_breakdown(app: Application) -> dict[str, Any] | None:
    """Base, VAT, Tax and the total payable for the form: from its invoice when it has one, else
    priced today (R4.1). None when nothing is due."""
    invoice = billing.form_invoice(app)
    if invoice is not None:
        return tax.invoice_summary(invoice)
    lines = billing.application_lines(app)
    return tax.quote_lines(lines).as_dict() if lines else None


def confirm_online(*, user: User, application: Application, request: Any = None) -> Application:
    """Every step valid: submit Form-1. The fees that follow (fitness, registration) are raised
    by their own stages, so nothing is paid here."""
    return workflow_services.submit_application(
        actor=user, application=application, request=request
    )


def mock_pay_form_fee(*, user: User, application: Application, request: Any = None) -> Application:
    """Development stand-in for the payment gateway: pays the form-fee invoice with a fake
    reference; the paid hook issues the application number. Refused outside
    ``PAYMENT_MODE=mock`` (the view answers 404 first)."""
    if settings.PAYMENT_MODE != "mock":
        raise BusinessRuleError.from_code("FORM_FEE_NOT_DUE", data={"mode": settings.PAYMENT_MODE})
    # no application lock here: the payment locks the invoice and its hook then locks the
    # application, so locking in the other order could deadlock; an invoice is paid only once
    current = Application.objects.get(pk=application.pk)
    invoice = billing.form_invoice(current)
    if invoice is None or current.state != ApplicationState.DRAFT:
        raise BusinessRuleError.from_code("FORM_FEE_NOT_DUE")
    if invoice.status != InvoiceStatus.PAID:
        finance_invoices.mock_pay(actor=user, invoice_id=invoice.pk, request=request)
    return Application.objects.get(pk=application.pk)


WITHDRAWABLE = (
    ApplicationState.DRAFT,
    ApplicationState.FORM_BOUGHT,
    ApplicationState.FITNESS_FEE_DUE,
    # a failed inspection: the applicant may give up (frees the chassis and the NID-limit slot)
    ApplicationState.FITNESS_FAILED,
)


def can_withdraw(application: Application) -> bool:
    """May the owner give this application up now? In the states above, and a fitness renewal
    whose countersign was refused (its certificate is revoked, nothing waits for the Traffic
    Division, and re-inspection may be off): without this it would stay open for ever (W6 audit)."""
    if application.state in WITHDRAWABLE:
        return True
    if (
        application.type == ApplicationType.FITNESS_RENEWAL
        and application.state == ApplicationState.AWAITING_COUNTERSIGN
        and application.vehicle_id
    ):
        from apps.compliance import selectors as compliance_selectors

        return (
            compliance_selectors.pending_application_certificate(
                application.vehicle_id, application.pk
            )
            is None
        )
    return False


def withdraw(
    *, user: User, application: Application, reason: str, request: Any = None
) -> Application:
    """A draft (also one waiting for its form fee), submitted but before any fee after the form
    was paid, after a failed inspection (W5.1), or a renewal whose countersign was refused."""
    if not can_withdraw(application):
        raise BusinessRuleError.from_code("WITHDRAW_NOT_ALLOWED")
    return workflow_services.withdraw_draft(
        actor=user,
        application=application,
        reason=reason,
        request=request,
        allowed=(*WITHDRAWABLE, ApplicationState.AWAITING_COUNTERSIGN),
    )


# ----------------------------------------------------------- questions and corrections (P3.2)


def _own_files(user: User, file_ids: list[Any], purpose: str) -> list[Any]:
    """Only files the citizen uploaded themselves may be attached."""
    from apps.core.models import File

    ids = [str(i) for i in file_ids]
    found = set(
        str(pk)
        for pk in File.objects.filter(pk__in=ids, uploaded_by=user, purpose=purpose).values_list(
            "pk", flat=True
        )
    )
    if found != set(ids):
        raise BusinessRuleError.from_code("DOCUMENT_FILE_INVALID")
    return file_ids


def answer_clarification(
    *,
    user: User,
    application: Application,
    clarification_id: Any,
    answer: str,
    file_ids: list[Any],
    request: Any = None,
) -> Any:
    item = application.clarifications.filter(pk=clarification_id, answered_at__isnull=True).first()
    if item is None:
        raise BusinessRuleError.from_code("CLARIFICATION_NOT_FOUND")
    files = _own_files(user, file_ids, "APPLICATION_DOC")
    return approvals.answer_clarification(
        actor=user, clarification=item, answer=answer, file_ids=files, request=request
    )


def add_document(
    *, user: User, application: Application, doc_type: str, file_id: Any, subtype: str = ""
) -> Any:
    _own_files(user, [file_id], "APPLICATION_DOC")
    return approvals.add_document(
        actor=user, application=application, doc_type=doc_type, file_id=file_id, subtype=subtype
    )


def resubmit(
    *, user: User, application: Application, note: str, request: Any = None
) -> Application:
    return approvals.resubmit(actor=user, application=application, note=note, request=request)


def vehicle_drivers(registration: Any) -> list[dict[str, Any]]:
    """Who drives the vehicle today: names and shifts only."""
    return [
        {
            "person_id": a.driver_person_id,
            "name_bn": a.driver_person.name_bn,
            "name_en": a.driver_person.name_en,
            "shift": a.shift,
        }
        for a in fleet_selectors.current_drivers(registration.vehicle, timezone.localdate())
    ]


# what a refusal would tell the asker about the person behind the NID they typed
_ABOUT_THE_BUYER = (
    "TRANSFER_NEW_OWNER_NOT_FOUND",
    "NID_LIMIT_EXCEEDED",
    "NID_HUB_UNAVAILABLE",
    "PERSON_TOO_YOUNG_OWNER",
)


def registration_request(
    *, user: User, registration: Any, type: str, data: dict[str, str], request: Any = None
) -> Application:
    """A transfer, duplicate or cancellation the owner asks for in the portal. Naming a buyer by
    NID gets one neutral refusal, whatever the reason."""
    from apps.workflow import requests as workflow_requests

    try:
        return workflow_requests.create_request(
            actor=user,
            type=type,
            registration=registration,
            data=data,
            channel="ONLINE",
            request=request,
        )
    except BusinessRuleError as err:
        if type == "TRANSFER" and err.code in _ABOUT_THE_BUYER:
            raise BusinessRuleError.from_code("TRANSFER_NEW_OWNER_REFUSED") from None
        raise


# a removal names a person id: whether it exists or drives the vehicle must not show
_ABOUT_A_DRIVER = {"PERSON_NOT_FOUND", "DRIVER_CHANGE_NOT_ASSIGNED"}


def _neutral() -> BusinessRuleError:
    from apps.workflow import steps

    answer = steps.neutral_issue()
    return BusinessRuleError(answer["code"], answer["message_bn"], answer["message_en"])


def service_request(
    *,
    user: User,
    registration: Any,
    type: str,
    payload: dict[str, Any],
    files: dict[str, Any],
    request: Any = None,
) -> Application:
    """A service the owner asks for in the portal. A new driver is named by NID: the portal never
    searches people and never accepts a person id for someone to add. The NID is used for the
    exact match and not stored on the request."""
    from apps.person import selectors as person_selectors
    from apps.workflow import service_requests

    nid = payload.pop("driver_nid", None)
    action = str(payload.get("action", "")).upper()
    adding = type == "DRIVER_CHANGE" and action == "ADD"
    if adding:
        payload.pop("driver_person_id", None)
        # what does not depend on the person is explained first; after the NID lookup every
        # refusal is the same one, or the portal would tell whether an NID is on record (M4)
        shift = str(payload.get("shift", "")).upper()
        if shift not in dict(Shift.choices):
            raise BusinessRuleError.from_code("DRIVER_CHANGE_INVALID_SHIFT")
        service_requests.assert_driver_can_be_added(
            actor=user, reg=registration, shift=shift, channel="ONLINE"
        )
        driver = person_selectors.lookup_by_nid(str(nid)) if nid else None
        if driver is None:
            raise _neutral()
        payload["driver_person_id"] = str(driver.pk)
    try:
        return service_requests.create_service_request(
            actor=user,
            type=type,
            registration=registration,
            data=payload,
            files=files,
            channel="ONLINE",
            request=request,
        )
    except BusinessRuleError as err:
        if adding or (type == "DRIVER_CHANGE" and err.code in _ABOUT_A_DRIVER):
            raise _neutral() from None
        raise
