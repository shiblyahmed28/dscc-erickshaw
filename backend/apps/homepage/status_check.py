"""The public "check my application" answer (X10.8, X9.4's ``next_action``).

It answers only when the application number **and** the mobile number both match; every other case
gives the same neutral "not found" (hard rule 19: a refusal never says whether the number exists).
What it returns holds no name, amount, due date, link or officer: the dated steps the citizen's own
timeline shows, and the next-step sentence.
"""

from typing import Any

from django.db.models import Q

from apps.citizen.next_actions import next_action
from apps.citizen.selectors import CITIZEN_EVENTS
from apps.iam.contact import ContactError, local_mobile, normalise_mobile
from apps.workflow.models import Application, ApplicationEvent

NO_MAX = 30


def _forms(mobile: str) -> list[str] | None:
    try:
        full = normalise_mobile(mobile)
    except ContactError:
        return None
    return [full, local_mobile(full)] if full else None


def lookup(*, application_no: str, mobile: str, lang: str) -> dict[str, Any] | None:
    number = str(application_no or "").strip()
    forms = _forms(str(mobile or ""))
    if not number or len(number) > NO_MAX or forms is None:
        return None
    app = (
        Application.objects.select_related("applicant_person", "created_by")
        .filter(application_no__iexact=number)
        .filter(
            Q(applicant_person__mobile__in=forms)
            | Q(created_by__user_type="CITIZEN", created_by__phone__in=forms)
        )
        .first()
    )
    if app is None:
        return None
    pick = 0 if lang == "bn" else 1
    timeline = [
        {"title": CITIZEN_EVENTS[ev.event][pick], "date": ev.at.date().isoformat()}
        for ev in ApplicationEvent.objects.filter(
            application=app, event__in=list(CITIZEN_EVENTS)
        ).order_by("at", "id")
    ]
    step = next_action(app)
    return {
        "found": True,
        "timeline": timeline,
        "next": {
            "title": step["title_bn"] if lang == "bn" else step["title_en"],
            "text": step["text_bn"] if lang == "bn" else step["text_en"],
            "party": step["blocking_party"],
        },
    }
