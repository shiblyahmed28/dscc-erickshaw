"""X2.6: the local per-NID counters this app and the layers below it own (driving licences and
garages). E-rickshaws are counted by workflow; charging and manufacturer licences register theirs
with X5 and X7."""

from datetime import date
from typing import Any

from .enums import LicenceStatus
from .models import DriverLicence, Person


def driving(person: Person, *, on: date, **_: Any) -> dict[str, int]:
    """Active, unexpired driving licences of this person (one per driver by a database rule)."""
    return {
        "active": DriverLicence.objects.filter(
            driver_profile__person=person, status=LicenceStatus.ACTIVE, expiry_date__gte=on
        ).count()
    }


def garage(person: Person, **_: Any) -> dict[str, int]:
    """Garages this person owns that are approved or waiting for approval (the garage licence
    application of X7 adds its open applications)."""
    from apps.geo.enums import GarageStatus
    from apps.geo.models import Garage

    return {
        "active": Garage.objects.filter(
            owner_person=person,
            is_active=True,
            status__in=(GarageStatus.APPROVED, GarageStatus.PENDING, GarageStatus.SUSPENDED),
        ).count()
    }


def charging(person: Person, **_: Any) -> dict[str, int]:
    """Charging points this person owns that are approved or waiting for approval (X7.1: the
    charging point's owner link is what makes the per-NID limit of the charging licences
    countable)."""
    from apps.geo.enums import GarageStatus
    from apps.geo.models import ChargingPoint

    return {
        "active": ChargingPoint.objects.filter(
            owner_person=person,
            is_active=True,
            status__in=(GarageStatus.APPROVED, GarageStatus.PENDING, GarageStatus.SUSPENDED),
        ).count()
    }
