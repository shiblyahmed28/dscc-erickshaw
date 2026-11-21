"""Timeline sources of the fleet app: a vehicle's history, and the vehicle part of a person's."""

from datetime import datetime
from typing import Any

from apps.core import timeline
from apps.core.timeline import TimelineItem

from .models import DriverAssignment, VehicleGarage, VehicleOwnership, VehiclePhoto
from .selectors import scope_vehicles


def vehicle_source(
    vehicle_id: Any, *, user: Any, before: datetime | None, limit: int
) -> list[TimelineItem]:
    if not scope_vehicles(user).filter(pk=vehicle_id).exists():
        return []  # outside the caller's zone: nothing, not even that it exists
    link = f"/vehicles/{vehicle_id}"
    return timeline.audit_items(
        [
            ("fleet.vehicle", [vehicle_id]),
            (
                "fleet.vehicle_ownership",
                VehicleOwnership.objects.filter(vehicle_id=vehicle_id).values_list("pk", flat=True),
            ),
            (
                "fleet.vehicle_garage",
                VehicleGarage.objects.filter(vehicle_id=vehicle_id).values_list("pk", flat=True),
            ),
            (
                "fleet.driver_assignment",
                DriverAssignment.objects.filter(vehicle_id=vehicle_id).values_list("pk", flat=True),
            ),
            (
                "fleet.vehicle_photo",
                VehiclePhoto.objects.filter(vehicle_id=vehicle_id).values_list("pk", flat=True),
            ),
        ],
        before=before,
        limit=limit,
        link=link,
    )


def person_source(
    person_id: Any, *, user: Any, before: datetime | None, limit: int
) -> list[TimelineItem]:
    """Ownerships and driver assignments of a person, only for vehicles the caller can see."""
    visible = scope_vehicles(user).values_list("pk", flat=True)
    return timeline.audit_items(
        [
            (
                "fleet.vehicle_ownership",
                VehicleOwnership.objects.filter(
                    person_id=person_id, vehicle_id__in=visible
                ).values_list("pk", flat=True),
            ),
            (
                "fleet.driver_assignment",
                DriverAssignment.objects.filter(
                    driver_person_id=person_id, vehicle_id__in=visible
                ).values_list("pk", flat=True),
            ),
        ],
        before=before,
        limit=limit,
    )


def register() -> None:
    timeline.register_timeline_source("vehicle", vehicle_source)
    timeline.register_timeline_source("person", person_source)
