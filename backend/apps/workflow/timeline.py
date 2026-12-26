"""Timeline sources of the workflow app: application events for vehicles, persons, applications."""

from datetime import datetime
from typing import Any

from apps.core.timeline import MAX_LIMIT, TimelineItem, register_timeline_source

from .enums import LICENCE_TYPES
from .models import ApplicationEvent
from .selectors import scope_applications

EVENT_TITLES = {
    "CREATED": ("আবেদন তৈরি", "Application created"),
    "FORM_BOUGHT": ("ফরম কেনা হয়েছে", "Form bought"),
    "SUBMITTED": ("আবেদন জমা", "Application submitted"),
    "STEP_APPROVED": ("ধাপ অনুমোদিত", "Step approved"),
    "STEP_SKIPPED": ("ধাপ বাদ", "Step skipped"),
    "RETURNED": ("আবেদন ফেরত", "Application returned"),
    "CLARIFICATION_REQUESTED": ("ব্যাখ্যা চাওয়া হয়েছে", "Clarification requested"),
    "CLARIFIED": ("ব্যাখ্যা দেওয়া হয়েছে", "Clarified"),
    "ESCALATED": ("উচ্চতর স্তরে পাঠানো", "Escalated"),
    "APPROVED": ("আবেদন অনুমোদিত", "Application approved"),
    "REJECTED": ("আবেদন প্রত্যাখ্যাত", "Application rejected"),
    "ISSUED": ("ইস্যু করা হয়েছে", "Issued"),
    "APPEALED": ("আপিল", "Appealed"),
    "WITHDRAWN": ("আবেদন প্রত্যাহার", "Application withdrawn"),
    "COMMENT": ("মন্তব্য", "Comment"),
}


def _title(text: str, number: str) -> str:
    """A draft has no number until its form fee is paid (W5.2)."""
    return f"{text} · {number}" if number else text


def _items(events: Any, *, before: datetime | None, limit: int) -> list[TimelineItem]:
    if before is not None:
        events = events.filter(at__lt=before)
    out: list[TimelineItem] = []
    for ev in events.select_related("actor", "application").order_by("-at", "-id")[
        : min(limit, MAX_LIMIT + 1)
    ]:
        bn, en = EVENT_TITLES.get(ev.event, (ev.event, ev.event))
        if ev.event == "FORM_BOUGHT" and ev.application.type in LICENCE_TYPES:
            bn, en = "ফরম খোলা হয়েছে", "Form opened"  # a licence form is not bought
        actor = ev.actor
        out.append(
            {
                "at": ev.at,
                "kind": "application",
                "title_bn": _title(bn, ev.application.application_no),
                "title_en": _title(en, ev.application.application_no),
                "actor": (
                    {
                        "id": str(actor.pk),
                        "name_bn": actor.full_name_bn or actor.full_name_en or actor.email,
                        "name_en": actor.full_name_en or actor.full_name_bn or actor.email,
                    }
                    if actor
                    else None
                ),
                "link": f"/applications/{ev.application_id}",
            }
        )
    return out


def _visible_events(user: Any, **filters: Any) -> Any:
    apps = scope_applications(user).filter(**filters).values_list("pk", flat=True)
    return ApplicationEvent.objects.filter(application_id__in=apps)


def vehicle_source(
    vehicle_id: Any, *, user: Any, before: datetime | None, limit: int
) -> list[TimelineItem]:
    return _items(_visible_events(user, vehicle_id=vehicle_id), before=before, limit=limit)


def person_source(
    person_id: Any, *, user: Any, before: datetime | None, limit: int
) -> list[TimelineItem]:
    return _items(_visible_events(user, applicant_person_id=person_id), before=before, limit=limit)


def application_source(
    app_id: Any, *, user: Any, before: datetime | None, limit: int
) -> list[TimelineItem]:
    return _items(_visible_events(user, pk=app_id), before=before, limit=limit)


def register() -> None:
    register_timeline_source("vehicle", vehicle_source)
    register_timeline_source("person", person_source)
    register_timeline_source("application", application_source)
