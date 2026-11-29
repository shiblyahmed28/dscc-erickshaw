"""Enforcement selectors (W10.1): read-only helpers with division scoping."""

from typing import Any

from django.db.models import Q

from apps.iam.scoping import scope_queryset

from .enums import SubjectType
from .models import EnfAccident, EnfCase


def case_queryset() -> Any:
    return EnfCase.objects.select_related(
        "offence_type", "police_division", "fine_invoice", "filed_by"
    ).prefetch_related("evidence__file")


def scoped_cases(user: Any, permission: str = "case.manage") -> Any:
    """Cases the user may see through ``permission``, narrowed by POLICE_DIVISION scope."""
    return scope_queryset(
        case_queryset(), user, permission, scope_paths={"POLICE_DIVISION": "police_division_id"}
    )


def _person_filter(person: Any, owned: Q) -> Q:
    mine = Q(owner_person=person) | owned
    driver = getattr(person, "driver_profile", None)
    # Only when there is a profile: ``driver_profile=None`` would match every row that has no
    # driver, and count other people's violations against this person.
    if driver is not None:
        mine |= Q(driver_profile=driver)
    return mine


def person_violation_count(person: Any) -> int:
    mine = _person_filter(person, Q(registration__owner_person=person))
    return EnfCase.objects.filter(mine).distinct().count()


def person_accident_count(person: Any) -> int:
    mine = _person_filter(person, Q(vehicle__registrations__owner_person=person))
    return EnfAccident.objects.filter(mine).distinct().count()


def vehicle_violation_count(vehicle: Any) -> int:
    mine = Q(subject_type=SubjectType.VEHICLE, subject_id=vehicle.pk) | Q(
        registration__vehicle=vehicle
    )
    return EnfCase.objects.filter(mine).distinct().count()


def vehicle_accident_count(vehicle: Any) -> int:
    return EnfAccident.objects.filter(vehicle=vehicle).count()
