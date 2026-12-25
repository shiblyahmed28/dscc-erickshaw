"""X5.4: the parts match at the fitness inspection (REVISION_X §8.2).

For an application's inspection of a vehicle not yet registered, the inspector compares each part
number the manufacturer recorded for the chassis with the part on the vehicle. A pass needs every
one answered; one that does not match fails the inspection and raises ``chassis.mismatch``. Later
inspections do not repeat it (parts are replaced in use)."""

from typing import Any

from apps.fleet import chassis_policy
from apps.fleet.enums import ChassisPhotoView
from apps.fleet.models import Battery, ChassisMaster, ChassisPhoto, Registration

from .models import Inspection

# key, bn label, en label
PARTS: tuple[tuple[str, str, str], ...] = (
    ("motor", "মোটর নম্বর", "Motor serial"),
    ("controller", "কন্ট্রোলার নম্বর", "Controller serial"),
    ("battery", "ব্যাটারি নম্বর", "Battery serial"),
    ("speedometer", "স্পিডোমিটার নম্বর", "Speedometer serial"),
)
VERIFICATION_KEY = "serials"
TYPED = ("chassis_no", "চেসিস নম্বর", "Chassis number")


def _typed_row(inspection: Inspection) -> list[dict[str, Any]]:
    """X16: a chassis the applicant typed is in no master, so the inspector answers whether the
    number stamped on the vehicle is the typed one. Never switched off (the prompt, 3.5)."""
    vehicle = inspection.vehicle
    if (
        inspection.application_id is None
        or vehicle.chassis_source != "MANUAL"
        or ChassisMaster.objects.filter(vehicles__pk=vehicle.pk).exists()
    ):
        return []
    key, bn, en = TYPED
    answer = ((inspection.verification or {}).get(VERIFICATION_KEY) or {}).get(key)
    if inspection.completed_at is not None:
        if answer is None:
            return []
    elif Registration.objects.filter(vehicle_id=vehicle.pk).exists():
        return []
    recorded_no = vehicle.chassis_no_raw or vehicle.chassis_no
    return [
        {"key": key, "label_bn": bn, "label_en": en, "recorded": recorded_no, "matches": answer}
    ]


def chassis_of(inspection: Inspection) -> ChassisMaster | None:
    """The chassis record whose parts this inspection checks, or None."""
    if inspection.application_id is None:
        return None
    chassis = ChassisMaster.objects.filter(vehicles__pk=inspection.vehicle_id).first()
    if chassis is None:
        return None
    if inspection.completed_at is not None:  # a finished one shows what was answered then
        return chassis if (inspection.verification or {}).get(VERIFICATION_KEY) else None
    if Registration.objects.filter(vehicle_id=inspection.vehicle_id).exists():
        return None
    return chassis


def recorded(chassis: ChassisMaster) -> dict[str, str]:
    battery = Battery.objects.filter(chassis=chassis).first()
    values = {
        "motor": chassis.motor_no_raw or chassis.motor_no,
        "controller": chassis.controller_no,
        "battery": battery.serial_no if battery else "",
        "speedometer": chassis.speedometer_no,
    }
    return {key: value for key, value in values.items() if value}


def checks(inspection: Inspection) -> list[dict[str, Any]]:
    """One row per recorded part: the number and the inspector's answer (null until given); for a
    typed chassis one row, its number."""
    chassis = chassis_of(inspection)
    if chassis is None:
        return _typed_row(inspection)
    values = recorded(chassis)
    answers = (inspection.verification or {}).get(VERIFICATION_KEY) or {}
    return [
        {
            "key": key,
            "label_bn": bn,
            "label_en": en,
            "recorded": values[key],
            "matches": answers.get(key),
        }
        for key, bn, en in PARTS
        if key in values
    ]


def required(inspection: Inspection) -> list[dict[str, Any]]:
    """The rows the inspector must answer now: the parts while their switch is on (X16), a typed
    chassis number always."""
    if chassis_policy.active().inspection_serials:
        return checks(inspection)
    return _typed_row(inspection)


def plate_photo_id(chassis: ChassisMaster) -> str | None:
    photo = ChassisPhoto.objects.filter(
        chassis=chassis, view=ChassisPhotoView.CHASSIS_PLATE, is_current=True
    ).first()
    return str(photo.file_id) if photo else None
