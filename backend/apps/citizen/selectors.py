"""What a citizen may read: only their own person's applications and vehicles (docs/SECURITY.md §3).

Everything here filters on the signed-in user; a row that is not theirs is simply not found, so a
view answers 404 and never confirms that someone else's application exists.
"""

from typing import Any

from django.db.models import Q, QuerySet

from apps.fleet.models import Vehicle, VehicleOwnership
from apps.geo import selectors as geo_selectors
from apps.geo.models import Garage
from apps.workflow import selectors as workflow_selectors
from apps.workflow.enums import DRAFT_STATES, ISSUING_TYPES, LICENCE_TYPES, Channel, EventType
from apps.workflow.models import Application, ApplicationEvent


def my_applications(user: Any) -> QuerySet[Application]:
    """Applications of the citizen's person, plus their own drafts (a draft has no applicant).
    Licence applications have their own endpoints and pages (X3.2) and are left out here."""
    cond = Q(created_by=user, applicant_person__isnull=True)
    if user.person_id:
        cond |= Q(applicant_person_id=user.person_id)
    return workflow_selectors.application_queryset().filter(cond).exclude(type__in=LICENCE_TYPES)


def my_appealable_applications(user: Any) -> QuerySet[Application]:
    """The citizen's own applications, **including the licence ones** (X9.1 H.4 (5), ADR-X74).

    The citizen's *list* keeps the licence applications apart — they have their own pages (X3.2).
    The appeal, though, is the citizen's own right on a rejection and does not care what kind of
    application it is: a licence application is rejected the same way, with the same deadline and
    the same appeal, so it must be appealable from the portal like any other."""
    cond = Q(created_by=user, applicant_person__isnull=True)
    if user.person_id:
        cond |= Q(applicant_person_id=user.person_id)
    return workflow_selectors.application_queryset().filter(cond)


def get_application(user: Any, pk: Any) -> Application | None:
    try:
        return my_applications(user).filter(pk=pk).first()
    except ValueError, TypeError:  # not a UUID
        return None
    except Exception:  # django ValidationError for a malformed UUID
        return None


def get_appealable_application(user: Any, pk: Any) -> Application | None:
    """The citizen's own application, licence or not — what an appeal and a letter look up."""
    try:
        return my_appealable_applications(user).filter(pk=pk).first()
    except ValueError, TypeError:  # not a UUID
        return None
    except Exception:  # django ValidationError for a malformed UUID
        return None


def get_draft(user: Any, pk: Any) -> Application | None:
    """A draft or bought form the citizen may still edit (their own, ONLINE channel)."""
    app = get_application(user, pk)
    if app is None or app.created_by_id != user.pk or app.channel != Channel.ONLINE:
        return None
    return app if app.state in DRAFT_STATES and app.submitted_at is None else None


def person_has_submitted(person_id: Any) -> bool:
    """True once any application of this person has been submitted (identity then locks)."""
    return Application.objects.filter(
        applicant_person_id=person_id, submitted_at__isnull=False
    ).exists()


def my_vehicles(user: Any) -> QuerySet[Vehicle]:
    if not user.person_id:
        return Vehicle.objects.none()
    owned = VehicleOwnership.objects.filter(
        person_id=user.person_id, period__upper_inf=True
    ).values("vehicle")
    return Vehicle.objects.filter(pk__in=owned).select_related("model", "op_zone")


def approved_garages() -> QuerySet[Garage]:
    return geo_selectors.pickable_garages()


