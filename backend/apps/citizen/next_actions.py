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
    "ANSWER_QUESTION": (
        "প্রশ্নের উত্তর দিন", "Answer the question", "উত্তর দিন", "Answer",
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


QUESTION_TEXT = {
    "bn": "আপনার আবেদন নিয়ে একটি প্রশ্ন আছে। উত্তর না দেওয়া পর্যন্ত আবেদন এগোবে না।",
    "en": "There is a question about your application. It waits until you answer.",
}
BOOKING_SENT_TEXT = {
    "bn": "আপনার চাওয়া সময় পুলিশ নিশ্চিত করবে। নিশ্চিত হলে জানানো হবে।",
    "en": "The police will confirm the time you asked for. You will be told when they do.",
}

# the Police settings allow no (further) re-inspection: "book a time" would be refused
NO_REINSPECTION_TEXT = {
    "bn": "পরিদর্শনে ই-রিকশা উত্তীর্ণ হয়নি। এখন অনলাইনে নতুন পরিদর্শনের সময় নেওয়া যাবে না; "
    "আবেদনটি প্রত্যাহার করে আবার আবেদন করতে পারেন।",
    "en": "The e-rickshaw did not pass the inspection. A new inspection cannot be booked online "
    "now. You can withdraw this application and apply again.",
}

SLIP_SENT_TEXT = {
    "bn": "ব্যাংকের স্লিপ পাওয়া গেছে। ব্যাংকের সাথে যাচাই হলে জানানো হবে; আবার পরিশোধ করতে হবে না।",
    "en": "Your bank slip has arrived. You will be told when it is checked with the bank; do not "
    "pay again.",
}

INSPECTED_TEXT = {
    "bn": "আপনার ই-রিকশার পরিদর্শন শুরু হয়েছে। পুলিশ ফল চূড়ান্ত করছে।",
    "en": "The inspection of your e-rickshaw has begun. The police are completing the result.",
}


def _open_invoice(app: Any) -> Any:
    """The application's oldest invoice that still counts as money owed."""
    from apps.finance.enums import OPEN_INVOICE_STATUSES

    return (
        app.invoices.filter(status__in=OPEN_INVOICE_STATUSES)
        .order_by("due_date", "created_at")
        .first()
    )


def _slip_waits_for(invoice: Any) -> str | None:
    """Who checks the bank slip the citizen sent for this invoice; ``None`` when none waits."""
    from apps.finance import selectors as finance_selectors
    from apps.finance.enums import PayeeCode

    if invoice.pk not in finance_selectors.slip_pending_ids([invoice]):
        return None
    return POLICE if invoice.payee.code == PayeeCode.GOB_TREASURY else DSCC


def _question_waiting(app: Any) -> bool:
    """An officer asked something on a step that is still open, and it is not answered."""
    from apps.workflow.enums import TaskStatus

    return bool(
        app.clarifications.filter(
            answered_at__isnull=True, task__status=TaskStatus.PENDING
        ).exists()
    )


def _inspected(app: Any) -> bool:
    """The citizen has come: the booked inspection has begun, its step is not approved yet."""
    from apps.police import selectors as police_selectors
    from apps.police.enums import BookingStatus

    booking = police_selectors.current_booking(app)
    return booking is not None and booking.status == BookingStatus.DONE


def _may_reinspect(app: Any) -> bool:
    from apps.compliance import services as compliance_services

    return compliance_services.reinspection_left(app.vehicle_id, app.pk) > 0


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
    if state == S.LICENCE_FEE_DUE:  # the decision comes after this fee: nothing is approved yet
        return None, {
            "bn": "পরীক্ষায় উত্তীর্ণ হয়েছেন। ড্রাইভিং লাইসেন্স ফি পরিশোধ করুন।",
            "en": "You passed the exam. Pay the driving licence fee.",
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
    elif (
        app.type in _GARAGE_TYPES
        and S.AWAITING_ISSUE in states
        and app.workflow_steps.filter(code="SITE_VISIT").exists()
    ):  # verified: the site visit comes next, whatever the state is called
        out[states.index(S.AWAITING_ISSUE)] = dict(SITE_VISIT_WORDS)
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


def _renewal_words(app: Any, state: str) -> tuple[str, dict[str, str], str, str] | None:
    """A licence renewal has no form, and most need no document: "fill in the form, add the
    documents" with a button that opened nothing left the holder searching (B-156)."""
    if app.type != ApplicationType.LICENCE_RENEWAL or state not in (S.APP_FEE_DUE, S.FORM_OPEN):
        return None
    if state == S.APP_FEE_DUE:
        text = {
            "bn": "নবায়নের ফি পরিশোধ করুন, তারপর আবেদন জমা দিন।",
            "en": "Pay the renewal fee, then submit the application.",
        }
        return "PAY_FEE", text, "", ""
    from apps.workflow.required_documents import documents_of

    if any(d.required for d in documents_of(app)):
        text = {
            "bn": "নথি যুক্ত করুন এবং আবেদন জমা দিন।",
            "en": "Add the documents and submit the application.",
        }
        return "UPLOAD_DOCUMENT", text, "", ""
    text = {
        "bn": "ফি পরিশোধ হয়েছে। এখন আবেদন জমা দিন; কোনো নথি লাগবে না।",
        "en": "The fee is paid. Submit the application now; no document is needed.",
    }
    return "FILL_FORM", text, "আবেদন জমা দিন", "Submit the application"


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
    renewal = _renewal_words(app, state)
    if renewal is not None:
        code, text, own_bn, own_en = renewal
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
        if own_bn:  # the code stays: the app and the portal know it
            title_bn, title_en, button_bn, button_en = own_bn, own_en, own_bn, own_en
    if code == "BOOK_APPOINTMENT" and _booking(app) is not None:
        # the citizen has asked for a time: the police confirm it before the state moves on
        code, party = "WAIT_POLICE", POLICE
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
        text = dict(BOOKING_SENT_TEXT)
    elif state == S.FITNESS_FAILED and not _may_reinspect(app):
        code, party = "WAIT_POLICE", POLICE
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
        text = dict(NO_REINSPECTION_TEXT)
    elif state == S.INSPECTION_SCHEDULED and _inspected(app):
        code, party = "WAIT_POLICE", POLICE
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
        text = dict(INSPECTED_TEXT)
    if state == S.AWAITING_ISSUE and _site_visit_waiting(app):
        text = dict(SITE_VISIT_TEXT)
    if state in STATE_MAP and party in (DSCC, POLICE, COMMITTEE) and _question_waiting(app):
        # the officer's clock is stopped until the applicant answers
        code, party = "ANSWER_QUESTION", CITIZEN
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
        text = dict(QUESTION_TEXT)
    if state == S.DRAFT and app.submitted_at is not None:
        text = {"bn": "সেবা ফি পরিশোধ করুন।", "en": "Pay the service fee."}
    invoice = _open_invoice(app) if code == "PAY_FEE" else None
    if code == "PAY_FEE" and invoice is None:
        # nothing is open to pay (paid a moment ago, or the fee is not raised yet): wait
        code, party = "WAIT_DSCC", DSCC
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
    slip_with = _slip_waits_for(invoice) if invoice is not None else None
    if slip_with is not None:
        invoice = None
        code, party = ("WAIT_POLICE" if slip_with == POLICE else "WAIT_DSCC"), slip_with
        title_bn, title_en, button_bn, button_en = CATALOGUE[code]
        text = dict(SLIP_SENT_TEXT)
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
