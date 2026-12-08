"""X2.6: the local per-NID counters this app and the layers below it own (driving licences and
garages). E-rickshaws are counted by workflow; charging and manufacturer licences register theirs
with X5 and X7."""

from datetime import date
from typing import Any

from .enums import LicenceStatus
from .models import DriverLicence, Person


def active_driver_cards(person: Person, on: date) -> Any:
    """The person's active, unexpired driver cards (the old W9.2 licence)."""
    return DriverLicence.objects.filter(
        driver_profile__person=person, status=LicenceStatus.ACTIVE, expiry_date__gte=on
    )


def owned_places(person: Person, kind: str) -> Any:
    """The garages or charging points counted for this person under ``kind``, else ``None``."""
    from apps.geo.enums import GarageStatus
    from apps.geo.models import ChargingPoint, Garage

    models: dict[str, Any] = {"GARAGE": Garage, "CHARGING": ChargingPoint}
    model = models.get(kind)
    if model is None:
        return None
    return model.objects.filter(
        owner_person=person,
        is_active=True,
        status__in=(GarageStatus.APPROVED, GarageStatus.PENDING, GarageStatus.SUSPENDED),
    )


def driving(person: Person, *, on: date, **_: Any) -> dict[str, int]:
    """Active, unexpired driving licences of this person (one per driver by a database rule)."""
    return {"active": active_driver_cards(person, on).count()}


def garage(person: Person, **_: Any) -> dict[str, int]:
    """Garages this person owns that are approved or waiting for approval (the garage licence
    application of X7 adds its open applications)."""
    return {"active": owned_places(person, "GARAGE").count()}


def charging(person: Person, **_: Any) -> dict[str, int]:
    """Charging points this person owns that are approved or waiting for approval (X7.1: the
    charging point's owner link is what makes the per-NID limit of the charging licences
    countable)."""
    return {"active": owned_places(person, "CHARGING").count()}
