"""What a Blue Book shows (docs/BUSINESS_RULES.md §7). ``build_snapshot`` returns plain JSON
stored on the ``BlueBook`` row, so a later change of the owner, garage or drivers never rewrites
what was printed; the PDF is rendered from this snapshot only. The NID, mobile and address are
shown in full (ADR-X01); the NID is stored sealed (encrypted, ``nid_sealed``) and opened by
``display_snapshot`` at print time. Snapshots made before X2.1 keep their masked values.

X2.4: the snapshot also holds ``records`` (fitness, renewals and dues, services, cases and fines,
accidents), the one block that is rebuilt after every event while the Blue Book keeps its number
(``documents.refresh_blue_book``, ADR-X27). The identity sections stay as issued."""

from datetime import date
from typing import Any

from apps.core import pii

from . import bluebook_records, selectors
from .models import Registration


def _person_block(person: Any) -> dict[str, Any]:
    return {
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "nid_sealed": pii.seal(bytes(person.nid_encrypted)) if person.nid_encrypted else "",
        "address": person.present_address,
        "mobile": person.mobile,
    }


def display_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The stored snapshot with the owner's NID opened (``nid``) for printing; an old snapshot's
    ``nid_masked`` / ``mobile_masked`` stand in when the new keys are absent."""
    snap = dict(snapshot)
    owner = dict(snap.get("owner") or {})
    if owner:
        sealed = owner.pop("nid_sealed", "")
        try:
            owner["nid"] = pii.unseal(sealed) if sealed else owner.get("nid_masked", "")
        except ValueError:  # an unreadable seal must not stop the print
            owner["nid"] = ""
        owner["mobile"] = owner.get("mobile") or owner.get("mobile_masked", "")
        snap["owner"] = owner
    return snap


def _chip_block(vehicle: Any) -> dict[str, Any] | None:
    """X13.2: the chassis carries a chip, and what the last inspection that tapped it found. Only
    the outcome and the date are kept (never the UID or the reason), or None for no chip."""
    from apps.compliance.models import Inspection
    from apps.tags import chips

    if vehicle.chassis_master_id is None or not chips.has_chip(vehicle.chassis_master_id):
        return None
    for insp in Inspection.objects.filter(vehicle=vehicle, completed_at__isnull=False).order_by(
        "-completed_at"
    ):
        stored = (insp.verification or {}).get(chips.VERIFICATION_KEY)
        if stored:
            return {
                "outcome": stored.get("outcome"),
                "checked_on": str(stored.get("checked_at", ""))[:10],
            }
    return {"outcome": None, "checked_on": ""}


def build_snapshot(registration: Registration, on: date) -> dict[str, Any]:
    vehicle = registration.vehicle
    zone = registration.op_zone
    owner = selectors.current_owner(vehicle, on)
    link = selectors.current_garage(vehicle, on)
    garage = link.garage if link else None
    model = vehicle.model
    return {
        "registration": {
            "registration_no": registration.registration_no,
            "plate_no_bn": registration.plate_no_bn,
            "plate_no_en": registration.plate_no_en,
            "first_registered_on": registration.first_registered_on.isoformat(),
            "valid_from": registration.valid_from.isoformat(),
            "valid_until": registration.valid_until.isoformat(),
            "economic_life_end": registration.economic_life_end.isoformat(),
        },
        "zone": {
            "code": zone.code,
            "name_bn": zone.name_bn,
            "name_en": zone.name_en,
            "colour_hex": zone.colour_hex,
            "colour_name_bn": zone.colour_name_bn,
            "colour_name_en": zone.colour_name_en,
        },
        "vehicle": {
            "chassis_no": vehicle.chassis_no,
            "motor_no": vehicle.motor_no,
            "model": (
                model.model_name
                if model
                else vehicle.model_name_text or vehicle.manufacturer_name_text
            ),
            "manufacturer": (
                {"name_bn": model.manufacturer.name_bn, "name_en": model.manufacturer.name_en}
                if model
                else {"name_bn": vehicle.manufacturer_name_text, "name_en": ""}
            ),
            "passenger_capacity": vehicle.passenger_capacity,
            "body_colour": vehicle.body_colour,
            "manufacture_year": vehicle.manufacture_year,
            "chassis_chip": _chip_block(vehicle),
        },
        "owner": _person_block(owner.person) if owner else None,
        "garage": (
            {
                "garage_no": garage.garage_no,
                "name_bn": garage.name_bn,
                "name_en": garage.name_en,
                "address_bn": garage.address_bn,
                "address_en": garage.address_en,
                "ward_number": garage.ward.number,
                "has_charging": garage.has_charging,
                "uses_solar": garage.uses_solar,
                "charging_licence_no": garage.charging_licence_no,
            }
            if garage
            else None
        ),
        "drivers": [
            {
                "name_bn": a.driver_person.name_bn,
                "name_en": a.driver_person.name_en,
                "shift": a.shift,
            }
            for a in selectors.current_drivers(vehicle, on)
        ],
        "issued_on": on.isoformat(),
        "records": bluebook_records.build_records(registration, on),
    }
