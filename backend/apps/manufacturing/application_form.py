"""The manufacturer licence application form (X5.1): the sections ``company``, ``owners`` and
``model`` of ``Application.form_data["sections"]``.

``clean_sections`` runs at every save: a section may be saved half filled, but what is in it must be
right (a limit
from the settings, a speedometer from the BUET list, a real NID). ``check_complete``
runs at submit and at resubmit: all three sections, every required field, and the same checks again
(a setting or the speedometer list may have changed since the save).

A director's NID is stored sealed (``nid_sealed``, encrypted), never plain; the API opens it
(``workflow.serializers.clean_form_data``).
"""

import math
from decimal import Decimal
from typing import Any

from rest_framework import serializers as s

from apps.core import pii, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.fleet.enums import BatteryType
from apps.fleet.manufacturers import SEATS
from apps.iam.contact import ContactError, normalise_mobile

from . import selectors

SECTIONS = ("company", "owners", "model")
MAX_OWNERS = 20


def _mobile(value: str) -> str:
    try:
        normalised = normalise_mobile(value)
    except ContactError:
        raise s.ValidationError("mobile") from None
    return "0" + normalised[4:] if normalised else ""


class _Text(s.CharField):
    def __init__(self, length: int = 200, **kw: Any) -> None:
        super().__init__(max_length=length, **kw)


def _finite(value: float) -> float:
    if not math.isfinite(value):  # "nan" passes the range checks and breaks the JSON column
        raise s.ValidationError("not_a_number")
    return value


class CompanySection(s.Serializer[Any]):
    # no longer than the organisation and manufacturer names made at issue (X5.2)
    name_bn = _Text(150)
    name_en = _Text(150)
    trade_licence_no = _Text(60)
    tin_no = _Text(30)
    bin_no = _Text(30)
    rjsc_no = _Text(60)
    address = _Text(500)
    factory_address = _Text(500)
    factory_lat = s.FloatField(min_value=-90, max_value=90)
    factory_lon = s.FloatField(min_value=-180, max_value=180)
    contact_name = _Text(150)
    contact_mobile = _Text(20)
    contact_email = s.EmailField(max_length=254)
    website = _Text(200, required=False, allow_blank=True)

    def validate_contact_mobile(self, value: str) -> str:
        return _mobile(value)

    def validate_factory_lat(self, value: float) -> float:
        return _finite(value)

    def validate_factory_lon(self, value: float) -> float:
        return _finite(value)


class OwnerRow(s.Serializer[Any]):
    name = _Text(150)
    nid = _Text(40)
    mobile = _Text(20)

    def validate_mobile(self, value: str) -> str:
        return _mobile(value)

    def validate_nid(self, value: str) -> str:
        try:
            return pii.validate_nid(value)
        except BusinessRuleError:
            raise s.ValidationError("nid") from None


class ModelSection(s.Serializer[Any]):
    model_name = _Text(100)
    length_mm = s.IntegerField(min_value=1, max_value=100_000)
    width_mm = s.IntegerField(min_value=1, max_value=100_000)
    height_mm = s.IntegerField(min_value=1, max_value=100_000)
    wheelbase_mm = s.IntegerField(min_value=1, max_value=100_000)
    weight_kg = s.DecimalField(max_digits=7, decimal_places=1, min_value=Decimal("0.1"))
    seats = s.IntegerField()
    motor_make = _Text(100)
    motor_model = _Text(100)
    motor_power_w = s.IntegerField(min_value=1, max_value=1_000_000)
    controller = _Text(150)
    battery_type = s.ChoiceField(choices=BatteryType.choices)
    battery_voltage_v = s.DecimalField(max_digits=6, decimal_places=1, min_value=Decimal("0.1"))
    battery_capacity_ah = s.DecimalField(max_digits=7, decimal_places=1, min_value=Decimal("0.1"))
    charger = _Text(150)
    brakes = _Text(300)
    lights = _Text(300)
    horn_db = s.DecimalField(max_digits=5, decimal_places=1, min_value=Decimal("0.1"))
    speed_limiter_kmh = s.DecimalField(max_digits=5, decimal_places=1, min_value=Decimal("0.1"))
    speedometer_id = s.UUIDField()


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
    return BusinessRuleError.from_code("MFR_FORM_INVALID", data={"fields": sorted(names)})


