"""Reads of the shared licence record (X3.1).

Staff see licences through ``page.licences`` with its scope (ALL, or the wards / operating zones
of the premises; a licence without premises — a company or a driver — is only seen with an ALL
scope: unmapped fails closed, RBAC.md §6) and their organisation (DSCC and the police see every
organisation's licences, a manufacturer only its own). Citizens see only the licences they hold.
"""

from datetime import date, timedelta
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.core.permissions import user_has_permission
from apps.iam.enums import ScopeType
from apps.iam.scoping import organisation_queryset, scope_queryset
from apps.iam.selectors import effective_access
from apps.workflow.models import ApplicationDocument

from .enums import AppointmentStatus, LicenceKind, LicenceStatus, RoundStatus
from .models import Appointment, ChecklistRun, CommitteeMembership, CommitteeRound, Licence

PAGE = "page.licences"
# X4.1 (ADR-X37): who files cases may open the profile of any driving licence (a licence has no
# premises, so a police division scope could never reach it), to check the QR and file the case
FILE_CASE = "violation.record"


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


def readable_licences(user: Any) -> QuerySet[Licence]:
    """What the user may open one by one: their own scope of ``page.licences``, and for whoever
    files cases with a city-wide or police-division scope every driving licence (a zone officer
    files only about their zones' vehicles)."""
    scoped = staff_licences(user)
    wide = (ScopeType.ALL, ScopeType.POLICE_DIVISION)
    if not user_has_permission(user, FILE_CASE) or not any(
        s.type in wide for s in effective_access(user).scopes_for(FILE_CASE)
    ):
        return scoped
    return _base().filter(Q(pk__in=scoped.values("pk")) | Q(kind=LicenceKind.DRIVING))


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
        days = int(expiring) if expiring.isdecimal() else -1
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


def licence_documents(licence: Licence) -> QuerySet[ApplicationDocument]:
    """The files behind a licence (X3.1 profile): those of the application that made it and of
    its renewals. The caller has checked that the licence is within reach."""
    from .enums import LicenceEventType

    renewals = (
        licence.events.filter(type=LicenceEventType.RENEWED)
        .exclude(data__application="")
        .values_list("data__application", flat=True)
    )
    ids = [licence.source_application_id, *renewals]
    return (
        ApplicationDocument.objects.filter(
            application_id__in=[pk for pk in ids if pk], file__isnull=False
        )
        .select_related("application", "file")
        .order_by("created_at")
    )


def learner_permit_of(licence: Licence) -> Licence | None:
    """The learner permit that led to a DRIVING licence (X6.3, ADR-X54).

    The driving licence closes the permit, but the permit stays **readable**: it is the record of
    what the holder did between the learner stage and the licence, and ADR-X54 says it is shown
    on the driving licence's own page. The permit is found through the **same application** — the
    permit and the driving licence come out of one driving application.
    """
    from .enums import LicenceKind

    if licence.kind != LicenceKind.DRIVING:
        return None
    application_id = licence.source_application_id
    if application_id is None:
        return None
    return (
        Licence.objects.filter(source_application_id=application_id, kind=LicenceKind.LEARNER)
        .order_by("issued_at")
        .first()
    )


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


def _not_counted_already(rows: Any, person: Any, kind: str, day: date) -> Any:
    """X10.3 audit: one thing counts once. The person app already counts an old driver card
    (mapped to a licence by ``licensing.0008``) and a garage or charging point the person owns,
    so their licences are left out here."""
    from apps.person import counters

    if kind == "DRIVING":
        cards = counters.active_driver_cards(person, day).values_list("pk", flat=True)
        return rows.exclude(legacy_reference__in=[f"DRIVER_CARD:{pk}" for pk in cards])
    places = counters.owned_places(person, kind)
    if places is None:
        return rows
    return rows.exclude(
        subject_type=ContentType.objects.get_for_model(places.model),
        subject_id__in=places.values("pk"),
    )


def live_learner_permits(person: Any, *, on: date | None = None, **_: Any) -> dict[str, int]:
    """X10.3 audit (block A4): a live learner permit takes a place of the DRIVING limit. Its
    application waits in ISSUED (no longer an open application) until the exam is passed and the
    driving licence is issued, which closes the permit — so the two never count together."""
    day = on or timezone.localdate()
    rows = Licence.objects.filter(
        holder_person=person,
        kind=LicenceKind.LEARNER,
        status__in=(LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED),
        valid_until__gte=day,
    )
    return {"learner_permits": rows.count()}


def active_licences_counter(kind: str) -> Any:
    """X3.2: a person's active, unexpired licences of one kind (a part of the per-NID count)."""

    def count(person: Any, *, on: date | None = None, **_: Any) -> dict[str, int]:
        day = on or timezone.localdate()
        rows = Licence.objects.filter(
            holder_person=person,
            kind=kind,
            status__in=(LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED),
            valid_until__gte=day,
        )
        return {"licences": _not_counted_already(rows, person, kind, day).count()}

    return count


# ------------------------------------------------------------------ X3.3: appointments, checklists


# Committee-organisation users are not here: they reach an application only through their own
# committee's rounds (``committee_rounds``) or a visit they are put on, never by zone scope
STAFF_SIDE_KINDS = ("DSCC", "POLICE")


def is_staff_side(user: Any) -> bool:
    """A user of an organisation that works on licence applications."""
    from apps.iam.selectors import is_super_admin

    organisation = getattr(user, "organisation", None)
    return is_super_admin(user) or getattr(organisation, "kind", None) in STAFF_SIDE_KINDS


