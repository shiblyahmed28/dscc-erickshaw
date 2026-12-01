"""Enforcement selectors (W10.1): read-only helpers with division scoping."""

from typing import Any

from django.db.models import Q

from apps.iam.scoping import scope_queryset

from .enums import CLOSED_CASE_STATUSES, SubjectType
from .models import EnfAccident, EnfCase, EnfEvidence


def case_queryset() -> Any:
    return EnfCase.objects.select_related(
        "offence_type", "offence_fine", "police_division", "fine_invoice", "filed_by"
    ).prefetch_related("evidence__file")


# a vehicle case is in a zone through its registration, or (no registration yet) its application
CASE_SCOPE = {"POLICE_DIVISION": "police_division_id", "OP_ZONE": "registration__op_zone_id"}
CASE_SCOPE_APP = {"POLICE_DIVISION": "police_division_id", "OP_ZONE": "application__op_zone_id"}
ACCIDENT_SCOPE = {"POLICE_DIVISION": "police_division_id", "OP_ZONE": "vehicle__op_zone_id"}
READ_CASES = ("case.manage", "case.view")


def scoped_cases(user: Any, permission: str = "case.manage") -> Any:
    """Cases the user may see through ``permission``, narrowed by their division or zone scope."""
    by_reg = scope_queryset(case_queryset(), user, permission, scope_paths=CASE_SCOPE)
    by_app = scope_queryset(EnfCase.objects.all(), user, permission, scope_paths=CASE_SCOPE_APP)
    return case_queryset().filter(Q(pk__in=by_reg.values("pk")) | Q(pk__in=by_app.values("pk")))


def readable_cases(user: Any) -> Any:
    """Cases the user may read: through ``case.manage`` (police) or ``case.view`` (DSCC
    officers and the CRO, read-only; X1.3), each with its own scope."""
    ids = Q(pk__in=[])
    for code in READ_CASES:
        ids |= Q(pk__in=scoped_cases(user, code).values("pk"))
    return case_queryset().filter(ids)


def scoped_accidents(user: Any, permission: str = "accident.record") -> Any:
    qs = EnfAccident.objects.select_related(
        "vehicle", "driver_profile", "owner_person", "police_division", "reported_by"
    )
    return scope_queryset(qs, user, permission, scope_paths=ACCIDENT_SCOPE)


def may_read_evidence(user: Any, file: Any) -> bool:
    cases = readable_cases(user)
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


def case_is_about(case_id: Any, registration: Any, user: Any) -> bool:
    """Is the case one the user may read, still open (FILED), and about this registration's vehicle
    (filed on the registration, or on its vehicle as the subject)? Checked before a suspension
    links the case (X1.3)."""
    return (
        readable_cases(user)
        .filter(pk=case_id)
        .exclude(status__in=CLOSED_CASE_STATUSES)
        .filter(
            Q(registration_id=registration.pk)
            | Q(subject_type=SubjectType.VEHICLE, subject_id=registration.vehicle_id)
        )
        .exists()
    )