def _validated(serializer: s.Serializer[Any], section: str) -> Any:
    if not serializer.is_valid():
        raise _invalid({section: serializer.errors})
    return serializer.validated_data


def _plain(data: dict[str, Any]) -> dict[str, Any]:
    """JSON-safe: a decimal is kept as its text, never a float."""
    return {k: str(v) if isinstance(v, Decimal) else v for k, v in data.items()}


def _company(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    out = _validated(CompanySection(data=data, partial=not complete), "company")
    email = out.get("contact_email")
    if email:
        # X5.2 (ADR-X42): it becomes the company's own login. The refusal does not say why.
        from .issue import email_in_use

        if email_in_use(email):
            raise BusinessRuleError.from_code(
                "MFR_COMPANY_EMAIL_UNUSABLE", data={"fields": ["company.contact_email"]}
            )
    return _plain(dict(out))


def _owners(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    people = data.get("people")
    if not isinstance(people, list) or len(people) > MAX_OWNERS:
        raise _invalid({"owners": {"people": ["list"]}})
    if complete and not people:
        raise _invalid({"owners": {"people": ["required"]}})
    # every row is whole, also in a half-filled form: a director without a NID helps nobody
    rows = _validated(OwnerRow(data=people, many=True), "owners")
    nids = [row["nid"] for row in rows]
    if len(set(nids)) != len(nids):
        raise _invalid({"owners": {"people": ["duplicate"]}})
    return {
        "people": [
            {"name": row["name"], "mobile": row["mobile"], "nid_sealed": pii.seal_nid(row["nid"])}
            for row in rows
        ]
    }


def _limit(value: Decimal | None, key: str, code: str) -> None:
    if value is None:
        return
    most = Decimal(str(settings_store.get_value(key)))
    if value > most:
        raise BusinessRuleError.from_code(code, limit=str(most), data={"limit": str(most)})


def clean_model(data: dict[str, Any], *, complete: bool) -> dict[str, Any]:
    """The model section: used here and by a company's model approval (X5.3)."""
    out = dict(_validated(ModelSection(data=data, partial=not complete), "model"))
    seats = out.get("seats")
    if seats is not None and seats not in SEATS:
        raise _invalid({"model": {"seats": ["choice"]}})
    _limit(out.get("speed_limiter_kmh"), "CHASSIS_MAX_SPEED_LIMITER_KMH", "MFR_SPEED_LIMITER_HIGH")
    _limit(out.get("horn_db"), "CHASSIS_MAX_HORN_DB", "MFR_HORN_HIGH")
    picked = out.get("speedometer_id")
    if picked is not None:
        row = selectors.listed_speedometers().filter(pk=picked).first()
        if row is None:
            raise BusinessRuleError.from_code("SPEEDOMETER_NOT_LISTED")
        out["speedometer_id"] = str(row.pk)
        # a copy for the reader: the server's, whatever the client sent
        out["speedometer"] = {
            "maker": row.maker,
            "model": row.model_name,
            "buet_approval_no": row.buet_approval_no,
        }
    return _plain(out)


_CLEANERS = {"company": _company, "owners": _owners, "model": clean_model}


def clean_sections(sections: dict[str, Any], application: Any = None) -> dict[str, Any]:
    """The sections of one save, checked and ready to store (each replaces its stored one)."""
    unknown = sorted(set(sections) - set(SECTIONS))
    if unknown:
        raise _invalid({name: ["unknown"] for name in unknown})
    return {name: _CLEANERS[name](data, complete=False) for name, data in sections.items()}


def check_complete(sections: dict[str, Any], application: Any = None) -> None:
    """Refuse a submit unless the stored form is whole and still allowed."""
    missing = [name for name in SECTIONS if not sections.get(name)]
    if missing:
        raise BusinessRuleError.from_code("MFR_FORM_INCOMPLETE", data={"sections": missing})
    owners = [{**row, "nid": pii.unseal(row["nid_sealed"])} for row in sections["owners"]["people"]]
    _company(sections["company"], complete=True)
    _owners({"people": owners}, complete=True)
    clean_model(sections["model"], complete=True)
