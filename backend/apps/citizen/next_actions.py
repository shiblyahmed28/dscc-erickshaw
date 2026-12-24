"""One answer to "what happens next?" for every application (X9.4, ADR-X79).

``next_action(app, user)`` is derived from the **workflow state**, the open invoice and the
inspection booking — never from a status list in a screen. The API (list, tracker, dashboard), the
notifications and the officer's page all call it. The sentence itself is the state's wording in
``workflow.enums.STATE_INFO`` (one source for the words, with the city's name filled in); this
module adds what the screen needs to act on it: a code, who is being waited for, the button and
its target, and the amount, due date and appointment where there are any.

A state that is not mapped answers ``WAIT_DSCC`` with a logged warning (a test fails if any state
of ``ApplicationState`` has no mapping, so the fallback is only a safety net).
"""

import logging
from typing import Any

from apps.core import city
from apps.workflow import transitions
from apps.workflow.enums import LICENCE_TYPES, ApplicationType
from apps.workflow.enums import ApplicationState as S

logger = logging.getLogger(__name__)

CITIZEN, DSCC, POLICE, COMMITTEE, NONE = "CITIZEN", "DSCC", "POLICE", "COMMITTEE", "NONE"

# code → (title bn, title en, button bn, button en); a button of None means nothing to press
CATALOGUE: dict[str, tuple[str, str, str | None, str | None]] = {
    "PAY_FEE": ("ফি পরিশোধ করুন", "Pay the fee", "এখনই পরিশোধ করুন", "Pay now"),
    "FILL_FORM": ("ফরম পূরণ করুন", "Fill in the form", "ফরম খুলুন", "Open the form"),
    "UPLOAD_DOCUMENT": ("নথি যুক্ত করুন", "Add the documents", "নথি যুক্ত করুন", "Add documents"),
    "ANSWER_RETURN": (
        "সংশোধন করে আবার জমা দিন", "Correct and submit again", "দেখুন ও সংশোধন করুন", "Review and fix",
    ),
    "BOOK_APPOINTMENT": (
        "সময় বুক করুন", "Book a time", "সময় বুক করুন", "Book a time",
    ),
    "ATTEND_APPOINTMENT": (
        "নির্ধারিত দিনে উপস্থিত হন", "Come on the booked day", "বিস্তারিত দেখুন", "See the details",
    ),
    "ATTEND_EXAM": ("পরীক্ষায় উপস্থিত হন", "Attend the exam", "বিস্তারিত দেখুন", "See the details"),
    "RETAKE_EXAM": ("আবার পরীক্ষা দিন", "Take the exam again", "বিস্তারিত দেখুন", "See the details"),
    "COLLECT": ("সংগ্রহ করুন", "Collect it", "বিস্তারিত দেখুন", "See the details"),
    "DOWNLOAD_LICENCE": (
        "লাইসেন্স দেখুন", "See your licence", "আমার লাইসেন্স", "My licences",
    ),
    "RENEW": ("নবায়ন করুন", "Renew", "নবায়ন করুন", "Renew"),
    "WAIT_DSCC": ("{city_short_bn}-এর অপেক্ষা", "Waiting for {city_short_en}", None, None),
    "WAIT_POLICE": ("পুলিশের অপেক্ষা", "Waiting for the police", None, None),
    "WAIT_COMMITTEE": ("কমিটির অপেক্ষা", "Waiting for the committee", None, None),
    "DONE": ("সম্পন্ন", "Done", None, None),
    "REJECTED_APPEAL": ("প্রত্যাখ্যাত", "Rejected", "বিস্তারিত দেখুন", "See the details"),
    "WITHDRAWN": ("প্রত্যাহার করা", "Withdrawn", None, None),
}  # fmt: skip

