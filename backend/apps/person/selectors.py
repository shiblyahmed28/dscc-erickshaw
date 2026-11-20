"""Person reads. Persons are a city-wide master (no zone scope, RBAC.md): lists carry only
non-sensitive columns and the serializers mask the NID and mobile by permission."""

from uuid import UUID

from django.db.models import Q, QuerySet

from apps.core import pii

from .models import Person


def person_queryset() -> QuerySet[Person]:
    return Person.objects.select_related(
        "owner_profile", "driver_profile", "present_ward"
    ).order_by("name_en", "name_bn", "id")


def lookup_by_nid(nid: str) -> Person | None:
    """Exact match through the keyed hash. Raises ``NID_INVALID_FORMAT`` for a malformed NID."""
    digest = pii.nid_hash(pii.validate_nid(nid))
    return person_queryset().filter(nid_hash=digest).first()


def search_persons(
    *,
    q: str = "",
    is_owner: bool | None = None,
    is_driver: bool | None = None,
    verify_status: str = "",
    ward: str = "",
) -> QuerySet[Person]:
    """Search by partial name (Bangla or English, trigram-indexed), exact owner_no / driver_no /
    mobile, or the last four NID digits. A full NID is never matched here (use ``lookup_by_nid``
    through POST) so it cannot end up in a URL."""
    qs = person_queryset()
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
    return qs


def get_person(person_id: UUID | str) -> Person | None:
    """One person by id (other apps call this instead of touching the model)."""
    return Person.objects.filter(pk=person_id).first()
