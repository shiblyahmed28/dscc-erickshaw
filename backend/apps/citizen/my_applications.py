"""``/citizen/my-applications/`` (M3.2): the mobile app's list and application page.

The web page puts them together from several calls and its own words; the app has no status words
or rules of its own, so each answer here carries the words and **what the citizen may do now**.
The actions themselves are the web's (``/citizen/applications/{id}/…``)."""

from typing import Any

from django.conf import settings

from apps.compliance import services as compliance_services
from apps.core import city, files
from apps.core.i18n import bn_digits
from apps.notify import labels
from apps.police import selectors as police_selectors
from apps.police import services as police_services
from apps.police.enums import MAX_PROPOSED_DATES, OPEN_STATUSES, BookingMode, BookingStatus
from apps.workflow import licence_apps, required_documents, tracker, transitions
from apps.workflow.enums import LICENCE_TYPES, DocStatus, DocType
from apps.workflow.enums import ApplicationState as S

from . import my_licence_form, selectors, services
from .next_actions import COMMITTEE, DSCC, NONE, POLICE, target_for

# what the chip's colour says; every other state is grey
_COLOURS = {
    "green": (S.FITNESS_COMPLETED, S.REGISTERED, S.READY_FOR_COLLECTION, S.COLLECTED,
              S.EXAM_PASSED, S.ISSUED),
    "amber": (S.FITNESS_FEE_DUE, S.REGISTRATION_FEE_DUE, S.APP_FEE_DUE, S.LICENCE_FEE_DUE,
              S.RETURNED, S.APPEALED),
    "red": (S.FITNESS_FAILED, S.EXAM_FAILED, S.REJECTED),
}  # fmt: skip
_COLOUR_OF: dict[str, str] = {
    str(state): colour for colour, states in _COLOURS.items() for state in states
}

_PARTY = {
    "CITIZEN": ("আপনি", "you"),
    DSCC: ("{city_short_bn}", "{city_short_en}"),
    POLICE: ("পুলিশ", "the police"),
    COMMITTEE: ("কমিটি", "the committee"),
    NONE: ("", ""),
}
_BY = {
    "you": ("আপনি", "You"),
    "office": ("{city_short_bn} কার্যালয়", "{city_short_en} office"),
    "police": ("পুলিশ", "Police"),
    "system": ("ব্যবস্থা", "System"),
}

DOCUMENT_NAMES: dict[str, tuple[str, str]] = {
    DocType.NID_COPY: ("এনআইডি কপি", "NID copy"),
    DocType.PHOTO: ("ছবি", "Photo"),
    DocType.FEE_RECEIPT: ("ফি-র রসিদ", "Fee receipt"),
    DocType.FITNESS_CERT: ("ফিটনেস সনদ", "Fitness certificate"),
    DocType.BUET_CLEARANCE: ("বুয়েটের ছাড়পত্র", "BUET clearance"),
    DocType.INSURANCE: ("বিমা", "Insurance"),
    DocType.OWNERSHIP_PROOF: ("মালিকানার প্রমাণ", "Ownership proof"),
    DocType.OTHER: ("অন্যান্য", "Other"),
}
_SIGNATURE = ("স্বাক্ষর", "Signature")
# what may be added to a returned application (``AddDocumentSerializer``)
RETURN_DOCUMENTS = (
    DocType.NID_COPY, DocType.PHOTO, DocType.FITNESS_CERT, DocType.BUET_CLEARANCE,
    DocType.INSURANCE, DocType.OWNERSHIP_PROOF, DocType.OTHER,
)  # fmt: skip
_DOC_STATUS: dict[str, tuple[str, str, str]] = {
    DocStatus.PENDING: ("যাচাই বাকি", "To be checked", "grey"),
    DocStatus.VERIFIED: ("যাচাইকৃত", "Checked", "green"),
    DocStatus.REJECTED: ("গ্রহণ করা হয়নি", "Not accepted", "red"),
}
_BOOKING_WORDS: dict[str, tuple[str, str, str, str]] = {
    BookingStatus.REQUESTED: (
        "পুলিশের অপেক্ষায়", "Waiting for the police",
        "পুলিশ সময় নিশ্চিত করবে।", "The police will confirm the time.",
    ),
    BookingStatus.CONFIRMED: ("নিশ্চিত", "Confirmed", "", ""),
    BookingStatus.CANCELLED: ("বাতিল", "Cancelled", "", ""),
    BookingStatus.NO_SHOW: (
        "আসেননি", "Did not come",
        "নির্ধারিত সময়ে আপনি আসেননি। নতুন সময় নিন।", "You did not come. Ask for a new time.",
    ),
    BookingStatus.DONE: ("পরিদর্শন হয়েছে", "Inspected", "", ""),
}  # fmt: skip
_BOOKING_STATES = (S.FITNESS_FEE_PAID, S.INSPECTION_SCHEDULED, S.FITNESS_FAILED)


