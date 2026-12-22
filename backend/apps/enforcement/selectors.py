"""Enforcement selectors (W10.1): read-only helpers with division scoping."""

from typing import Any

from django.db.models import Case, Q, When

from apps.iam.scoping import scope_queryset

from .enums import CLOSED_CASE_STATUSES, CaseStatus, SubjectType
from .models import EnfAccident, EnfAccidentFile, EnfCase, EnfEvidence


def case_queryset() -> Any:
    return EnfCase.objects.select_related(
        "offence_type",
        "offence_fine",
        "police_division",
        "fine_invoice",
        "fine_invoice__payee",
        "fine_invoice__payer_person",
        "fine_invoice__registration",
        "fine_invoice__application",
        "fine_invoice__mushak",
        "filed_by",
        "owner_person",
        "vehicle_owner_person",
        "driver_profile__person",
        "registration",
        "ward",
    ).prefetch_related("evidence__file", "fine_invoice__lines")


# a vehicle case is in a zone through its registration, or (no registration yet) its application
CASE_SCOPE = {"POLICE_DIVISION": "police_division_id", "OP_ZONE": "registration__op_zone_id"}
CASE_SCOPE_APP = {"POLICE_DIVISION": "police_division_id", "OP_ZONE": "application__op_zone_id"}
ACCIDENT_SCOPE = {
    "POLICE_DIVISION": "police_division_id",
    "OP_ZONE": "vehicles__vehicle__op_zone_id",
}
READ_CASES = ("case.manage", "case.view")
# who reads accidents: police who investigate or record them, and case readers (X4.2)
READ_ACCIDENTS = ("accident.manage", "accident.record", "case.view")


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


def accident_queryset() -> Any:
    return EnfAccident.objects.select_related(
        "police_division", "ward", "reported_by", "resolved_by"
    ).prefetch_related(
        "vehicles__vehicle",
        "vehicles__owner_person",
        "vehicles__driver_profile__person",
        "people__person",
        "files__file",
    )


def scoped_accidents(user: Any, permission: str = "accident.record") -> Any:
    """Accidents the user may reach through ``permission``: their police divisions, or (a zone
    officer) those with a vehicle of their zones. Filtered through ids, so never twice."""
    scoped = scope_queryset(EnfAccident.objects.all(), user, permission, scope_paths=ACCIDENT_SCOPE)
    return accident_queryset().filter(pk__in=scoped.values("pk"))


def readable_accidents(user: Any) -> Any:
    ids = Q(pk__in=[])
    for code in READ_ACCIDENTS:
        ids |= Q(pk__in=scoped_accidents(user, code).values("pk"))
    return accident_queryset().filter(ids)


def may_read_evidence(user: Any, file: Any) -> bool:
    """Evidence of a case, or a photo of an accident, the user may read."""
    return bool(
        EnfEvidence.objects.filter(file_id=file.pk, case__in=readable_cases(user)).exists()
        or EnfAccidentFile.objects.filter(
            file_id=file.pk, accident__in=readable_accidents(user)
        ).exists()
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
    # the owner of the day of filing, never whoever owns the registration now
    mine = _person_filter(person, Q(vehicle_owner_person=person))
    return EnfCase.objects.filter(mine).distinct().count()


def person_accidents(person: Any) -> Q:
    """Accidents a person is in: as a vehicle's owner that day, as its driver, or named."""
    mine = Q(vehicles__owner_person=person) | Q(people__person=person)
    driver = getattr(person, "driver_profile", None)
    if driver is not None:  # never ``driver_profile=None``: it would match every row without one
        mine |= Q(vehicles__driver_profile=driver)
    return mine


def person_accident_count(person: Any) -> int:
    return EnfAccident.objects.filter(person_accidents(person)).distinct().count()


def vehicle_violation_count(vehicle: Any) -> int:
    mine = Q(subject_type=SubjectType.VEHICLE, subject_id=vehicle.pk) | Q(
        registration__vehicle=vehicle
    )
    return EnfCase.objects.filter(mine).distinct().count()


def vehicle_accident_count(vehicle: Any) -> int:
    return EnfAccident.objects.filter(vehicles__vehicle=vehicle).distinct().count()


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


def citizen_cases(person_id: Any) -> Any:
    """The cases a citizen is part of: they pay the fine, their vehicle was involved (as owner at
    filing) or they were the identified driver. Nothing else; no person, no rows."""
    if person_id is None:
        return EnfCase.objects.none()
    return (
        case_queryset()
        .filter(
            Q(owner_person_id=person_id)
            | Q(vehicle_owner_person_id=person_id)
            | Q(driver_profile__person_id=person_id)
        )
        # open cases first: the page shows a limited number and must not lose an unpaid fine
        .order_by(Case(When(status=CaseStatus.FILED, then=0), default=1), "-filed_at", "-case_no")
    )
