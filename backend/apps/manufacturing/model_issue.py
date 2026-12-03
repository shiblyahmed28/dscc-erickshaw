"""The ISSUE stage of a company's model approval (X5.3): a new MODEL licence with the quota the
committee's chair set, or that number added to an approved model's quota. It runs inside the
chair's decision, so a company licence that stopped being valid refuses the approval. A
MODEL_APPROVAL that a company did not start is issued like any other licence type."""

from typing import Any

from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.fleet import manufacturers
from apps.fleet import services as fleet_services
from apps.fleet.enums import ModelStatus
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.licensing import application_issue
from apps.licensing import services as licensing
from apps.licensing.enums import LicenceKind, VoteChoice
from apps.licensing.models import Licence
from apps.workflow.enums import ModelChange
from apps.workflow.models import Application, ApplicationStep

from . import company_apps, issue


def _approved_model(
    actor: Any, maker: Manufacturer, section: dict[str, Any], app: Application
) -> ApprovedModel:
    """The model row of the application: a new one, or the one of this name that has no licence
    yet (added by an administrator, or left over from before X5.3)."""
    name, seats = section["model_name"], section["seats"]
    row = (
        ApprovedModel.objects.select_for_update()
        .filter(manufacturer=maker, model_name__iexact=name)
        .first()
    )
    if row is None:
        return fleet_services.create_model(
            actor=actor,
            manufacturer_id=maker.pk,
            passenger_capacity=seats,
            model_name=name,
            approved_on=timezone.localdate(),
        )
    licensed = company_apps.model_licence(maker, row.pk) is not None
    if licensed or (row.status == ModelStatus.APPROVED and row.passenger_capacity != seats):
        raise BusinessRuleError.from_code("MFR_MODEL_NAME_TAKEN")
    before = {"status": row.status, "seats": row.passenger_capacity}
    row.status = ModelStatus.APPROVED
    row.passenger_capacity = seats
    row.approved_on = row.approved_on or timezone.localdate()
    row.stamp(actor)
    row.save()
    audit.record(
        actor=actor,
        action=AuditAction.APPROVE,
        entity="fleet.approved_model",
        entity_id=row.pk,
        before=before,
        after={"status": row.status, "seats": seats, "application": str(app.pk)},
    )
    return row


def _licensed_maker(part: dict[str, Any]) -> Manufacturer:
    """The company, which must still be able to build: licence valid and not suspended."""
    maker = Manufacturer.objects.filter(
        organisation_id=part["organisation_id"], is_active=True
    ).first()
    if maker is None or not manufacturers.licence_valid(maker):
        raise BusinessRuleError.from_code("MFR_COMPANY_LICENCE_INVALID")
    return maker


def _new_model(actor: Any, app: Application, part: dict[str, Any], quota: int) -> Licence:
    made = Licence.objects.filter(source_application=app, kind=LicenceKind.MODEL).first()
    if made is not None:
        return made
    parent = Licence.objects.select_for_update().get(pk=part["parent_id"])
    maker = _licensed_maker(part)
    section = dict(((app.form_data or {}).get("sections") or {}).get("model") or {})
    if not section:
        raise BusinessRuleError.from_code("MFR_FORM_INCOMPLETE", data={"sections": ["model"]})
    if section["seats"] not in manufacturers.allowed_seats(maker):
        raise BusinessRuleError.from_code("SEATS_NOT_ALLOWED", seats=section["seats"])
    model = _approved_model(actor, maker, section, app)
    return licensing.issue(
        actor=actor,
        kind=LicenceKind.MODEL,
        holder_person=parent.holder_person,
        organisation=parent.organisation,
        subject=model,
        parent=parent,
        quota_total=quota,
        source_application=app,
    )


def on_issue_stage(app: Application, step: ApplicationStep, actor: Any) -> bool:
    part = dict((app.form_data or {}).get("licence") or {})
    change = part.get("change")
    if not change:
        application_issue.issue_for_application(app, actor)
        return True
    officer = actor if getattr(actor, "pk", None) else None
    quota = issue.committee_quota(app)
    if quota is None:
        raise BusinessRuleError.from_code("COMMITTEE_QUOTA_REQUIRED")
    if change == ModelChange.QUOTA_INCREASE:
        _licensed_maker(part)
        licence = licensing.raise_quota(
            actor=officer, licence=part["target"], count=quota, application=app
        )
    else:
        licence = _new_model(officer, app, part, quota)
    events.emit(  # sent after the commit
        "manufacturer.model_licensed",
        payload={"application_id": str(app.pk), "licence": str(licence.pk), "count": quota},
        actor=officer,
    )
    return True


def on_decision(app: Application, round_: Any, actor: Any) -> None:
    """The company is told of a refusal or a return (the approval is told by the issue)."""
    if round_.decision != VoteChoice.APPROVE:
        events.emit(
            "manufacturer.model_decided",
            payload={"application_id": str(app.pk), "decision": round_.decision},
            actor=actor,
        )
