"""Application reads. Visibility (docs/RBAC.md): OP_ZONE scope → ``op_zone_id``; the creator always
sees their own applications (a counter operator's OFFICE scope cannot map to a zone); a draft with
no zone yet is visible to its creator only."""

from typing import Any

from django.db.models import Q, QuerySet

from apps.iam.enums import ScopeType
from apps.iam.selectors import effective_access

from .enums import (
    DRAFT_STATES,
    ISSUED_STATES,
    LICENCE_DRAFT_STATES,
    LIMIT_COUNTED_TYPES,
    LIMIT_COUNTING_STATES,
    TERMINAL_STATES,
    ApplicationState,
    ApplicationType,
    DocStatus,
    DocType,
)
from .models import Application, ApplicationDocument

PAGE_PERMISSION = "page.applications"


def application_queryset() -> QuerySet[Application]:
    return Application.objects.select_related(
        "applicant_person", "vehicle", "op_zone", "assisted_by"
    ).order_by("-created_at")


# what lists applications, and what opens one (the review screen: anyone with the approval inbox)
LIST_PERMISSIONS = ("page.applications", "application.view")
DETAIL_PERMISSIONS = (*LIST_PERMISSIONS, "page.approvals")


def visible_applications(user: Any, codes: tuple[str, ...]) -> QuerySet[Application]:
    """Applications a staff user sees through any of ``codes``, each with its own scope. Drafts
    have their own endpoints; a submitted request that waits for its fee is included."""
    access = effective_access(user)
    held = [c for c in codes if access.has(c)] or [codes[0]]
    qs: QuerySet[Application] = application_queryset().none()
    for code in held:
        qs = qs | scope_applications(user, code)
    return qs.exclude(state=ApplicationState.DRAFT, submitted_at__isnull=True)


def scope_applications(
    user: Any, permission: str = PAGE_PERMISSION, qs: QuerySet[Application] | None = None
) -> QuerySet[Application]:
    qs = application_queryset() if qs is None else qs
    scopes = effective_access(user).scopes_for(permission)
    own = Q(created_by=user)
    if not scopes:
        return qs.filter(own)
    if any(s.type == ScopeType.ALL for s in scopes):
        # a form that is not submitted and has no zone yet (a draft, a bought form) is its
        # creator's alone: its zone is chosen in Form-1
        # X3.2: a licence application before its submit (fee due, form open) is the applicant's
        return qs.exclude(
            ~own, state__in=(*DRAFT_STATES, *LICENCE_DRAFT_STATES), op_zone__isnull=True
        )
    zone_ids = [i for s in scopes if s.type == ScopeType.OP_ZONE for i in s.ids]
    cond = own | Q(op_zone_id__in=zone_ids) if zone_ids else own
    return qs.filter(cond)


def my_drafts(user: Any) -> QuerySet[Application]:
    return application_queryset().filter(created_by=user, state__in=DRAFT_STATES)


