"""What a manufacturer asks for after its licence (X5.3, REVISION_X §8.1 step 10): the yearly
renewal, an additional model, or a larger quota for an approved model. All three are licence
applications (``workflow.licence_apps``: fee first, form, documents, the type's approval chain),
started by the company's own users and found by the company named in
``form_data["licence"]["organisation_id"]``. The applicant is the person who holds the company
licence (none for a licence recorded from the administrator's data, ADR-X43).

A lock on the company licence row serialises the starts, so one model licence has one open quota
request.
"""

from typing import Any

from django.db import transaction
from django.db.models import QuerySet

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.finance import payments
from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.fleet import manufacturers
from apps.fleet.enums import ModelStatus
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.licensing import selectors as licensing_selectors
from apps.licensing.enums import LicenceKind, LicenceStatus
from apps.licensing.models import Licence
from apps.workflow import licence_apps
from apps.workflow.enums import (
    LICENCE_OPEN_STATES,
    ApplicationType,
    ModelChange,
)
from apps.workflow.models import Application

RENEWAL = "RENEWAL"
KINDS = (RENEWAL, ModelChange.NEW_MODEL.value, ModelChange.QUOTA_INCREASE.value)
TYPES = (ApplicationType.MODEL_APPROVAL, ApplicationType.LICENCE_RENEWAL)


def applications(maker: Manufacturer) -> QuerySet[Application]:
    """The company's applications (model approvals and renewals of its own licence), newest
    first. A company without an organisation has none."""
    if maker.organisation_id is None:
        return Application.objects.none()
    return Application.objects.filter(
        type__in=TYPES, form_data__licence__organisation_id=str(maker.organisation_id)
    ).order_by("-created_at")


def open_applications(maker: Manufacturer) -> QuerySet[Application]:
    return applications(maker).filter(state__in=LICENCE_OPEN_STATES)


def company_licence(maker: Manufacturer) -> Licence | None:
    return licensing_selectors.manufacturer_licence(maker.organisation_id)


def model_licence(maker: Manufacturer, model_id: Any) -> Licence | None:
    """The newest MODEL licence of one of the company's models."""
    if maker.organisation_id is None:
        return None
    return (
        Licence.objects.filter(
            kind=LicenceKind.MODEL, organisation_id=maker.organisation_id, subject_id=model_id
        )
        .select_related("parent")
        .order_by("-issued_at")
        .first()
    )


def can_increase(licence: Licence, company: Licence | None) -> bool:
    """May a larger quota be asked for: a model licence of the current company licence that is
    live, or closed because its quota was used."""
    if company is None or licence.parent_id != company.pk or licence.quota_total is None:
        return False
    full = licence.status == LicenceStatus.CLOSED and licence.quota_used >= licence.quota_total
    return full or licence.status == LicenceStatus.ACTIVE


def start(
    *,
    actor: Any,
    maker: Manufacturer,
    kind: str,
    model_licence_id: Any = None,
    request: Any = None,
) -> Application:
    """A new application of the company, in APP_FEE_DUE with its fee invoice."""
    if kind not in KINDS:
        raise BusinessRuleError.from_code("APPLICATION_TYPE_INVALID")
    company = company_licence(maker)
    if company is None or maker.organisation_id is None:
        raise BusinessRuleError.from_code("MFR_NO_COMPANY_LICENCE")
    if kind == RENEWAL:
        return licence_apps.create_company_renewal(
            actor=actor,
            organisation=maker.organisation,
            licence_id=company.pk,
            request=request,
        )
    with transaction.atomic():
        company = (
            Licence.objects.select_for_update(of=("self",))
            .select_related("holder_person")
            .get(pk=company.pk)
        )
        if not manufacturers.licence_valid(maker):
            raise BusinessRuleError.from_code("MFR_COMPANY_LICENCE_INVALID")
        part: dict[str, Any] = {
            "kind": LicenceKind.MODEL.value,
            "organisation_id": str(maker.organisation_id),
            "parent_id": str(company.pk),
            "change": kind,
        }
        if kind == ModelChange.QUOTA_INCREASE:
            target = (
                Licence.objects.filter(
                    pk=model_licence_id,
                    kind=LicenceKind.MODEL,
                    organisation_id=maker.organisation_id,
                ).first()
                if model_licence_id
                else None
            )
            if target is None or not can_increase(target, company):
                raise BusinessRuleError.from_code("MFR_MODEL_LICENCE_INVALID")
            if open_applications(maker).filter(form_data__licence__target=str(target.pk)).exists():
                raise ConflictError.from_code("MFR_APPLICATION_OPEN")
            part["target"] = str(target.pk)
        return licence_apps.create_for_company(
            actor=actor,
            type=ApplicationType.MODEL_APPROVAL,
            applicant=company.holder_person,
            licence_part=part,
            request=request,
        )


def pay(
    *,
    actor: Any,
    application: Application,
    channel: str,
    return_url: str,
    idempotency_key: str = "",
    request: Any = None,
) -> Any:
    """Start paying the application's open fee invoice online."""
    due = application.invoices.filter(status__in=OPEN_INVOICE_STATUSES).order_by("created_at")
    invoice = due.first()
    if invoice is None:
        raise BusinessRuleError.from_code("INVOICE_ALREADY_PAID")
    return payments.start_online_payment(
        actor=actor,
        invoice_id=invoice.pk,
        channel=channel,
        return_url=return_url,
        idempotency_key=idempotency_key,
        request=request,
    )


def model_name_taken(maker: Manufacturer, name: str, application: Application) -> bool:
    """A model with this name already has a model licence, or another open application asks for
    it. (A model an administrator added without a licence may be applied for.)"""
    row = ApprovedModel.objects.filter(manufacturer=maker, model_name__iexact=name).first()
    approved = row if row is not None and row.status == ModelStatus.APPROVED else None
    if approved is not None and model_licence(maker, approved.pk) is not None:
        return True
    return (
        open_applications(maker)
        .filter(form_data__sections__model__model_name__iexact=name)
        .exclude(pk=application.pk)
        .exists()
    )