# state → (code, who is waited for)
STATE_MAP: dict[str, tuple[str, str]] = {
    S.DRAFT: ("FILL_FORM", CITIZEN),
    S.FORM_BOUGHT: ("FILL_FORM", CITIZEN),
    S.FITNESS_FEE_DUE: ("PAY_FEE", CITIZEN),
    S.FITNESS_FEE_PAID: ("BOOK_APPOINTMENT", CITIZEN),
    S.INSPECTION_SCHEDULED: ("ATTEND_APPOINTMENT", CITIZEN),
    S.FITNESS_FAILED: ("BOOK_APPOINTMENT", CITIZEN),
    S.AWAITING_COUNTERSIGN: ("WAIT_POLICE", POLICE),
    S.FITNESS_COMPLETED: ("WAIT_DSCC", DSCC),
    S.REGISTRATION_FEE_DUE: ("PAY_FEE", CITIZEN),
    S.REGISTRATION_FEE_PAID: ("WAIT_DSCC", DSCC),
    S.UNDER_DSCC_VERIFICATION: ("WAIT_DSCC", DSCC),
    S.RETURNED: ("ANSWER_RETURN", CITIZEN),
    S.AWAITING_FINAL_APPROVAL: ("WAIT_DSCC", DSCC),
    S.REJECTED: ("REJECTED_APPEAL", NONE),
    S.APPEALED: ("WAIT_DSCC", DSCC),
    S.REGISTERED: ("WAIT_DSCC", DSCC),
    S.READY_FOR_COLLECTION: ("COLLECT", CITIZEN),
    S.COLLECTED: ("DONE", NONE),
    S.CANCELLED: ("DONE", NONE),
    S.WITHDRAWN: ("WITHDRAWN", NONE),
    S.APP_FEE_DUE: ("PAY_FEE", CITIZEN),
    S.FORM_OPEN: ("FILL_FORM", CITIZEN),
    S.SUBMITTED: ("WAIT_DSCC", DSCC),
    S.UNDER_VERIFICATION: ("WAIT_DSCC", DSCC),
    S.UNDER_COMMITTEE_REVIEW: ("WAIT_COMMITTEE", COMMITTEE),
    S.VISIT_SCHEDULED: ("ATTEND_APPOINTMENT", CITIZEN),
    S.EXAM_SCHEDULED: ("ATTEND_EXAM", CITIZEN),
    S.EXAM_PASSED: ("WAIT_DSCC", DSCC),
    S.EXAM_FAILED: ("RETAKE_EXAM", CITIZEN),
    S.AWAITING_DECISION: ("WAIT_DSCC", DSCC),
    S.LICENCE_FEE_DUE: ("PAY_FEE", CITIZEN),
    S.AWAITING_ISSUE: ("WAIT_DSCC", DSCC),
    S.ISSUED: ("DOWNLOAD_LICENCE", NONE),
}


def _open_invoice(app: Any) -> Any:
    """The application's oldest invoice that still counts as money owed."""
    from apps.finance.enums import OPEN_INVOICE_STATUSES

    return (
        app.invoices.filter(status__in=OPEN_INVOICE_STATUSES)
        .order_by("due_date", "created_at")
        .first()
    )


def _booking(app: Any) -> Any:
    from apps.police import selectors as police_selectors

    booking = police_selectors.current_booking(app)
    if booking is None or booking.status not in ("REQUESTED", "CONFIRMED"):
        return None
    return booking


def target_for(app: Any, code: str, invoice: Any = None) -> str:
    """The citizen-portal path the button opens."""
    if code == "PAY_FEE" and invoice is not None:
        return f"/dues/{invoice.pk}/pay"
    if code == "DOWNLOAD_LICENCE":
        return "/licences"
    if app.type in LICENCE_TYPES:
        return f"/licence-applications/{app.pk}"
    if code == "FILL_FORM" and app.state in (S.DRAFT, S.FORM_BOUGHT) and app.submitted_at is None:
        return f"/apply/{app.pk}"
    return f"/applications/{app.pk}"


def _driving_words(app: Any, state: str) -> tuple[str | None, dict[str, str] | None]:
    """The driving chain uses two states twice (ADR-X53): ISSUED first means "the learner permit
    is held, the exam is to come", and LICENCE_FEE_DUE first means the learner fee, before anything
    was approved. The state's own words would say "done" and "approved" (manual testing)."""
    if app.type != ApplicationType.DRIVING_LICENCE or state not in (S.ISSUED, S.LICENCE_FEE_DUE):
        return None, None
    from apps.driving import issue

    if state == S.ISSUED and issue.driving_licence_of(app) is None:
        return "WAIT_DSCC", {
            "bn": "শিক্ষানবিশ অনুমতিপত্র ইস্যু হয়েছে। ড্রাইভিং পরীক্ষার সময় জানানো হবে।",
            "en": "Your learner permit is issued. You will be told the time of the driving exam.",
        }
    if state == S.LICENCE_FEE_DUE and issue.permit_of(app) is None:
        return None, {
            "bn": "শিক্ষানবিশ অনুমতিপত্রের ফি পরিশোধ করুন।",
            "en": "Pay the learner permit fee.",
        }
    return None, None


# Two states say too little for some chains (decided 2026-12-24: new words only, no new states)
LEARNER_ONLY_WORDS = {
    "bn": "শিক্ষানবিশ অনুমতিপত্র ইস্যু হয়েছে, পরীক্ষা বাকি",
    "en": "Learner permit issued, exam to come",
}
SITE_VISIT_WORDS = {"bn": "স্থান পরিদর্শনের অপেক্ষায়", "en": "Waiting for the site visit"}
SITE_VISIT_TEXT = {
    "bn": "আপনার কিছু করার নেই: স্থান পরিদর্শনের ব্যবস্থা করা হচ্ছে।",
    "en": "Nothing to do: the site visit is being arranged.",
}
_GARAGE_TYPES = (ApplicationType.GARAGE_LICENCE,)


