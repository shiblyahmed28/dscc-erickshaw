"""Enforcement selectors (W10.1): read-only helpers with division scoping."""

from typing import Any

from django.db.models import Q

from apps.iam.scoping import scope_queryset

from .enums import SubjectType
from .models import EnfAccident, EnfCase, EnfEvidence


def case_queryset() -> Any:
    return EnfCase.objects.select_related(
        "offence_type", "police_division", "fine_invoice", "filed_by"
    ).prefetch_related("evidence__file")


CASE_SCOPE = {"POLICE_DIVISION": "police_division_id", "OP_ZONE": "registration__op_zone_id"}
ACCIDENT_SCOPE = {"POLICE_DIVISION": "police_division_id", "OP_ZONE": "vehicle__op_zone_id"}


def scoped_cases(user: Any, permission: str = "case.manage") -> Any:
    """Cases the user may see through ``permission``, narrowed by their division or zone scope."""
    return scope_queryset(case_queryset(), user, permission, scope_paths=CASE_SCOPE)


def scoped_accidents(user: Any, permission: str = "accident.record") -> Any:
    qs = EnfAccident.objects.select_related(
        "vehicle", "driver_profile", "owner_person", "police_division", "reported_by"
    )
    return scope_queryset(qs, user, permission, scope_paths=ACCIDENT_SCOPE)


def may_read_evidence(user: Any, file: Any) -> bool:
    cases = scoped_cases(user, "case.manage")
    return bool(EnfEvidence.objects.filter(file_id=file.pk, case__in=cases).exists())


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
    mine = _person_filter(person, Q(pk__in=[]))  # the accident keeps that day's owner
    return EnfAccident.objects.filter(mine).distinct().count()


def vehicle_violation_count(vehicle: Any) -> int:
    mine = Q(subject_type=SubjectType.VEHICLE, subject_id=vehicle.pk) | Q(
        registration__vehicle=vehicle
    )
    return EnfCase.objects.filter(mine).distinct().count()


def vehicle_accident_count(vehicle: Any) -> int:
    return EnfAccident.objects.filter(vehicle=vehicle).count()
