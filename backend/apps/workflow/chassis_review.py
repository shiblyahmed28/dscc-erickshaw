"""What a reviewer or approver needs to know about an application's chassis (R3.2): where the
vehicle's chassis data came from, edits made after selection, and the add-to-master decision."""

from typing import Any

from apps.fleet.enums import ChassisSource
from apps.fleet.models import Manufacturer

from .enums import ChassisDecision
from .models import Application


def build(app: Application, *, final_step: bool = False) -> dict[str, Any] | None:
    vehicle = app.vehicle
    if vehicle is None or not vehicle.chassis_source:
        return None
    in_master = vehicle.chassis_master_id is not None
    undecided = (
        vehicle.chassis_source == ChassisSource.MANUAL
        and not in_master
        and not app.chassis_decision
    )
    out: dict[str, Any] = {
        "source": vehicle.chassis_source,
        "in_master": in_master,
        "chassis_master_id": str(vehicle.chassis_master_id) if in_master else None,
        "not_in_master": vehicle.chassis_source == ChassisSource.MANUAL and not in_master,
        "chassis_no": vehicle.chassis_no_raw or vehicle.chassis_no,
        "motor_no": vehicle.motor_no_raw or vehicle.motor_no,
        "manufacturer_name_text": vehicle.manufacturer_name_text,
        "model_name": vehicle.model.model_name if vehicle.model else vehicle.model_name_text,
        "body_colour": vehicle.body_colour,
        "manufacture_year": vehicle.manufacture_year,
        "passenger_capacity": vehicle.passenger_capacity,
        "edits": vehicle.fields_edited_from_master or [],
        "decision": app.chassis_decision,
        "decision_reason": app.chassis_decision_reason,
        "needs_decision": bool(final_step and undecided),
        "manufacturers": [],
    }
    if out["needs_decision"]:
        out["manufacturers"] = [
            {"id": str(m.pk), "name_bn": m.name_bn, "name_en": m.name_en}
            for m in Manufacturer.objects.filter(is_active=True).order_by("name_en")
        ]
    return out


__all__ = ["ChassisDecision", "build"]
