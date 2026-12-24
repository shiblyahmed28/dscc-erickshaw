"""Person reads. Persons are a city-wide master (no zone scope, RBAC.md): the serializers
show the NID and mobile in full to every reader (X2.1, ADR-X01)."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from django.db.models import Exists, OuterRef, Q, QuerySet

from apps.core import pii
from apps.iam import contact

from .models import NidCheck, Person


def person_queryset() -> QuerySet[Person]:
    return Person.objects.select_related(
        "owner_profile", "driver_profile", "present_ward"
    ).order_by("name_en", "name_bn", "id")


def lookup_by_nid(nid: str) -> Person | None:
    """Exact match through the keyed hash. Raises ``NID_INVALID_FORMAT`` for a malformed NID."""
    digest = pii.nid_hash(pii.validate_nid(nid))
    return person_queryset().filter(nid_hash=digest).first()


def similar_persons(
    *, name_bn: str = "", date_of_birth: Any = None, mobile: str = "", limit: int = 5
) -> QuerySet[Person]:
    """People who may be the same as one being added without a NID: same name and date of birth,
    or the same mobile number. Shown as a hint; it never blocks anything."""
    cond = Q(pk__in=[])
    if name_bn.strip() and date_of_birth:
        cond |= Q(name_bn__iexact=name_bn.strip(), date_of_birth=date_of_birth)
    if mobile.strip():
        cond |= Q(mobile=mobile.strip())
    return person_queryset().filter(cond)[:limit]


def _licence_applications(application_model: Any) -> Any:
    """Submitted driving licence applications of the outer person."""
    return application_model.objects.filter(
        applicant_person_id=OuterRef("pk"), type="DRIVING_LICENCE", submitted_at__isnull=False
    )


def search_persons(
    *,
    q: str = "",
    is_owner: bool | None = None,
    is_driver: bool | None = None,
    verify_status: str = "",
    ward: str = "",
    over_limit: bool | None = None,
) -> QuerySet[Person]:
    """Search by partial name (Bangla or English, trigram-indexed), exact owner_no / driver_no /
    mobile, or the last four NID digits. A full NID is never matched here (use ``lookup_by_nid``
    through POST) so it cannot end up in a URL."""
    qs = person_queryset()
    if is_driver:
        from apps.workflow.models import Application

        qs = qs.annotate(has_licence_application=Exists(_licence_applications(Application)))
    term = q.strip()
    if term:
        digits = pii.normalise_nid(term)
        cond = (
            Q(name_bn__icontains=term)
            | Q(name_en__icontains=term)
            | Q(owner_profile__owner_no__iexact=term)
            | Q(driver_profile__driver_no__iexact=term)
            | Q(mobile=term)
        )
        try:
            # "01…", "+8801…" and Bangla digits are one number
            if mobile := contact.normalise_mobile(term):
                cond |= Q(mobile=mobile)
        except contact.ContactError:
            pass
        if digits.isascii() and digits.isdigit():
            cond |= Q(mobile=digits)
            if len(digits) == 4:
                cond |= Q(nid_last4=digits)
        qs = qs.filter(cond)
    if is_owner is not None:
        qs = qs.filter(owner_profile__isnull=not is_owner)
    if is_driver is not None:
        qs = qs.filter(driver_profile__isnull=not is_driver)
    if verify_status:
        qs = qs.filter(nid_verify_status=verify_status)
    if ward:
        qs = qs.filter(present_ward__pk=ward)
    if over_limit:  # owners the nightly scan flagged as holding more registrations than the limit
        qs = qs.filter(owner_profile__over_limit_flag=True)
    return qs


def get_person(person_id: UUID | str) -> Person | None:
    """One person by id (other apps call this instead of touching the model)."""
    return Person.objects.filter(pk=person_id).first()


# Counters of registrations/applications held by a person elsewhere in the system. Apps above
# `person` (workflow now, fleet registrations in P3.4) register theirs; person never imports them.
_registration_counters: list[Callable[[Person], int]] = []


def register_registration_counter(counter: Callable[[Person], int]) -> None:
    if counter not in _registration_counters:
        _registration_counters.append(counter)


def nid_registration_count(person: Person) -> int:
    """Registrations and open applications counted against this person's NID (BUSINESS_RULES §6):
    everything the registered counters report plus the declared registrations in other City
    Corporations. The caller compares ``count + 1`` with the limit."""
    declared = getattr(getattr(person, "owner_profile", None), "declared_regs_other_cc", 0)
    elsewhere = intercc_count(person)
    return declared + elsewhere + sum(counter(person) for counter in _registration_counters)


def intercc_count(person: Person) -> int:
    """E-rickshaw registrations held in other City Corporations according to the national hub
    (X2.6); 0 for a person without a NID or while the hub cannot be asked."""
    from . import nid_limits

    totals, _ok = nid_limits.other_cities(person)
    return sum(totals.get("ERICKSHAW", {}).values())


def get_by_nid_hash(digest: str) -> Person | None:
    return Person.objects.filter(nid_hash=digest).first()


def recent_nid_checks(person: Person, limit: int = 5) -> list[NidCheck]:
    return list(NidCheck.objects.filter(person=person).select_related("checked_by")[:limit])