def open_applications_of(person: Any) -> int:
    """Applications of this person that count against the per-NID limit."""
    return Application.objects.filter(
        applicant_person=person, state__in=LIMIT_COUNTING_STATES, type__in=LIMIT_COUNTED_TYPES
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
    registered with the fleet profiles so fleet never imports workflow.

    **Every** application is listed, not the first twenty: REVISION_W §"Request numbers" says the
    vehicle, owner and driver profiles list *all* application numbers, and a profile that hides
    the older ones cannot answer "what else did this owner apply for". The list stays small in
    practice — a vehicle has a handful of applications in its life — and the truncation was a
    silent cap (W11.1 follow-up).
    """
    qs = scope_applications(user)
    if vehicle is not None:
        qs = qs.filter(vehicle=vehicle)
    elif person is not None:
        # theirs, and the driver changes that name them (the applicant of those is the owner)
        qs = qs.filter(
            Q(applicant_person=person)
            | Q(
                type=ApplicationType.DRIVER_CHANGE,
                form_data__request__driver_person_id=str(person.pk),
            )
        )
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
        for a in qs.exclude(state=ApplicationState.DRAFT, submitted_at__isnull=True).order_by(
            "-created_at"
        )
    ]


def documents_for_profile(*, vehicle: Any = None, person: Any = None) -> list[dict[str, Any]]:
    """Uploaded documents and photos for a profile (R2.3, R-D40): every staff member may see them
    in any zone, so this is not zone-scoped; drafts are left out. Registered with the fleet
    profiles."""
    from apps.person.models import PersonDocument

    docs = ApplicationDocument.objects.filter(file__isnull=False).select_related(
        "application", "file"
    )
    out: list[dict[str, Any]] = []
    if vehicle is not None:
        docs = docs.filter(application__vehicle=vehicle)
    elif person is not None:
        docs = docs.filter(application__applicant_person=person)
    else:
        return []
    for d in docs.exclude(application__state=ApplicationState.DRAFT).order_by("-created_at")[:60]:
        out.append(
            {
                "id": f"app:{d.pk}",
                "file": str(d.file_id),
                "name": d.file.original_name if d.file else "",
                "kind": d.doc_type,
                "origin": "APPLICATION",
                "application_no": d.application.application_no,
                "status": d.status,
                "created_at": d.created_at,
            }
        )
    if person is not None:
        for p in PersonDocument.objects.filter(person=person).select_related("file")[:60]:
            out.append(
                {
                    "id": f"person:{p.pk}",
                    "file": str(p.file_id),
                    "name": p.file.original_name,
                    "kind": p.doc_type,
                    "origin": "PERSON",
                    "application_no": "",
                    "status": p.status,
                    "created_at": p.created_at,
                }
            )
    return out


def open_transfer(vehicle_id: Any) -> Application | None:
    """The ownership transfer of this vehicle that is not decided yet."""
    return (
        Application.objects.filter(
            vehicle_id=vehicle_id, type=ApplicationType.TRANSFER, submitted_at__isnull=False
        )
        .exclude(state__in=TERMINAL_STATES)
        .order_by("-created_at")
        .first()
    )


def photo_for_profile(person: Any) -> tuple[str, str] | None:
    """The photo the owner's card shows (X17): the first printable candidate of the owner's newest
    live registration, so the profile and the card never show two different faces. Without a live
    registration: the PHOTO document of the latest issued application of this owner."""
    from apps.core import photos
    from apps.core.models import File
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration

    reg = (
        Registration.objects.filter(owner_person=person, status__in=LIVE_REGISTRATION_STATUSES)
        .order_by("-created_at")
        .first()
    )
    for file_id, source in card_photo_candidates(reg, person) if reg is not None else ():
        file = File.objects.filter(pk=file_id).first()
        if file is not None and photos.printable(file):
            return file_id, "PERSON" if source.startswith("PERSON") else "APPLICATION"
    doc = (
        ApplicationDocument.objects.filter(
            application__applicant_person=person,
            application__state__in=ISSUED_STATES,
            doc_type=DocType.PHOTO,
            file__isnull=False,
        )
        .exclude(status=DocStatus.REJECTED)
        .order_by("-application__created_at", "-created_at")
        .first()
    )
    return (str(doc.file_id), "APPLICATION") if doc else None


def card_photo_candidates(registration: Any, person: Any) -> list[tuple[str, str]]:
    """(file id, source) of every photo the card may show, best first (X17):

    1. the owner's PHOTO of **this registration's application**, whatever state the application is
       in at print time, while the owner is still its applicant (after a transfer the new owner
       is not, and the old owner's face is never printed for them);
    2. the PHOTOs of the same owner's issued applications, newest first;
    3. the owner's verified person photo documents, newest first, then the person's own photo.

    A registration application carries owner photos only (a driver has no photo document in it).
    A rejected document, the NID copy and any other document type are never listed. The card
    takes the first one it can read, so an unreadable photo never hides a good one.
    """
    from apps.person.enums import DocumentStatus, DocumentType
    from apps.person.models import PersonDocument

    found: list[tuple[str, str]] = []

    def add(file_id: Any, source: str) -> None:
        if file_id and all(f != str(file_id) for f, _ in found):
            found.append((str(file_id), source))

    # a verified photo of the person added after the registration corrects the one it was issued
    # with (a wrong picture could not be replaced before; X17 review)
    own_photos = PersonDocument.objects.filter(
        person=person, doc_type=DocumentType.PHOTO, status=DocumentStatus.VERIFIED
    ).order_by("-created_at")
    for own in own_photos.filter(created_at__gt=registration.created_at):
        add(own.file_id, "PERSON_DOCUMENT")
    app = (
        Application.objects.filter(pk=registration.application_id).first()
        if registration.application_id
        else None
    )
    if app is not None and app.applicant_person_id == person.pk:
        docs = list(
            ApplicationDocument.objects.filter(
                application=app, doc_type=DocType.PHOTO, file__isnull=False
            ).exclude(status=DocStatus.REJECTED)
        )
        docs.sort(key=lambda d: (d.status == DocStatus.VERIFIED, d.created_at), reverse=True)
        for doc in docs:
            add(doc.file_id, "REGISTRATION_APPLICATION")
    for doc in (
        ApplicationDocument.objects.filter(
            application__applicant_person=person,
            application__state__in=ISSUED_STATES,
            doc_type=DocType.PHOTO,
            file__isnull=False,
        )
        .exclude(status=DocStatus.REJECTED)
        .order_by("-application__created_at", "-created_at")
    ):
        add(doc.file_id, "ISSUED_APPLICATION")
    for own in own_photos:
        add(own.file_id, "PERSON_DOCUMENT")
    add(person.photo_file_id, "PERSON")
    return found


def card_photo(registration: Any, person: Any) -> tuple[str, str] | None:
    """The first of ``card_photo_candidates`` (the photo the card prefers), or None."""
    candidates = card_photo_candidates(registration, person)
    return candidates[0] if candidates else None
