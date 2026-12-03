"""The form of a company's model approval (X5.3). A new model has the section ``model``, with the
same fields and checks as in the manufacturer licence application (``application_form``); a quota
increase has the section ``quota``. A MODEL_APPROVAL that a company did not start keeps its
sections as plain data."""

from typing import Any

from rest_framework import serializers as s

from apps.core.exceptions import BusinessRuleError
from apps.fleet import manufacturers
from apps.fleet.models import Manufacturer
from apps.licensing import committees
from apps.workflow.enums import ModelChange

from . import application_form, company_apps


class QuotaSection(s.Serializer[Any]):
    requested = s.IntegerField(min_value=1, max_value=committees.MAX_QUOTA)
    reason = s.CharField(max_length=500, required=False, allow_blank=True)


def _change(app: Any) -> str:
    return str(((app.form_data or {}).get("licence") or {}).get("change") or "")


def _section_of(change: str) -> str:
    return "quota" if change == ModelChange.QUOTA_INCREASE else "model"


def _maker(app: Any) -> Manufacturer:
    organisation = ((app.form_data or {}).get("licence") or {}).get("organisation_id")
    maker = (
        Manufacturer.objects.filter(organisation_id=organisation, is_active=True).first()
        if organisation
        else None
    )
    if maker is None:
        raise BusinessRuleError.from_code("MFR_NO_COMPANY_LICENCE")
    return maker


def _clean_one(change: str, data: dict[str, Any], app: Any, *, complete: bool) -> dict[str, Any]:
    if change == ModelChange.QUOTA_INCREASE:
        serializer = QuotaSection(data=data, partial=not complete)
        if not serializer.is_valid():
            raise BusinessRuleError.from_code(
                "MFR_FORM_INVALID",
                data={"fields": sorted(f"quota.{name}" for name in serializer.errors)},
            )
        return dict(serializer.validated_data)
    out = application_form.clean_model(data, complete=complete)
    maker = _maker(app)
    seats = out.get("seats")
    if seats is not None and seats not in manufacturers.allowed_seats(maker):
        raise BusinessRuleError.from_code("SEATS_NOT_ALLOWED", seats=seats)
    name = out.get("model_name")
    if name and company_apps.model_name_taken(maker, name, app):
        raise BusinessRuleError.from_code(
            "MFR_MODEL_NAME_TAKEN", data={"fields": ["model.model_name"]}
        )
    return out


def clean_sections(sections: dict[str, Any], app: Any) -> dict[str, Any]:
    change = _change(app)
    if not change:
        return sections
    allowed = _section_of(change)
    unknown = sorted(set(sections) - {allowed})
    if unknown:
        raise BusinessRuleError.from_code("MFR_FORM_INVALID", data={"fields": unknown})
    return {name: _clean_one(change, data, app, complete=False) for name, data in sections.items()}


def check_complete(sections: dict[str, Any], app: Any) -> None:
    change = _change(app)
    if not change:
        return
    name = _section_of(change)
    if not sections.get(name):
        raise BusinessRuleError.from_code("MFR_FORM_INCOMPLETE", data={"sections": [name]})
    data = {k: v for k, v in sections[name].items() if k != "speedometer"}  # the server's copy
    _clean_one(change, data, app, complete=True)
