"""What the police inspector sees about the application before and while inspecting (W6.2):
the application and its booking, the manufacturer's data against the applicant's entries side by
side (mismatches marked), the documents, the NID check, and the vehicle's cases and accidents
(X4.2). The NID is shown in full (ADR-X01)."""

from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from typing import Any

from apps.compliance import serials
from apps.compliance.models import Inspection
from apps.core import pii
from apps.fleet.models import Battery, ChassisMaster, Vehicle
from apps.fleet.services import normalise_serial
from apps.police.models import InspectionBooking

from .models import Application, CheckResult

# (key, bn label, en label, how to read the manufacturer's value, the applicant's value)
_ROWS: tuple[tuple[str, str, str], ...] = (
    ("chassis_no", "চেসিস নম্বর", "Chassis number"),
    ("motor_no", "মোটর নম্বর", "Motor number"),
    ("controller_no", "কন্ট্রোলার নম্বর", "Controller number"),
    ("model", "মডেল", "Model"),
    ("manufacture_year", "তৈরির বছর", "Year of manufacture"),
    ("colour", "রং", "Colour"),
    ("seats", "যাত্রী আসন", "Passenger seats"),
)
# only the manufacturer knows these: the inspector measures them on the vehicle
_MASTER_ONLY: tuple[tuple[str, str, str], ...] = (
    ("speed_limiter_kmh", "গতি সীমা (কিমি/ঘণ্টা)", "Speed limiter (km/h)"),
    ("horn_db", "হর্ন (ডেসিবেল)", "Horn (dB)"),
    ("speedometer_fitted", "স্পিডোমিটার লাগানো", "Speedometer fitted"),
)


# the battery the applicant declared on Form-1 against the one in the manufacturer's record
_BATTERY: tuple[tuple[str, str, str], ...] = (
    ("battery_no", "ব্যাটারি নম্বর", "Battery serial"),
    ("battery_ah", "ব্যাটারির ধারণক্ষমতা (Ah)", "Battery capacity (Ah)"),
)


def _text(value: Any) -> str:
    if value is None or value == "":
        return ""
    if value is True:
        return "✓"
    if value is False:
        return "✗"
    return f"{value:g}" if isinstance(value, float) else str(value)


def _same(a: str, b: str, key: str) -> bool:
    if key in ("chassis_no", "motor_no", "controller_no", "battery_no"):
        return normalise_serial(a) == normalise_serial(b)
    return a.strip().casefold() == b.strip().casefold()


def _applicant_values(vehicle: Vehicle) -> dict[str, str]:
    return {
        "chassis_no": vehicle.chassis_no_raw or vehicle.chassis_no,
        "motor_no": vehicle.motor_no_raw or vehicle.motor_no,
        "controller_no": vehicle.controller_no,
        "model": vehicle.model.model_name if vehicle.model else vehicle.manufacturer_name_text,
        "manufacture_year": _text(vehicle.manufacture_year),
        "colour": vehicle.body_colour,
        "seats": _text(vehicle.passenger_capacity),
    }


def _master_values(master: ChassisMaster) -> dict[str, str]:
    return {
        "chassis_no": master.chassis_no_raw or master.chassis_no,
        "motor_no": master.motor_no_raw or master.motor_no,
        "controller_no": master.controller_no,
        "model": master.model
        or (master.approved_model.model_name if master.approved_model else ""),
        "manufacture_year": _text(master.manufacture_year),
        "colour": master.colour,
        "seats": _text(master.seat_capacity),
    }


def _capacity(value: Any) -> str:
    """ "100.00" and "100" are one capacity."""
    try:
        return f"{Decimal(str(value)).normalize():f}" if value not in (None, "") else ""
    except InvalidOperation:
        return str(value)


def _battery_rows(master: ChassisMaster | None, app: Application) -> list[dict[str, Any]]:
    """The declared battery beside the manufacturer's (X11, I-52): the vehicle step promises the
    applicant that the inspector compares them. No row when neither side gave a value."""
    block = (app.form_data or {}).get("vehicle") or {}
    declared = block.get("applicant_battery") or {}
    battery = Battery.objects.filter(chassis=master).first() if master is not None else None
    values = {
        "battery_no": (battery.serial_no if battery else "", str(declared.get("serial_no") or "")),
        "battery_ah": (
            _capacity(battery.capacity_ah) if battery else "",
            _capacity(declared.get("capacity_ah")),
        ),
    }
    return [
        {
            "key": key,
            "label_bn": bn,
            "label_en": en,
            "manufacturer": values[key][0],
            "applicant": values[key][1],
            "match": _same(values[key][1], values[key][0], key) if all(values[key]) else None,
        }
        for key, bn, en in _BATTERY
        if any(values[key])
    ]