def _pair(key: str, words: tuple[str, str]) -> dict[str, str]:
    return {f"{key}_bn": city.fill(words[0]), f"{key}_en": city.fill(words[1])}


def _row(app: Any, step: dict[str, Any]) -> dict[str, Any]:
    service = labels.pair(labels.TYPE, app.type)
    status = tracker.citizen_label(app)
    shown = transitions.citizen_state(app)
    return {
        "id": app.pk,
        "application_no": app.application_no or "",
        "service_bn": service["bn"],
        "service_en": service["en"],
        "status_bn": status["bn"],
        "status_en": status["en"],
        "colour": _COLOUR_OF.get(shown, "grey"),
        "finished": step["blocking_party"] == NONE,
        "subject": app.vehicle.chassis_no if app.vehicle_id else "",
        "next_step": step,
        "target": target_for(app, step["code"] if step["code"] == "FILL_FORM" else ""),
    }


def rows(user: Any) -> list[dict[str, Any]]:
    """Every application of the citizen (licences too), the last changed first."""
    found = sorted(selectors.with_next_step(user), key=lambda r: r[0].updated_at, reverse=True)
    return [_row(app, step) for app, step in found]


def _steps(app: Any) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    built = tracker.build(app, for_citizen=True)
    steps = [
        {
            "name_bn": st["name_bn"],
            "name_en": st["name_en"],
            "progress": st["progress"],
            "date": st["completed_at"] or st["activated_on"],
        }
        for st in built["steps"]
        if st["progress"] != "SKIPPED"
    ]
    return steps, built


def _documents(app: Any) -> list[dict[str, Any]]:
    out = []
    # a licence paper carries the name its form gave it (a medical certificate was "Other")
    keys = required_documents.all_keys() if app.type in LICENCE_TYPES else {}
    for doc in app.documents.filter(file__isnull=False).order_by("created_at", "id"):
        name = DOCUMENT_NAMES.get(doc.doc_type, DOCUMENT_NAMES[DocType.OTHER])
        if doc.subtype == "SIGNATURE":
            name = _SIGNATURE
        if key := keys.get((doc.doc_type, doc.subtype)):
            name = my_licence_form.DOCUMENT_NAMES[key]
        bn, en, colour = _DOC_STATUS[doc.status]
        out.append(
            {"file_id": doc.file_id, **_pair("name", name), **_pair("status", (bn, en)),
             "colour": colour}
        )  # fmt: skip
    return out


def _form_place(app: Any) -> str:
    """Where a licence form still to fill (or to correct) is: drawn by the app, or a page of the
    portal (a manufacturer's, a renewal's). Empty when there is nothing to fill."""
    if app.type not in LICENCE_TYPES or app.state not in licence_apps.EDITABLE:
        return ""
    return "APP" if my_licence_form.has_form(app) else "PORTAL"


