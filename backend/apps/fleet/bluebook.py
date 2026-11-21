"""What a Blue Book shows (docs/BUSINESS_RULES.md §7). ``build_snapshot`` returns plain JSON
stored on the ``BlueBook`` row, so a later change of the owner, garage or drivers never rewrites
what was printed; the PDF is rendered from this snapshot only. The NID and mobile are masked."""

from datetime import date
from typing import Any

from apps.core import pii

from . import selectors
from .models import Registration


def _person_block(person: Any) -> dict[str, Any]:
    return {
        "name_bn": person.name_bn,
        "name_en": person.name_en,
        "nid_masked": pii.mask_optional_nid(person.nid_last4) if person.has_nid else "",
        "address": person.present_address,
        "mobile_masked": pii.mask_mobile(person.mobile) if person.mobile else "",
    }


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
            "model": model.model_name if model else vehicle.manufacturer_name_text,
            "manufacturer": (
                {"name_bn": model.manufacturer.name_bn, "name_en": model.manufacturer.name_en}
                if model
                else {"name_bn": vehicle.manufacturer_name_text, "name_en": ""}
            ),
            "passenger_capacity": vehicle.passenger_capacity,
            "body_colour": vehicle.body_colour,
            "manufacture_year": vehicle.manufacture_year,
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
    }
