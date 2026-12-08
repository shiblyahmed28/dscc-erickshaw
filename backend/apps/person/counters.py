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
    places = model.objects.filter(
        owner_person=person,
        is_active=True,
        status__in=(GarageStatus.APPROVED, GarageStatus.PENDING, GarageStatus.SUSPENDED),
    )
    return places.exclude(pk__in=_lapsed_licence_places(model, kind))


def _lapsed_licence_places(model: Any, kind: str) -> Any:
    """X10.3 audit (block A4): a place counts only while its licence is live. A place whose
    licences of this kind have all expired, ended or been cancelled is no longer counted, so its
    holder may renew it at the limit. A place with no licence at all (recorded before the
    licences, or still waiting) keeps counting. The licence model is looked up by name: the
    licensing app sits above this one."""
    from django.apps import apps as django_apps
    from django.contrib.contenttypes.models import ContentType
    from django.db.models import Q
    from django.utils import timezone

    licence = django_apps.get_model("licensing", "Licence")
    of_places = licence.objects.filter(
        kind=kind, subject_type=ContentType.objects.get_for_model(model)
    )
    live = (
        of_places.filter(status__in=("ACTIVE", "SUSPENDED"))
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=timezone.localdate()))
        .values("subject_id")
    )
    return of_places.exclude(subject_id__in=live).values("subject_id")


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