def comparison(vehicle: Vehicle, app: Application | None = None) -> dict[str, Any]:
    """Rows of manufacturer value, applicant value and whether they agree (``match`` is null when
    there is nothing to compare, e.g. a manual chassis that is not in the manufacturer's list)."""
    master = vehicle.chassis_master
    applicant = _applicant_values(vehicle)
    rows: list[dict[str, Any]] = []
    theirs = _master_values(master) if master is not None else {}
    for key, bn, en in _ROWS:
        a, m = applicant.get(key, ""), theirs.get(key, "")
        # an optional field the applicant left empty is nothing to compare, not a mismatch
        match = None if master is None or not m or not a else _same(a, m, key)
        rows.append(
            {
                "key": key,
                "label_bn": bn,
                "label_en": en,
                "manufacturer": m,
                "applicant": a,
                "match": match,
            }
        )
    if app is not None:
        rows += _battery_rows(master, app)
    if master is not None:
        for key, bn, en in _MASTER_ONLY:
            rows.append(
                {
                    "key": key,
                    "label_bn": bn,
                    "label_en": en,
                    "manufacturer": _text(getattr(master, key)),
                    "applicant": "",
                    "match": None,
                }
            )
    return {
        "has_master": master is not None,
        "manufacturer_name": master.manufacturer.name_en if master is not None else "",
        "rows": rows,
        "mismatches": [r["key"] for r in rows if r["match"] is False],
    }


def _documents(app: Application) -> list[dict[str, Any]]:
    return [
        {
            "id": str(d.pk),
            "doc_type": d.doc_type,
            "subtype": d.subtype,
            "status": d.status,
            "file_id": str(d.file_id) if d.file_id else None,
            "mime_type": d.file.mime_type if d.file else "",
            "name": d.file.original_name if d.file else "",
        }
        for d in app.documents.select_related("file").order_by("doc_type", "created_at")
    ]


def _nid(app: Application) -> dict[str, Any]:
    person = app.applicant_person
    check = CheckResult.objects.filter(application=app, code="NID_MOCK").first()
    return {
        "has_nid": bool(person and person.has_nid),
        "nid": pii.plain_nid(person) if person else "",
        "verify_status": person.nid_verify_status if person else "",
        "check": {"status": check.status, "detail": check.detail} if check else None,
    }


def _booking(app: Application) -> dict[str, Any] | None:
    b = (
        InspectionBooking.objects.select_related("place", "division")
        .filter(application=app)
        .exclude(status="CANCELLED")
        .order_by("-created_at")
        .first()
    )
    if b is None:
        return None
    return {
        "status": b.status,
        "scheduled_on": b.scheduled_on.isoformat() if b.scheduled_on else None,
        "start_time": b.start_time.isoformat() if b.start_time else None,
        "place_bn": b.place.name_bn if b.place else "",
        "place_en": b.place.name_en if b.place else "",
        "division_bn": b.division.name_bn,
        "division_en": b.division.name_en,
    }


# enforcement sits above workflow, so it registers its reader here (X4.2)
HistoryProvider = Callable[[Vehicle], list[dict[str, Any]]]
_history_providers: list[HistoryProvider] = []


def register_history_provider(provider: HistoryProvider) -> None:
    if provider not in _history_providers:
        _history_providers.append(provider)


def violation_history(vehicle: Vehicle) -> dict[str, Any]:
    """The vehicle's cases and accidents (``available`` is false when no reader is registered, so
    the screen never claims a clean record it did not look up)."""
    return {
        "available": bool(_history_providers),
        "items": [row for provider in _history_providers for row in provider(vehicle)],
    }


def build(inspection: Inspection) -> dict[str, Any]:
    vehicle = (
        Vehicle.objects.select_related("model", "chassis_master__manufacturer", "op_zone")
        .filter(pk=inspection.vehicle_id)
        .first()
    )
    app = (
        Application.objects.select_related("applicant_person", "op_zone", "police_division")
        .filter(pk=inspection.application_id)
        .first()
        if inspection.application_id
        else None
    )
    out: dict[str, Any] = {
        "application": None,
        "comparison": comparison(vehicle, app) if vehicle is not None else None,
        "documents": [],
        # X5.4: the stamped plate the manufacturer photographed
        "plate_photo": None,
        "nid": None,
        "booking": None,
        "violations": violation_history(vehicle) if vehicle is not None else None,
        "verification": {
            k: bool(inspection.verification.get(k)) for k in ("documents", "nid", "chassis")
        },
        "notes": inspection.notes,
        # X16: the applicant typed this chassis number; the inspector checks it on the vehicle
        "chassis_not_in_master": bool(
            vehicle is not None
            and vehicle.chassis_source == "MANUAL"
            and vehicle.chassis_master_id is None
        ),
    }
    if vehicle is not None and vehicle.chassis_master is not None:
        out["plate_photo"] = serials.plate_photo_id(vehicle.chassis_master)
    if app is not None:
        person = app.applicant_person
        out["application"] = {
            "id": str(app.pk),
            "application_no": app.application_no,
            "state": app.state,
            "type": app.type,
            "applicant_name_bn": person.name_bn if person else "",
            "applicant_name_en": person.name_en if person else "",
            "zone_bn": app.op_zone.name_bn if app.op_zone else "",
            "zone_en": app.op_zone.name_en if app.op_zone else "",
            "division_bn": app.police_division.name_bn if app.police_division else "",
            "division_en": app.police_division.name_en if app.police_division else "",
        }
        out["documents"] = _documents(app)
        out["nid"] = _nid(app)
        out["booking"] = _booking(app)
    return out
