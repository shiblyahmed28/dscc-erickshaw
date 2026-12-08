"""Issue of a manufacturer licence (X5.2, REVISION_X §8.1 steps 10 and 11, ADR-X42).

One transaction makes everything: the company's organisation and manufacturer record with its seat
count, the MANUFACTURER licence, the approved model with its MODEL licence and quota, the finished
ISSUE stage and the company's ``manufacturer_admin`` login. It is idempotent: an application that
has its company licence returns it.

``MFR_ISSUE_STEP_ENABLED`` on: a paid application waits for an officer with
``manufacturer.issue_licence``. Off: a task issues it after the payment is committed; if it cannot
(the login e-mail is taken, say), the application waits and the officers are told. An officer can
always issue a waiting application.

The quota is the one the committee's chair set; an application whose chain never asked for one (an
older chain, or one an administrator made without a committee) gets it from the issuing officer.

The licence fee must still stand: a reversed or refunded payment stops the issue.

Lock order: invoices → application → company licence (``licensing.issue``) → number sequences.
"""

import logging
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet import manufacturers
from apps.fleet import services as fleet_services
from apps.fleet.enums import ManufacturerStatus
from apps.fleet.models import Manufacturer
from apps.iam.exceptions import ServiceUnavailable
from apps.iam.models import User
from apps.iam.services import organisations
from apps.iam.services import users as user_services
from apps.licensing import committees
from apps.licensing import services as licensing
from apps.licensing.enums import LicenceKind, VoteChoice
from apps.licensing.models import CommitteeRound, Licence
from apps.workflow import engine, licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType, StageKind, StepStatus
from apps.workflow.models import Application, ApplicationStep

logger = logging.getLogger(__name__)

ISSUE = "manufacturer.issue_licence"
TYPE = ApplicationType.MANUFACTURER_LICENCE
ACTION = "ISSUE_LICENCE"


def waiting_step(app: Application) -> ApplicationStep | None:
    """The open ISSUE stage of an application that waits for its licence."""
    if app.state != ApplicationState.AWAITING_ISSUE:
        return None
    return app.workflow_steps.filter(
        stage_kind=StageKind.SYSTEM, system_action=ACTION, status=StepStatus.ACTIVE
    ).first()


def company_licence(app: Application) -> Licence | None:
    return Licence.objects.filter(source_application=app, kind=LicenceKind.MANUFACTURER).first()


def committee_quota(app: Application) -> int | None:
    row = (
        CommitteeRound.objects.filter(
            application=app, decision=VoteChoice.APPROVE, quota__isnull=False
        )
        .order_by("-number")
        .first()
    )
    return row.quota if row else None


def _section(app: Application, name: str) -> dict[str, Any]:
    return dict(((app.form_data or {}).get("sections") or {}).get(name) or {})


def email_in_use(email: str) -> bool:
    return User.objects.filter(email__iexact=email.strip()).exists()


def _contact_usable(email: str) -> bool:
    try:
        return bool(email) and not user_services.login_exists(email)
    except ServiceUnavailable:  # the issue itself asks Keycloak again
        return bool(email) and not email_in_use(email)


def _login_email(company: dict[str, Any], asked: str) -> str:
    """The company contact address. The officer may give another one only to correct an address
    that cannot be used (ADR-X42): whoever receives the link holds the company's account."""
    contact = str(company.get("contact_email", "")).strip().lower()
    email = (asked or contact).strip().lower()
    if email != contact and contact and not user_services.login_exists(contact):
        raise BusinessRuleError.from_code("MFR_LOGIN_EMAIL_FIXED")
    if not email or email_in_use(email):
        raise ConflictError.from_code("MFR_LOGIN_EMAIL_TAKEN")
    return email


def _assert_fee_stands(app: Application, invoices: list[Invoice]) -> None:
    """A licence fee payment reversed or refunded after it moved the application on."""
    fee = licence_apps.LICENCE_FEE[TYPE]
    owed = [
        i
        for i in invoices
        if i.status not in (InvoiceStatus.PAID, InvoiceStatus.CANCELLED)
        and i.lines.filter(code=fee).exists()
    ]
    if owed:
        raise ConflictError.from_code("MFR_FEE_NOT_PAID")


def preview(app: Application) -> dict[str, Any]:
    """What the issuing officer sees before issuing."""
    company, model = _section(app, "company"), _section(app, "model")
    email = str(company.get("contact_email", "")).strip().lower()
    return {
        "waiting": waiting_step(app) is not None,
        "issued": company_licence(app) is not None,
        "company_bn": company.get("name_bn", ""),
        "company_en": company.get("name_en", ""),
        "model_name": model.get("model_name", ""),
        "seats": model.get("seats"),
        "quota": committee_quota(app),
        "login_email": email,
        "email_usable": _contact_usable(email),
    }


