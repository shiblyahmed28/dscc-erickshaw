"""Application reads. Visibility (docs/RBAC.md): OP_ZONE scope → ``op_zone_id``; the creator always
sees their own applications (a counter operator's OFFICE scope cannot map to a zone); a draft with
no zone yet is visible to its creator only."""

from typing import Any

from django.db.models import Q, QuerySet

from apps.iam.enums import ScopeType
from apps.iam.selectors import effective_access

from .enums import LIMIT_COUNTING_STATES, ApplicationState
from .models import Application

PAGE_PERMISSION = "page.applications"


def application_queryset() -> QuerySet[Application]:
    return Application.objects.select_related(
        "applicant_person", "vehicle", "op_zone", "assisted_by"
    ).order_by("-created_at")


def scope_applications(
    user: Any, permission: str = PAGE_PERMISSION, qs: QuerySet[Application] | None = None
) -> QuerySet[Application]:
    qs = application_queryset() if qs is None else qs
    scopes = effective_access(user).scopes_for(permission)
    own = Q(created_by=user)
    if not scopes:
        return qs.filter(own)
    if any(s.type == ScopeType.ALL for s in scopes):
        return qs.exclude(~own, state=ApplicationState.DRAFT, op_zone__isnull=True)
    zone_ids = [i for s in scopes if s.type == ScopeType.OP_ZONE for i in s.ids]
    cond = own | Q(op_zone_id__in=zone_ids) if zone_ids else own
    return qs.filter(cond)


def my_drafts(user: Any) -> QuerySet[Application]:
    return application_queryset().filter(created_by=user, state=ApplicationState.DRAFT)


def open_applications_of(person: Any) -> int:
    """Applications of this person that count against the per-NID limit."""
    return Application.objects.filter(
        applicant_person=person, state__in=LIMIT_COUNTING_STATES
    ).count()


def application_search(
    qs: QuerySet[Application],
    *,
    q: str = "",
    state: str = "",
    type: str = "",
    zone: str = "",
    flags: str = "",
    date_from: str = "",
    date_to: str = "",
) -> QuerySet[Application]:
    """Filter a (scoped) application queryset. ``q`` matches the application number, the owner's
    name or the vehicle's chassis/motor number; the NID is never matched."""
    from apps.fleet.services import normalise_serial

    term = q.strip()
    if term:
        norm = normalise_serial(term)
        qs = qs.filter(
            Q(application_no__icontains=term)
            | Q(applicant_person__name_bn__icontains=term)
            | Q(applicant_person__name_en__icontains=term)
            | Q(vehicle__chassis_no__contains=norm)
            | Q(vehicle__motor_no__contains=norm)
        )
    if state:
        qs = qs.filter(state=state)
    if type:
        qs = qs.filter(type=type)
    if zone:
        qs = qs.filter(op_zone__pk=zone)
    for flag in [f for f in flags.split(",") if f]:
        qs = qs.filter(flags__contains=[flag])
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)
    return qs


def applications_for_profile(
    user: Any, *, vehicle: Any = None, person: Any = None
) -> list[dict[str, Any]]:
    """Applications of a vehicle or of an applicant, inside the caller's scope (newest first);
    registered with the fleet profiles so fleet never imports workflow."""
    qs = scope_applications(user)
    if vehicle is not None:
        qs = qs.filter(vehicle=vehicle)
    elif person is not None:
        qs = qs.filter(applicant_person=person)
    else:
        return []
    return [
        {
            "id": str(a.pk),
            "application_no": a.application_no,
            "type": a.type,
            "state": a.state,
            "created_at": a.created_at,
            "link": f"/applications/{a.pk}",
        }
        for a in qs.exclude(state=ApplicationState.DRAFT).order_by("-created_at")[:20]
    ]