def detail(app: Any, user: Any) -> dict[str, Any]:
    steps, built = _steps(app)
    step = built["next_step"]
    party = step["blocking_party"]
    licence = app.type in LICENCE_TYPES
    returned = app.state == S.RETURNED
    return {
        **_row(app, step),
        **_pair("waiting_for", _PARTY[party]),
        "waiting_since": built["waiting_for"]["since"] if party != NONE else None,
        "steps": steps,
        "events": [
            {"at": e["at"], "title_bn": e["title_bn"], "title_en": e["title_en"],
             **_pair("by", _BY[e["by"]])}
            for e in selectors.citizen_timeline(app, user)
        ],
        "documents": _documents(app),
        "questions": [
            {"id": q.pk, "question": q.question}
            for q in app.clarifications.filter(answered_at__isnull=True).order_by("created_at")
        ],
        "return_reason": selectors.return_reason(app) if returned else "",
        # a licence form is corrected and submitted again in the form itself
        "can_resubmit": returned and not licence,
        "can_withdraw": app.state in licence_apps.WITHDRAWABLE
        if licence
        else services.can_withdraw(app),
        "licence": licence,
        "form": _form_place(app),
        "has_booking": app.type not in LICENCE_TYPES and app.state in _BOOKING_STATES,
        "document_types": [
            {"code": code, **_pair("label", DOCUMENT_NAMES[code])} for code in RETURN_DOCUMENTS
        ],
        "upload": {
            "max_mb": settings.FILE_MAX_MB,
            "extensions": [*files.ALLOWED_MIME.values(), "jpeg"],
        },
    }  # fmt: skip


def _notice(app: Any, division: Any) -> tuple[str, str]:
    """What else the citizen must know before asking for a time."""
    if division is None:
        return (
            "গ্যারেজের ওয়ার্ড এখনও কোনো পুলিশ বিভাগের সাথে যুক্ত নয়। পুলিশের সাথে যোগাযোগ করুন।",
            "The garage's ward has no police division yet. Contact the police.",
        )
    if app.state != S.FITNESS_FAILED:
        return "", ""
    left = compliance_services.reinspection_left(app.vehicle_id, app.pk)
    if left <= 0:
        return (
            "নতুন পরিদর্শনের অনুমতি নেই। আবেদনটি প্রত্যাহার করে আবার আবেদন করতে পারেন।",
            "No new inspection is allowed for this one. You can withdraw it and apply again.",
        )
    return (
        f"আরও {bn_digits(left)} বার নতুন পরিদর্শনের সময় নিতে পারবেন।",
        f"You can ask for a new inspection {left} more time(s).",
    )


def booking(app: Any) -> dict[str, Any]:
    division = app.police_division if app.police_division_id else police_services.division_for(app)
    current = police_selectors.current_booking(app)
    waiting = current is not None and current.status in OPEN_STATUSES
    mode = police_selectors.booking_mode()
    can_book = division is not None and not waiting and police_services._booking_open(app)
    can_pick = can_book and mode != BookingMode.PROPOSE_ONLY
    made = None
    if current is not None:
        bn, en, text_bn, text_en = _BOOKING_WORDS[current.status]
        place = current.place
        made = {
            "status_bn": bn,
            "status_en": en,
            "text_bn": text_bn,
            "text_en": text_en,
            "place_name_bn": place.name_bn if place else "",
            "place_name_en": place.name_en if place else "",
            "scheduled_on": current.scheduled_on,
            "start_time": current.start_time,
            "proposed_dates": current.proposed_dates,
        }
    slots = [
        {
            "id": s.pk,
            "date": s.date,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "place_name_bn": s.place.name_bn,
            "place_name_en": s.place.name_en,
        }
        for s in (police_selectors.slots_with_room(division) if can_pick and division else [])
        if s.capacity - int(getattr(s, "used", 0)) > 0
    ]
    return {
        "division_name_bn": division.name_bn if division else "",
        "division_name_en": division.name_en if division else "",
        "can_pick": can_pick,
        "can_propose": can_book and mode != BookingMode.SLOTS_ONLY,
        "can_cancel": waiting,
        "max_dates": MAX_PROPOSED_DATES,
        "slots": slots,
        **_pair("notice", _notice(app, division)),
        "booking": made,
    }
