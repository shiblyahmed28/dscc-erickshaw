"""What a citizen may read: only their own person's applications and vehicles (docs/SECURITY.md §3).

Everything here filters on the signed-in user; a row that is not theirs is simply not found, so a
view answers 404 and never confirms that someone else's application exists.
"""

from typing import Any

from django.db.models import Q, QuerySet

from apps.fleet.models import Vehicle, VehicleOwnership
from apps.geo.enums import GarageStatus
from apps.geo.models import Garage
from apps.workflow import selectors as workflow_selectors
from apps.workflow.enums import ApplicationState, Channel, EventType
from apps.workflow.models import Application, ApplicationEvent


def my_applications(user: Any) -> QuerySet[Application]:
    """Applications of the citizen's person, plus their own drafts (a draft has no applicant)."""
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


def get_draft(user: Any, pk: Any) -> Application | None:
    """A draft the citizen may still edit (their own, ONLINE channel)."""
    app = get_application(user, pk)
    if app is None or app.created_by_id != user.pk or app.channel != Channel.ONLINE:
        return None
    if app.state != ApplicationState.DRAFT:
        return None
    from apps.workflow import billing

    # confirmed and waiting for its form fee: no more edits (the amount is on the invoice)
    return None if billing.awaiting_form_fee(app) else app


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
    return (
        Garage.objects.filter(is_active=True, status=GarageStatus.APPROVED)
        .select_related("ward__op_zone")
        .order_by("garage_no")
    )


# events a citizen may see, with their own wording (never internal comments or officer names)
CITIZEN_EVENTS: dict[str, tuple[str, str]] = {
    EventType.CREATED: ("আবেদন শুরু হয়েছে", "Application started"),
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


def citizen_timeline(app: Application, user: Any) -> list[dict[str, Any]]:
    """Visible events, oldest first. Who acted is only ``you``, ``office`` or ``system``."""
    rows = ApplicationEvent.objects.filter(application=app, event__in=list(CITIZEN_EVENTS))
    out: list[dict[str, Any]] = []
    for ev in rows.order_by("at", "id"):
        bn, en = CITIZEN_EVENTS[ev.event]
        by = "system" if ev.actor_id is None else "you" if ev.actor_id == user.pk else "office"
        item: dict[str, Any] = {
            "at": ev.at,
            "event": ev.event,
            "title_bn": bn,
            "title_en": en,
            "by": by,
        }
        if ev.event == EventType.SUBMITTED and ev.data.get("sla_due_on"):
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