def assigned_application_ids(user: Any) -> QuerySet[Appointment, Any]:
    """Applications the user is assigned to through an appointment that was not cancelled. An
    assignment that came with a committee seat ends with the seat (X3.4): the appointment keeps
    who attended, and opens nothing any more."""
    return (
        Appointment.objects.filter(officers=user)
        .exclude(status=AppointmentStatus.CANCELLED)
        .exclude(application_id__in=_applications_of_left_committees(user))
        .values("application_id")
    )


def _applications_of_left_committees(user: Any) -> QuerySet[Any, Any]:
    """Applications of committees the user used to sit on, unless a committee they still sit on
    has a round of the same application."""
    current = my_committee_ids(user)
    left = (
        CommitteeMembership.objects.filter(user=user, to_at__isnull=False)
        .exclude(committee_id__in=current)
        .values("committee_id")
    )
    return (
        CommitteeRound.objects.filter(committee_id__in=left)
        .exclude(
            application_id__in=CommitteeRound.objects.filter(committee_id__in=current).values(
                "application_id"
            )
        )
        .values("application_id")
    )


CHECKLIST_CODES = ("checklist.fill", "page.checklists")


def committee_application_ids(user: Any) -> QuerySet[Any, Any]:
    """Applications that came to a committee the user sits on today (X5.3): its members fill the
    model test even when no visit put them on an appointment."""
    return (
        CommitteeRound.objects.filter(committee_id__in=my_committee_ids(user))
        .exclude(status=RoundStatus.CANCELLED)
        .values("application_id")
    )


def reaches_application(user: Any, permissions: tuple[str, ...], pk: Any) -> bool:
    """May the user act on this licence application's appointments and checklists through one of
    ``permissions``: in scope like every application (staff-side users only), or assigned."""
    from apps.iam.selectors import effective_access
    from apps.workflow import selectors as workflow_selectors

    if is_staff_side(user):
        access = effective_access(user)
        for code in permissions:
            if access.has(code) and (
                workflow_selectors.scope_applications(user, code).filter(pk=pk).exists()
            ):
                return True
    if any(code in CHECKLIST_CODES for code in permissions) and (
        committee_application_ids(user).filter(application_id=pk).exists()
    ):
        return True
    return assigned_application_ids(user).filter(application_id=pk).exists()


def _reachable_applications(user: Any, permission: str) -> Q:
    """Rows (with an ``application``) the user may reach through ``permission``: in scope like
    every application (a licence application has no zone, so only an all-zones holder) for staff
    of DSCC and the police, and for anyone the applications they are assigned to."""
    from apps.iam.selectors import effective_access
    from apps.workflow import selectors as workflow_selectors

    assigned = Q(application_id__in=assigned_application_ids(user))
    if permission in CHECKLIST_CODES:
        assigned |= Q(application_id__in=committee_application_ids(user))
    if not is_staff_side(user) or not effective_access(user).scopes_for(permission):
        return assigned
    in_scope = workflow_selectors.scope_applications(user, permission)
    return Q(application__in=in_scope) | assigned


def appointment_rows() -> QuerySet[Appointment]:
    """Appointments with what their serializer reads. **Unscoped**: for the answer to a write
    whose reach was checked before it, which may have taken the writer off the appointment."""
    return Appointment.objects.select_related(
        "application__applicant_person", "place", "slot"
    ).prefetch_related("officers", "history__actor")


def staff_appointments(user: Any, permission: str = "page.appointments") -> QuerySet[Appointment]:
    # an officer keeps sight of their own appointments, cancelled ones included
    mine = Q(officers=user) & ~Q(application_id__in=_applications_of_left_committees(user))
    ids = Appointment.objects.filter(_reachable_applications(user, permission) | mine).values("pk")
    return appointment_rows().filter(pk__in=ids)


def staff_runs(user: Any, permission: str = "page.checklists") -> QuerySet[ChecklistRun]:
    ids = ChecklistRun.objects.filter(_reachable_applications(user, permission)).values("pk")
    return ChecklistRun.objects.filter(pk__in=ids).select_related(
        "template", "application__applicant_person", "filled_by", "appointment"
    )


def may_read_checklist_photo(user: Any, file: Any) -> bool:
    """A checklist picture is read by whoever may see or fill a run it is attached to."""
    from apps.core.permissions import user_has_permission

    for code in ("page.checklists", "checklist.fill"):
        if user_has_permission(user, code) and (
            staff_runs(user, code).filter(answers__photo_id=file.pk).exists()
        ):
            return True
    return False


# ------------------------------------------------------------------ X3.4: committees


def my_committee_ids(user: Any) -> QuerySet[Any, Any]:
    """The committees the user sits on now."""
    return CommitteeMembership.objects.filter(user=user, to_at__isnull=True).values("committee_id")


def committee_rounds(user: Any) -> QuerySet[CommitteeRound]:
    """The rounds a user may read: those of the committees they sit on (``page.committee``) and,
    for DSCC and Police officers, those of the applications in their scope
    (``page.applications``). Nothing else."""
    from apps.core.permissions import user_has_permission
    from apps.workflow import selectors as workflow_selectors

    q = Q(pk__in=[])
    if user_has_permission(user, "page.committee"):
        q |= Q(committee_id__in=my_committee_ids(user))
    if is_staff_side(user) and user_has_permission(user, "page.applications"):
        q |= Q(application__in=workflow_selectors.scope_applications(user, "page.applications"))
    return CommitteeRound.objects.filter(q).select_related(
        "committee", "application__applicant_person", "step", "decided_by", "closed_by"
    )


def may_read_committee_file(user: Any, file: Any) -> bool:
    """A minutes attachment, or a document of an application, is read by whoever may read a
    round of it."""
    rounds = committee_rounds(user)
    return (
        rounds.filter(attachments__file_id=file.pk).exists()
        or ApplicationDocument.objects.filter(
            file_id=file.pk, application_id__in=rounds.values("application_id")
        ).exists()
    )
