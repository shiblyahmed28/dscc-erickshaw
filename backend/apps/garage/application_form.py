"""The garage and charging point licence application form (X7.1).

One application covers a garage **and/or** a charging point (REVISION_X §8.4). The applicant
ticks what they want in the ``request`` section; the rest of the form follows the ticks: the
charging facts are asked only when ``wants_charging`` is ticked, the garage facts only when
``wants_garage`` is.

The sections of ``Application.form_data["sections"]``:

``request``
    what the applicant wants (``wants_garage``, ``wants_charging``) and who the premises belong
    to (own or rent; Rule 11(3)).
``premises``
    where the premises are: the map pin, the ward (detected from the pin, an override allowed
    with a reason), the address and the area.
``garage``
    the garage facts: capacity in e-rickshaws and the trade licence.
``charging``
    the charging facts: the chargers (count, power in kW, type), the legal electricity connection
    and the meter number (Rule 11(7)), solar and net metering (Rule 11(5)) and the Government
    approval for a charging station (Rule 11(6)).
``safety``
    the fire safety (extinguishers, exits) and the battery storage and disposal (Rules 14-15).

``clean_sections`` runs at every save: a section may be saved half filled, but what is in it must
be right. ``check_complete`` runs at submit and at resubmit: every section the ticks ask for,
every required field, and the documents the settings ask for.
"""

from decimal import Decimal
from typing import Any

from rest_framework import serializers as s

from apps.core.exceptions import BusinessRuleError
from apps.geo import place_services

from .enums import ChargerType, OwnershipBasis

SECTIONS = ("request", "premises", "garage", "charging", "safety")

# the sections each tick asks for (X7.1: the charging fields are required only when the
# charging point is ticked)
SECTIONS_OF_WANTS: dict[str, tuple[str, ...]] = {
    "wants_garage": ("premises", "garage", "safety"),
    "wants_charging": ("premises", "charging", "safety"),
}

# how many chargers one section may declare (a form is data, not a spreadsheet)
MAX_CHARGERS = 100


def _text(length: int = 200, **kw: Any) -> s.CharField:
    return s.CharField(max_length=length, **kw)


class RequestSection(s.Serializer[Any]):
    """What the applicant wants and how they hold the premises."""

    wants_garage = s.BooleanField(required=False, default=False)
    wants_charging = s.BooleanField(required=False, default=False)
    ownership = s.ChoiceField(choices=OwnershipBasis.choices)
    ownership_document_no = _text(60)


class PremisesSection(s.Serializer[Any]):
    """Where the premises are: the pin, the ward, the address and the area."""

    name_bn = _text(150)
    name_en = _text(150)
    lat = s.FloatField(min_value=-90, max_value=90)
    lon = s.FloatField(min_value=-180, max_value=180)
    ward_id = s.UUIDField(required=False, allow_null=True)
    ward_override_reason = _text(300, required=False, allow_blank=True)
    address = _text(500)
    area = _text(150, required=False, allow_blank=True)
    address_line = _text(200, required=False, allow_blank=True)


class GarageSection(s.Serializer[Any]):
    """The garage facts: how many e-rickshaws it holds and its trade licence."""

    capacity = s.IntegerField(min_value=1, max_value=10_000)  # 0 would read as "no limit"
    trade_licence_no = _text(60)


class ChargingSection(s.Serializer[Any]):
    """The charging facts (Rule 11(5), (6) and (7))."""

    charger_count = s.IntegerField(min_value=1, max_value=MAX_CHARGERS)
    charger_power_kw = s.DecimalField(max_digits=7, decimal_places=2, min_value=Decimal("0.01"))
    charger_type = s.ChoiceField(choices=ChargerType.choices)
    has_electricity_connection = s.BooleanField(required=False, default=False)
    # these two are required with a legal connection (``_charging``); the approval number never
    # is: its paper is the setting's business (X11, I-45)
    electricity_meter_no = _text(60, required=False, allow_blank=True, default="")
    electricity_provider = _text(150, required=False, allow_blank=True, default="")
    uses_solar = s.BooleanField(required=False, default=False)
    has_net_metering = s.BooleanField(required=False, default=False)
    government_approval_no = _text(60, required=False, allow_blank=True, default="")


class SafetySection(s.Serializer[Any]):
    """The fire safety and the battery storage and disposal (Rules 14-15)."""

    has_fire_extinguishers = s.BooleanField(required=False, default=False)
    fire_extinguisher_count = s.IntegerField(min_value=0, max_value=1_000, required=False)
    has_emergency_exit = s.BooleanField(required=False, default=False)
    battery_storage_arrangement = _text(300)
    battery_disposal_arrangement = _text(300)


def _invalid(errors: Any) -> BusinessRuleError:
    """One refusal naming the fields that are wrong (``data.fields``), never their values."""
    names: list[str] = []

    def walk(prefix: str, node: Any) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                walk(f"{prefix}.{key}" if prefix else str(key), value)
        elif isinstance(node, list) and any(isinstance(v, dict) for v in node):
            for index, value in enumerate(node):
                walk(f"{prefix}.{index}", value)
        elif node:
            names.append(prefix)

    walk("", errors)
    return BusinessRuleError.from_code("GAR_FORM_INVALID", data={"fields": sorted(names)})


def _validated(serializer: s.Serializer[Any], section: str) -> Any:
    if not serializer.is_valid():
        raise _invalid({section: serializer.errors})
    return serializer.validated_data


def _plain(data: dict[str, Any]) -> dict[str, Any]:
    """JSON-safe: a decimal is kept as its text, never a float."""
    return {k: str(v) if isinstance(v, Decimal) else v for k, v in data.items()}