def _site_visit_waiting(app: Any) -> bool:
    from apps.workflow.enums import StepStatus

    return (
        app.type in _GARAGE_TYPES
        and app.workflow_steps.filter(code="SITE_VISIT", status=StepStatus.ACTIVE).exists()
    )


def state_label(app: Any, state: str) -> dict[str, str]:
    """The state's words for this application (the general words mislead on two chains)."""
    if state == S.ISSUED and app.type == ApplicationType.DRIVING_LICENCE:
        from apps.driving import issue

        if issue.driving_licence_of(app) is None:
            return dict(LEARNER_ONLY_WORDS)
    if state == S.AWAITING_ISSUE and _site_visit_waiting(app):
        return dict(SITE_VISIT_WORDS)
    return transitions.label(state)


def history_labels(app: Any, states: list[str]) -> list[dict[str, str]]:
    """The words of each history row. A driving application reaches ISSUED twice: every ISSUED
    row but the licence's own is the learner permit."""
    out = [transitions.label(s) for s in states]
    if app.type == ApplicationType.DRIVING_LICENCE:
        from apps.driving import issue

        rows = [i for i, s in enumerate(states) if s == S.ISSUED]
        if rows and issue.driving_licence_of(app) is not None:
            rows = rows[:-1]
        for i in rows:
            out[i] = dict(LEARNER_ONLY_WORDS)
    return out


def _exam_time(app: Any) -> dict[str, Any]:
    """When and where the booked driving exam is: "attend at the booked time" alone did not say
    (manual testing)."""
    from apps.licensing.enums import AppointmentPurpose, AppointmentStatus
    from apps.licensing.models import Appointment

    row = (
        Appointment.objects.filter(
            application=app,
            purpose=AppointmentPurpose.DL_EXAM,
            status=AppointmentStatus.SCHEDULED,
        )
        .select_related("place")
        .order_by("-date")
        .first()
    )
    if row is None:
        return {}
    return {
        "due_at": row.date,
        "appointment": {
            "date": row.date,
            "start_time": row.start_time,
            "place_bn": row.place.name_bn if row.place else "",
            "place_en": row.place.name_en if row.place else "",
        },
    }


def next_action(app: Any, user: Any = None) -> dict[str, Any]:
    """The next step of ``app``: ``code``, texts in both languages, the ``button`` (or ``None``),
    ``due_at`` and ``amount`` when a fee waits, the ``appointment`` when one is booked, and
    ``blocking_party`` (CITIZEN, DSCC, POLICE, COMMITTEE or NONE). Never an officer's name."""
    state = str(app.state)
    # a request in DRAFT that has been submitted is waiting for its service fee, not being typed
    if state == S.DRAFT and app.submitted_at is not None:
        code, party = "PAY_FEE", CITIZEN
    elif state in STATE_MAP:
        code, party = STATE_MAP[state]
    else:
        logger.warning("next_action: state %s has no mapping; answering WAIT_DSCC", state)
        code, party = "WAIT_DSCC", DSCC
    driving_code, driving_text = _driving_words(app, state)
    if driving_code is not None:
        code, party = driving_code, DSCC
    title_bn, title_en, button_bn, button_en = CATALOGUE[code]
    text = driving_text or transitions.next_action(state)
    if state == S.AWAITING_ISSUE and _site_visit_waiting(app):
        text = dict(SITE_VISIT_TEXT)
    if state == S.DRAFT and app.submitted_at is not None:
        text = {"bn": "সেবা ফি পরিশোধ করুন।", "en": "Pay the service fee."}
    invoice = _open_invoice(app) if code == "PAY_FEE" else None
    if code == "PAY_FEE" and invoice is None:
        # nothing is open to pay (paid a moment ago, or the fee is not raised yet): wait
        code, party = "WAIT_DSCC", DSCC
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
    out: dict[str, Any] = {
        "code": code,
        "title_bn": city.fill(title_bn),
        "title_en": city.fill(title_en),
        "text_bn": text["bn"],
        "text_en": text["en"],
        "button": None,
        "due_at": None,
        "amount": None,
        "appointment": None,
        "blocking_party": party,
    }
    if button_bn is not None and button_en is not None:
        out["button"] = {
            "label_bn": button_bn,
            "label_en": button_en,
            "target": target_for(app, code, invoice),
        }
    if invoice is not None:
        out["due_at"] = invoice.due_date
        out["amount"] = str(invoice.total - invoice.paid_total)
    if code == "ATTEND_EXAM":
        out.update(_exam_time(app))
    if code == "ATTEND_APPOINTMENT" and app.type not in LICENCE_TYPES:
        booking = _booking(app)
        if booking is not None and booking.scheduled_on:
            out["due_at"] = booking.scheduled_on
            out["appointment"] = {
                "date": booking.scheduled_on,
                "start_time": booking.start_time,
                "place_bn": booking.place.name_bn if booking.place else "",
                "place_en": booking.place.name_en if booking.place else "",
            }
    return out
