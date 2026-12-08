"""What a service request asks to change, in words an officer can check (W8.1): the value at the
time of the request beside the requested one. Read only. The old values are stored on the
application when it is made, so the comparison stays true after the change is applied. Names and
addresses only: never an NID, a mobile number or an email."""

from typing import Any
from uuid import UUID

from apps.core import pii
from apps.fleet.models import VehicleBattery
from apps.geo.models import Area, Ward
from apps.person.models import Person

from .enums import ApplicationType

SHOWN_TYPES = (
    ApplicationType.OWNER_CHANGE,
    ApplicationType.VEHICLE_CHANGE,
    ApplicationType.DRIVER_CHANGE,
    ApplicationType.TRANSFER,
    ApplicationType.DUPLICATE_PLATE,
    ApplicationType.DUPLICATE_BLUE_BOOK,
    ApplicationType.CANCEL,
)
DUPLICATES = (ApplicationType.DUPLICATE_PLATE, ApplicationType.DUPLICATE_BLUE_BOOK)
BATTERY_KEYS = ("battery_type", "battery_count", "capacity_ah", "voltage_v", "brand", "serial_no")


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _person(person_id: Any) -> Person | None:
    try:
        return Person.objects.filter(pk=UUID(str(person_id))).first()
    except ValueError:
        return None


def name_of(person: Person | None) -> str:
    if person is None:
        return ""
    return " / ".join(part for part in (person.name_bn, person.name_en) if part)


def area_name(area_id: Any) -> str:
    try:
        area = Area.objects.filter(pk=UUID(str(area_id))).first() if area_id else None
    except ValueError:
        return ""
    if area is None:
        return ""
    return " / ".join(part for part in (area.name_bn, area.name_en) if part)


def ward_name(ward_id: Any) -> str:
    try:
        ward = Ward.objects.filter(pk=UUID(str(ward_id))).first() if ward_id else None
    except ValueError:
        return ""
    return "" if ward is None else str(ward.number)


def owner_before(person: Person, keys: Any) -> dict[str, str]:
    """The current values of the owner fields a request wants to change."""
    out: dict[str, str] = {}
    for key in keys:
        if key == "present_area":
            out[key] = area_name(person.present_area_id)
        elif key == "present_ward":
            out[key] = ward_name(person.present_ward_id)
        else:
            out[key] = _text(getattr(person, key, ""))
    return out


def battery_before(vehicle: Any) -> dict[str, str]:
    row = (
        VehicleBattery.objects.select_related("battery")
        .filter(vehicle=vehicle, removed_on__isnull=True)
        .first()
    )
    if row is None:
        return {
            "battery_type": _text(vehicle.battery_type),
            "battery_count": _text(vehicle.battery_count),
        }
    b = row.battery
    return {
        "battery_type": b.type,
        "battery_count": _text(b.count),
        "capacity_ah": _text(b.capacity_ah),
        "voltage_v": _text(b.voltage_v),
        "brand": b.brand,
        "serial_no": b.serial_no,
    }


def describe(app: Any, *, staff: bool = False) -> dict[str, Any] | None:
    """``{"rows": [{"key", "before", "after"}]}``, or None for any other kind of application.
    ``key`` is translated by the screens; so are the codes of ``battery_type``, ``action`` and
    ``shift``.

    Only ``staff`` see the name of a driver who is being **added** before the change is approved:
    the owner named that person by NID, and showing the name would turn the portal into a way of
    finding out whose NID a number is. The owner sees the NID they typed, in full (ADR-X12)."""
    if app.type not in SHOWN_TYPES:
        return None
    form = app.form_data or {}
    request = form.get("request") or {}
    before = form.get("before") or {}
    rows: list[dict[str, str]] = []

    def row(key: str, old: Any, new: Any) -> None:
        rows.append({"key": key, "before": _text(old), "after": _text(new)})

    if app.type == ApplicationType.OWNER_CHANGE:
        for key, value in request.items():
            if key == "application_no":
                continue
            if key == "present_area":
                shown = area_name(value)
            elif key == "present_ward":
                shown = ward_name(value)
            else:
                shown = value
            row(key, before.get(key), shown)
    elif app.type == ApplicationType.VEHICLE_CHANGE:
        for key in BATTERY_KEYS:
            if key in request:
                row(key, before.get(key), request[key])
    elif app.type == ApplicationType.DRIVER_CHANGE:
        person = _person(request.get("driver_person_id"))
        hidden = not staff and request.get("action") == "ADD" and app.decision != "APPROVED"
        # the name stays hidden from the citizen until approval (access control, ADR-X12); the
        # NID they typed is shown in full
        hide_name = hidden and person is not None
        driver = (pii.plain_nid(person) or "—") if hide_name else name_of(person)
        row("action", "", request.get("action"))
        row("driver", "", driver)
        if request.get("shift"):
            row("shift", "", request["shift"])
    elif app.type in DUPLICATES:
        row("reason", "", request.get("reason"))
        if request.get("gd_number"):
            row("gd_number", "", request["gd_number"])
    elif app.type == ApplicationType.CANCEL:
        row("reason", "", request.get("reason"))
    else:  # TRANSFER
        old = _person(form.get("requested_by"))
        row("owner", name_of(old), name_of(_person(request.get("new_owner_id"))))
    return {"rows": rows}