def _request(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    out = dict(_validated(RequestSection(data=data, partial=not complete), "request"))
    wants_garage = bool(out.get("wants_garage"))
    wants_charging = bool(out.get("wants_charging"))
    if complete and not (wants_garage or wants_charging):
        # at least one tick: an application for neither is not an application (the prompt's test)
        raise BusinessRuleError.from_code("GAR_NO_LICENCE_KIND_REQUESTED")
    out["wants_garage"] = wants_garage
    out["wants_charging"] = wants_charging
    return out


def _premises(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    """The premises: the pin must be a real point inside the city, and the ward must be the
    detected one unless the applicant gives a reason for the override."""
    out = dict(_validated(PremisesSection(data=data, partial=not complete), "premises"))
    lat, lon = out.get("lat"), out.get("lon")
    if lat is not None and lon is not None:
        try:
            point = place_services.make_point(lon, lat)
        except BusinessRuleError:
            raise _invalid({"premises": {"lat": ["invalid"], "lon": ["invalid"]}}) from None
        # the ward comes from the pin; a different ward needs a reason (an audited override)
        ward_id = out.get("ward_id")
        reason = str(out.get("ward_override_reason") or "")
        try:
            ward, extra = place_services.resolve_ward(point, ward_id, reason)
        except BusinessRuleError as exc:
            if exc.code == "WARD_OVERRIDE_REASON_REQUIRED":
                # the garage module's own code (the audit finding F8): the docs promise it, so
                # the refusal names it and carries the offending field
                raise BusinessRuleError.from_code(
                    "GAR_WARD_OVERRIDE_REASON_REQUIRED",
                    data={"fields": ["premises.ward_override_reason"]},
                ) from None
            raise _invalid({"premises": {"lat": ["invalid"], "lon": ["invalid"]}}) from None
        out["ward_id"] = str(ward.pk)
        out["ward_number"] = ward.number
        out["ward_name_en"] = ward.name_en
        out["ward_name_bn"] = ward.name_bn
        out["ward_overridden"] = bool(extra)
    return _plain(out)


def _garage(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    out = dict(_validated(GarageSection(data=data, partial=not complete), "garage"))
    return _plain(out)


def _charging(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    """The charging facts. Rule 11(7): a legal electricity connection and its meter number are
    asked for; Rule 11(5): solar and net metering; Rule 11(6): the Government approval for a
    charging station. Each is asked only when the applicant says they have it — the *documents*
    that prove them are the setting's business (``LICENCE_DOCS_GARAGE_LICENCE``)."""
    out = dict(_validated(ChargingSection(data=data, partial=not complete), "charging"))
    if out.get("has_electricity_connection"):
        # a part that is saved on its own may leave them for later, but not send them empty
        blank = [
            name
            for name in ("electricity_meter_no", "electricity_provider")
            if (complete or name in data) and not str(out.get(name) or "").strip()
        ]
        if blank:
            raise _invalid({"charging": {name: ["required"] for name in blank}})
    return _plain(out)


def _safety(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    """The fire safety and the battery storage (Rules 14-15): the storage and the disposal
    arrangement are always asked for — a garage without them cannot be licensed."""
    out = dict(_validated(SafetySection(data=data, partial=not complete), "safety"))
    if complete:
        if not str(out.get("battery_storage_arrangement") or "").strip():
            raise _invalid({"safety": {"battery_storage_arrangement": ["required"]}})
        if not str(out.get("battery_disposal_arrangement") or "").strip():
            raise _invalid({"safety": {"battery_disposal_arrangement": ["required"]}})
    return out


_CLEANERS = {
    "request": _request,
    "premises": _premises,
    "garage": _garage,
    "charging": _charging,
    "safety": _safety,
}


def wanted_of(sections: dict[str, Any]) -> dict[str, bool]:
    """What the stored form asks for: the two ticks (the request section may not be saved yet)."""
    request = sections.get("request") or {}
    return {
        "wants_garage": bool(request.get("wants_garage")),
        "wants_charging": bool(request.get("wants_charging")),
    }


def sections_asked_for(sections: dict[str, Any]) -> tuple[str, ...]:
    """The sections the ticks ask for (the premises and the safety are asked for by both)."""
    wants = wanted_of(sections)
    out: list[str] = []
    for key in ("wants_garage", "wants_charging"):
        if wants[key]:
            for name in SECTIONS_OF_WANTS[key]:
                if name not in out:
                    out.append(name)
    return tuple(out)


def clean_sections(sections: dict[str, Any], application: Any = None) -> dict[str, Any]:
    """The sections of one save, checked and ready to store (each replaces its stored one)."""
    unknown = sorted(set(sections) - set(SECTIONS))
    if unknown:
        raise _invalid({name: ["unknown"] for name in unknown})
    return {name: _CLEANERS[name](data, complete=False) for name, data in sections.items()}


def check_complete(sections: dict[str, Any], application: Any = None) -> None:
    """Refuse a submit unless the stored form is whole and still allowed.

    The sections the ticks ask for must all be there; the ones the ticks do not ask for are
    ignored (a garage-only application carries no charging facts)."""
    request = sections.get("request")
    if not request:
        raise BusinessRuleError.from_code("GAR_FORM_INCOMPLETE", data={"sections": ["request"]})
    _request(request, complete=True)
    asked = sections_asked_for(sections)
    missing = [name for name in asked if not sections.get(name)]
    if missing:
        raise BusinessRuleError.from_code("GAR_FORM_INCOMPLETE", data={"sections": missing})
    for name in asked:
        _CLEANERS[name](sections[name], complete=True)