@transaction.atomic
def issue_licence(
    *,
    actor: Any,
    application: Application,
    login_email: str = "",
    quota: int | None = None,
    request: Any = None,
) -> Licence:
    """Make the company, its two licences and its login; returns the company licence."""
    # lock order of the payments: invoice, then application (a reversal waits for us, or we for it)
    invoices = list(
        Invoice.objects.select_for_update().filter(application_id=application.pk).order_by("pk")
    )
    app = (
        Application.objects.select_for_update(of=("self",))
        .select_related("applicant_person")
        .get(pk=application.pk)
    )
    if app.type != TYPE:
        raise ConflictError.from_code("MFR_ISSUE_NOT_WAITING")
    made = company_licence(app)
    if made is not None:
        return made
    step = waiting_step(app)
    if step is None:
        raise ConflictError.from_code("MFR_ISSUE_NOT_WAITING")
    _assert_fee_stands(app, invoices)
    licence_apps.assert_fees_stand(app)  # the application fee too (X10.3 audit, X3.2)
    company, model = _section(app, "company"), _section(app, "model")
    if not company or not model:
        raise BusinessRuleError.from_code("MFR_FORM_INCOMPLETE", data={"sections": []})

    number = committee_quota(app)
    if number is None:
        if quota is None or not 1 <= quota <= committees.MAX_QUOTA:
            raise BusinessRuleError.from_code("MFR_QUOTA_REQUIRED")
        number = quota
    elif quota is not None and quota != number:
        raise BusinessRuleError.from_code("MFR_QUOTA_FIXED", quota=number)

    email = _login_email(company, login_email)

    officer = actor if getattr(actor, "pk", None) else None
    organisation = organisations.create_manufacturer_organisation(
        actor=officer,
        code=company["name_en"],
        name_bn=company["name_bn"],
        name_en=company["name_en"],
    )
    maker = Manufacturer(
        name_bn=company["name_bn"],
        name_en=company["name_en"],
        phone=company.get("contact_mobile", ""),
        email=company.get("contact_email", ""),
        contact_person=company.get("contact_name", ""),
        address=company.get("factory_address", ""),
        status=ManufacturerStatus.ACTIVE,
        organisation=organisation,
    )
    maker.stamp(officer)
    maker.save()
    manufacturers.set_capacities(
        actor=officer, manufacturer=maker, seats=[model["seats"]], request=request
    )
    licence = licensing.issue(
        actor=officer,
        kind=LicenceKind.MANUFACTURER,
        holder_person=app.applicant_person,
        organisation=organisation,
        subject=maker,
        source_application=app,
        request=request,
    )
    # the mirror on the manufacturer row (ADR-X31); the licence number is also its file code
    maker.licence_no = licence.licence_no
    maker.licence_valid_to = licence.valid_until
    maker.code = licence.licence_no[: Manufacturer._meta.get_field("code").max_length]
    maker.save(update_fields=["licence_no", "licence_valid_to", "code", "updated_at"])
    audit.record(
        actor=officer,
        action=AuditAction.CONFIG_CHANGE,
        entity="fleet.manufacturer",
        entity_id=maker.pk,
        after=audit.snapshot(
            maker,
            (*fleet_services.MANUFACTURER_FIELDS, "status", "is_active", "organisation_id"),
        ),
        request=request,
    )
    approved = fleet_services.create_model(
        actor=officer,
        manufacturer_id=maker.pk,
        passenger_capacity=model["seats"],
        model_name=model["model_name"],
        approved_on=timezone.localdate(),
        request=request,
    )
    licensing.issue(
        actor=officer,
        kind=LicenceKind.MODEL,
        holder_person=app.applicant_person,
        organisation=organisation,
        subject=approved,
        parent=licence,
        quota_total=number,
        source_application=app,
        request=request,
    )

    app.form_data = {
        **(app.form_data or {}),
        "issue": {"login_email": email, "manufacturer_id": str(maker.pk)},
    }
    app.stamp(officer)
    app.save(update_fields=["form_data", "updated_at", "updated_by"])
    engine.complete_system_step(app=app, code=step.code, actor=officer)
    audit.record(
        actor=officer,
        action=AuditAction.ISSUE,
        entity="workflow.application",
        entity_id=app.pk,
        before={"state": ApplicationState.AWAITING_ISSUE},
        after={
            "state": app.state,
            "licence_no": licence.licence_no,
            "manufacturer": str(maker.pk),
            "quota": number,
            "login_email": email,
            "automatic": officer is None,
        },
        request=request,
    )
    events.emit(  # sent after the commit
        "manufacturer.licence_issued",
        payload={"application_id": str(app.pk), "licence": str(licence.pk)},
        actor=officer,
    )
    # last: nothing after the account may fail (see ``create_company_admin``)
    user_services.create_company_admin(
        actor=officer,
        organisation=organisation,
        email=email,
        full_name=company.get("contact_name") or company["name_en"],
        phone=company.get("contact_mobile", ""),
    )
    return licence


def on_issue_stage(app: Application, step: ApplicationStep, actor: Any) -> bool:
    """The ISSUE stage opened (the fee is paid). It never finishes here: the records, the account
    and its e-mail are made by ``issue_licence`` in a transaction of their own."""
    from . import tasks

    officer = actor if getattr(actor, "pk", None) else None
    if settings_store.get_value("MFR_ISSUE_STEP_ENABLED"):
        events.emit(
            "manufacturer.awaiting_issue", payload={"application_id": str(app.pk)}, actor=officer
        )
    else:
        app_id = str(app.pk)

        def queue() -> None:
            try:
                tasks.issue_licence.delay(app_id)
            except Exception:  # the payment stands; the officers can issue it
                logger.exception("could not queue the issue of application %s", app_id)
                events.emit("manufacturer.awaiting_issue", payload={"application_id": app_id})

        transaction.on_commit(queue, robust=True)
    return False


def on_decision(app: Application, round_: CommitteeRound, actor: Any) -> None:
    """The applicant is told of a refusal or a return, and of the final approval with the fee."""
    if round_.decision != VoteChoice.APPROVE or committees.needs_quota(round_):
        events.emit(
            "manufacturer.decided",
            payload={"application_id": str(app.pk), "decision": round_.decision},
            actor=actor,
        )
    if app.state == ApplicationState.LICENCE_FEE_DUE:
        events.emit("manufacturer.fee_due", payload={"application_id": str(app.pk)}, actor=actor)
