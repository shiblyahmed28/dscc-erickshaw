"""Reads of the shared licence record (X3.1).

Staff see licences through ``page.licences`` with its scope (ALL, or the wards / operating zones
of the premises; a licence without premises — a company or a driver — is only seen with an ALL
scope: unmapped fails closed, RBAC.md §6) and their organisation (DSCC and the police see every
organisation's licences, a manufacturer only its own). Citizens see only the licences they hold.
"""

from datetime import date, timedelta
from typing import Any

from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.iam.scoping import organisation_queryset, scope_queryset

from .enums import LicenceKind, LicenceStatus
from .models import Licence

PAGE = "page.licences"


def is_valid(licence: Licence, on: date | None = None) -> bool:
    """ACTIVE and inside its dates; a MODEL licence also needs a valid parent company licence."""
    on = on or timezone.localdate()
    if licence.status != LicenceStatus.ACTIVE or licence.valid_from > on:
        return False
    if licence.valid_until is not None and licence.valid_until < on:
        return False
    if licence.parent_id is not None:
        parent = licence.parent
        return parent is not None and is_valid(parent, on)
    return True


def manufacturer_licence(organisation_id: Any) -> Licence | None:
    """The company's live MANUFACTURER licence (ACTIVE or SUSPENDED), else its newest one."""
    if organisation_id is None:
        return None
    rows = Licence.objects.filter(kind=LicenceKind.MANUFACTURER, organisation_id=organisation_id)
    live = rows.filter(status__in=(LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED)).first()
    return live or rows.order_by("-issued_at").first()


def manufacturer_licence_valid(organisation_id: Any, on: date | None = None) -> bool:
    licence = manufacturer_licence(organisation_id)
    return licence is not None and is_valid(licence, on)


def _base() -> QuerySet[Licence]:
    return Licence.objects.select_related(
        "holder_person", "organisation", "ward", "parent", "issued_by", "subject_type"
    )


def staff_licences(user: Any, permission: str = PAGE) -> QuerySet[Licence]:
    """Licences the user may reach through ``permission`` (its scope), within their
    organisation's view."""
    qs = scope_queryset(
        _base(),
        user,
        permission,
        scope_paths={"WARD": "ward_id", "OP_ZONE": "ward__op_zone_id"},
    )
    return organisation_queryset(qs, user, "organisation_id", see_all_kinds=("DSCC", "POLICE"))


def filter_licences(
    qs: QuerySet[Licence], params: Any, today: date | None = None
) -> QuerySet[Licence]:
    """``kind``, ``status``, ``ward``, ``expiring`` (days ahead: ACTIVE licences ending within
    them), ``q`` (number or holder name)."""
    today = today or timezone.localdate()
    kind = (params.get("kind") or "").strip().upper()
    if kind:
        qs = qs.filter(kind=kind) if kind in LicenceKind.values else qs.none()
    status = (params.get("status") or "").strip().upper()
    if status:
        qs = qs.filter(status=status) if status in LicenceStatus.values else qs.none()
    ward = (params.get("ward") or "").strip()
    if ward:
        qs = qs.filter(ward_id=ward)
    expiring = (params.get("expiring") or "").strip()
    if expiring:
        days = int(expiring) if expiring.isdigit() else -1
        if not 0 <= days <= 3650:
            return qs.none()
        qs = qs.filter(
            status=LicenceStatus.ACTIVE,
            valid_until__gte=today,
            valid_until__lte=today + timedelta(days=days),
        )
    q = (params.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(licence_no__icontains=q)
            | Q(holder_person__name_bn__icontains=q)
            | Q(holder_person__name_en__icontains=q)
            | Q(organisation__name_bn__icontains=q)
            | Q(organisation__name_en__icontains=q)
        )
    return qs


def citizen_licences(user: Any) -> QuerySet[Licence]:
    """The licences the signed-in citizen holds (their linked person); nothing else."""
    person_id = getattr(user, "person_id", None)
    if person_id is None:
        return Licence.objects.none()
    return _base().filter(holder_person_id=person_id)


def subject_label(licence: Licence) -> dict[str, str]:
    """What the licence is about, in both languages (empty when it has no subject)."""
    subject = licence.subject if licence.subject_id else None
    if subject is None:
        return {"bn": "", "en": ""}
    bn = getattr(subject, "name_bn", "") or getattr(subject, "model_name", "") or str(subject)
    en = getattr(subject, "name_en", "") or getattr(subject, "model_name", "") or str(subject)
    return {"bn": str(bn), "en": str(en)}


def holder_label(licence: Licence) -> dict[str, str]:
    person, org = licence.holder_person, licence.organisation
    if org is not None:
        return {"bn": org.name_bn, "en": org.name_en or org.name_bn}
    if person is not None:
        return {"bn": person.name_bn, "en": person.name_en or person.name_bn}
    return {"bn": "", "en": ""}


def active_licences_counter(kind: str) -> Any:
    """X3.2: a person's active, unexpired licences of one kind (a part of the per-NID count)."""

    def count(person: Any, *, on: date | None = None, **_: Any) -> dict[str, int]:
        day = on or timezone.localdate()
        n = Licence.objects.filter(
            holder_person=person,
            kind=kind,
            status__in=(LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED),
            valid_until__gte=day,
        ).count()
        return {"licences": n}

    return count