# events a citizen may see, with their own wording (never internal comments or officer names)
CITIZEN_EVENTS: dict[str, tuple[str, str]] = {
    EventType.CREATED: ("আবেদন শুরু হয়েছে", "Application started"),
    EventType.FORM_BOUGHT: ("ফরম কেনা হয়েছে", "Form bought"),
    EventType.SUBMITTED: ("আবেদন জমা হয়েছে", "Application submitted"),
    EventType.RETURNED: ("সংশোধনের জন্য ফেরত", "Returned for correction"),
    EventType.CLARIFICATION_REQUESTED: ("আরও তথ্য চাওয়া হয়েছে", "More information requested"),
    EventType.CLARIFIED: ("আপনার উত্তর পাঠানো হয়েছে", "Your answer was sent"),
    EventType.APPROVED: ("আবেদন অনুমোদিত", "Application approved"),
    EventType.REJECTED: ("আবেদন প্রত্যাখ্যাত", "Application rejected"),
    EventType.ISSUED: ("নিবন্ধন ইস্যু হয়েছে", "Registration issued"),
    EventType.APPEALED: ("আপিল করা হয়েছে", "Appeal filed"),
    EventType.WITHDRAWN: ("আবেদন প্রত্যাহার করা হয়েছে", "Application withdrawn"),
}

# a licence form is not bought: it opens when the application fee is paid, or at once without one
FORM_OPENED_EVENT = ("ফরম খোলা হয়েছে", "Form opened")
FITNESS_FAILED_EVENT = ("ফিটনেস পরিদর্শনে উত্তীর্ণ হয়নি", "Fitness inspection not passed")


def citizen_timeline(app: Application, user: Any) -> list[dict[str, Any]]:
    """Visible events, oldest first. Who acted is only ``you``, ``office``, ``police`` or
    ``system``."""
    rows = ApplicationEvent.objects.filter(application=app, event__in=list(CITIZEN_EVENTS))
    out: list[dict[str, Any]] = []
    for ev in rows.order_by("at", "id"):
        bn, en = CITIZEN_EVENTS[ev.event]
        if ev.event == EventType.FORM_BOUGHT and app.type in LICENCE_TYPES:
            bn, en = FORM_OPENED_EVENT
        by = "system" if ev.actor_id is None else "you" if ev.actor_id == user.pk else "office"
        if ev.event == EventType.REJECTED and ev.data.get("fitness_failed"):
            # the police inspection failed; the application itself is not rejected
            (bn, en), by = FITNESS_FAILED_EVENT, "police"
        item: dict[str, Any] = {
            "at": ev.at,
            "event": ev.event,
            "title_bn": bn,
            "title_en": en,
            "by": by,
        }
        # a registration's decision clock starts with the registration fee (Rule 4(3)): the tracker
        # shows its date then; a date counted from the submit would promise too early (X11, I-50)
        if (
            ev.event == EventType.SUBMITTED
            and app.type not in ISSUING_TYPES
            and ev.data.get("sla_due_on")
        ):
            item["sla_due_on"] = ev.data["sla_due_on"]
        out.append(item)
    return out


def return_reason(app: Application) -> str:
    """Why the office sent the application back (the latest RETURNED event), shown to the owner."""
    ev = (
        ApplicationEvent.objects.filter(application=app, event=EventType.RETURNED)
        .order_by("-at", "-id")
        .first()
    )
    return str(ev.data.get("reason", "")) if ev else ""


def with_next_step(user: Any) -> list[tuple[Application, dict[str, Any]]]:
    """Each of the citizen's applications (licence ones included) with its next step."""
    from .next_actions import next_action

    apps = my_appealable_applications(user).select_related("vehicle")
    return [(app, next_action(app, user)) for app in apps]


def waiting_for_citizen(
    rows: list[tuple[Application, dict[str, Any]]],
) -> list[tuple[Application, dict[str, Any]]]:
    """Those that wait for the citizen: the earliest due date first, then the longest waiting."""
    from .next_actions import CITIZEN

    mine = [r for r in rows if r[1]["blocking_party"] == CITIZEN]
    mine.sort(key=lambda r: (r[1]["due_at"] is None, r[1]["due_at"] or "", r[0].updated_at))
    return mine


def needs_action(user: Any) -> list[tuple[Application, dict[str, Any]]]:
    """X9.4: the citizen's applications that wait for **them** (licence ones included)."""
    return waiting_for_citizen(with_next_step(user))
