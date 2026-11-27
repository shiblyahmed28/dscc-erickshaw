"""Which zone an application is issued in (W7.2, ``ZONE_SOURCE``) - the one place that says it, so
the quota gate at the final approval and the issuance cannot disagree."""

from datetime import date
from typing import Any

from django.utils import timezone

from apps.core import settings_store
from apps.fleet import selectors as fleet_selectors

from .models import Application


def zone_source() -> str:
    """DSCC setting ``ZONE_SOURCE``: ``GARAGE`` (default, Rule 9(2)) or ``OWNER_ADDRESS``."""
    return str(settings_store.get_value("ZONE_SOURCE", default="GARAGE"))


def source_ward(app: Application, vehicle: Any, today: date) -> Any:
    """The ward that decides the zone: the garage's ward by default, the ward of the owner's
    registration address (R1.3) when the setting says so; each falls back to the other."""
    garage = fleet_selectors.current_garage(vehicle, today) if vehicle is not None else None
    garage_ward = getattr(getattr(garage, "garage", None), "ward", None) if garage else None
    owner_ward = app.registration_ward
    if zone_source() == "OWNER_ADDRESS":
        return owner_ward or garage_ward
    return garage_ward or owner_ward


def zone_of(app: Application) -> Any:
    """The zone the application will be issued in (None when it has no zone at all yet): the
    source ward's zone, else the application's own zone."""
    ward = source_ward(app, app.vehicle, timezone.localdate())
    return ward.op_zone if ward is not None else app.op_zone
