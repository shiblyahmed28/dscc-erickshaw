"""The events that can notify, what each one may show and how its context is built.

Every builder returns an ``EventContext`` whose ``values`` hold **only whitelisted** facts: numbers
that are on the paper forms anyway (application, registration, plate), names, dates, deadlines and
links. A NID, a mobile number or an address is never put in a context, so a template cannot show
it: message bodies travel through outside SMS and e-mail providers and are kept in the delivery
log (docs/SECURITY.md). This is not masking (ADR-X01): staff see those values in full on screens.
A builder returns ``None`` when the thing the event is about no longer exists; the event is then
skipped with a log line, never an error.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from apps.core import links
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration, Vehicle
from apps.geo.models import OpZone
from apps.iam.models import User
from apps.person.models import Person
from apps.workflow.models import Appeal, Application, ApprovalTask

from . import labels

logger = logging.getLogger(__name__)


@dataclass
class EventContext:
    """What audiences and templates need to know about one event."""

    values: dict[str, Any] = field(default_factory=dict)
    zone: OpZone | None = None
    application: Application | None = None
    registration: Registration | None = None
    vehicle: Vehicle | None = None
    task: ApprovalTask | None = None
    applicant: Person | None = None
    owner: Person | None = None
    new_owner: Person | None = None
    vehicle_owner: Person | None = None  # X4.1: only when somebody else pays their case
    driver: Person | None = None  # X4.2: the driver identified in the event
    from_user: User | None = None
    to_user: User | None = None
    # path of the page the message links to, per portal (joined with PUBLIC_BASE_URL)
    officer_path: str = ""
    citizen_path: str = ""
    # the same page for a user of a company, who cannot open the officers' own pages
    company_path: str = ""


# variable name → (English description, Bangla description), shown in the template editor
COMMON_VARIABLES = {
    "recipient_name": ("Name of the person who gets the message", "প্রাপকের নাম"),
    "link": ("Link to the page", "পাতার লিংক"),
    "city_name": ("Name of the city corporation", "সিটি কর্পোরেশনের নাম"),
    "city_short": ("Short name of the city corporation", "সিটি কর্পোরেশনের সংক্ষিপ্ত নাম"),
}
VARIABLES: dict[str, dict[str, tuple[str, str]]] = {}
Builder = Callable[[dict[str, Any]], EventContext | None]
_builders: dict[str, Builder] = {}


def event(code: str, variables: dict[str, tuple[str, str]]) -> Callable[[Builder], Builder]:
    def register(fn: Builder) -> Builder:
        _builders[code] = fn
        VARIABLES[code] = {**COMMON_VARIABLES, **variables}
        return fn

    return register


_NONE = "00000000-0000-0000-0000-000000000000"


def _id(payload: dict[str, Any], key: str) -> str:
    """The payload id as text, or an id that matches nothing (a missing key is no error)."""
    value = payload.get(key)
    return str(value) if value else _NONE


def codes() -> list[str]:
    return sorted(_builders)


def build(code: str, payload: dict[str, Any]) -> EventContext | None:
    builder = _builders.get(code)
    if builder is None:
        return None
    try:
        return builder(payload)
    except Exception:
        logger.exception("notification context for %s failed", code)
        return None


def variables_of(code: str) -> dict[str, tuple[str, str]]:
    return VARIABLES.get(code, dict(COMMON_VARIABLES))


def absolute(path: str) -> str:
    return f"{links.portal_base(path)}{path}" if path else ""


# ------------------------------------------------------------------ builders

APP_VARS = {
    "application_no": ("Application number", "আবেদন নম্বর"),
    "application_type": ("Type of application", "আবেদনের ধরন"),
    "application_state": ("State of the application", "আবেদনের অবস্থা"),
    "zone_name": ("Operating zone", "অপারেটিং অঞ্চল"),
}
# X9.4: the next-step sentence of the application's state (``citizen.next_actions``), added to the
# e-mails of the events that change what the citizen has to do
NEXT_VARS = {"next_step": ("Next step", "পরবর্তী ধাপ")}
REG_VARS = {
    "registration_no": ("Registration number", "নিবন্ধন নম্বর"),
    "plate_no": ("Number plate", "নম্বর প্লেট"),
    "valid_until": ("Registration valid until", "নিবন্ধনের মেয়াদ"),
}


def _zone_name(zone: OpZone | None) -> dict[str, str]:
    return (
        {"bn": zone.name_bn, "en": zone.name_en or zone.name_bn} if zone else {"bn": "", "en": ""}
    )


#: How many characters of a free-text reason a **text message** may carry (X8.2).
#:
#: An officer's reason is free text: it can be a sentence or a paragraph. A text message has 60
#: characters, the prefix counted, and the application number has to fit in it too — so the reason
#: cannot be carried whole. The text message therefore carries the beginning of the reason, cut at
#: a word boundary (no half word, no broken number), and the citizen reads the whole reason in the
#: e-mail, in the app and in the portal.
#:
#: The budget is not a fixed number: it depends on how much room the rest of the text leaves, so
#: the reason is shortened when the message is written (see ``apps.notify.services``).
REASON_KEY = "reason"


def short_reason(reason: str, budget: int) -> str:
    """The first ``budget`` characters of a reason, cut at a word boundary.

    A number inside the reason is never cut: the cut moves back to the start of the number, so
    "meter 12345 does not match" never becomes "meter 123". The whole reason stays in the e-mail.
    """
    text = " ".join(str(reason or "").split())
    if budget <= 0 or len(text) <= budget:
        return text
    head = text[:budget]
    space = head.rfind(" ")
    if space > 0:
        head = head[:space]
    # a cut must not land inside a number: move back to where the number starts
    for match in re.finditer(r"\d[\d\-/:.]*\d|\d", head):
        if match.end() == len(head) and match.start() > 0:
            head = head[: match.start()]
            break
    return head.rstrip(" ,;:-")


def _application_context(app: Application) -> EventContext:
    from apps.citizen.next_actions import next_action
    from apps.workflow.enums import LICENCE_TYPES

    # licence applications have their own citizen pages (X3.2); the other list leaves them out
    page = "licence-applications" if app.type in LICENCE_TYPES else "applications"
    step = next_action(app)
    return EventContext(
        values={
            "next_step": {"bn": step["text_bn"], "en": step["text_en"]},
            "application_no": app.application_no,
            "application_type": labels.pair(labels.TYPE, app.type),
            "application_state": labels.pair(labels.STATE, app.state),
            "zone_name": _zone_name(app.op_zone),
        },
        zone=app.op_zone,
        application=app,
        vehicle=app.vehicle,
        applicant=app.applicant_person,
        owner=app.applicant_person,
        officer_path=f"/officer/{page}/{app.pk}",
        citizen_path=f"/citizen/{page}/{app.pk}",
    )


def _application(payload: dict[str, Any]) -> Application | None:
    return (
        Application.objects.select_related("applicant_person", "op_zone", "vehicle")
        .filter(pk=_id(payload, "application_id"))
        .first()
    )


def _simple_application(payload: dict[str, Any]) -> EventContext | None:
    app = _application(payload)
    return _application_context(app) if app else None


for _code in (
    "application.submitted",
    "application.returned",
    "application.clarification_requested",
    "application.clarified",
    "application.approved",
    "application.withdrawn",
    "application.in_review",
    "form.expired",
    "application.reg_fee_cancelled",  # W7.1
    "registration.handed_over",  # W7.2
    "registration.service_done",  # W8.1 services after registration, W9.2 driver licence
    "application.reg_fee_reversed",  # W7 audit
    "form.bought",  # W5.2: the application number is issued when the form fee is paid
):
    event(_code, {**APP_VARS, **NEXT_VARS})(_simple_application)


BOOKING_VARS = {
    **APP_VARS,
    **NEXT_VARS,
    "division_name": ("Police division", "পুলিশ বিভাগ"),
    "place_name": ("Inspection place", "পরিদর্শনের স্থান"),
    "scheduled_on": ("Inspection date", "পরিদর্শনের তারিখ"),
    "start_time": ("Inspection time", "পরিদর্শনের সময়"),
}


def _booking(payload: dict[str, Any]) -> EventContext | None:
    from apps.police.models import InspectionBooking

    booking = (
        InspectionBooking.objects.select_related(
            "division", "place", "application__op_zone", "application__applicant_person",
            "application__vehicle",
        )
        .filter(pk=_id(payload, "booking_id"))
        .first()
    )  # fmt: skip
    if booking is None:
        return None
    ctx = _application_context(booking.application)
    pair = lambda b, e: {"bn": b, "en": e or b}  # noqa: E731
    ctx.values["division_name"] = pair(booking.division.name_bn, booking.division.name_en)
    place = booking.place
    ctx.values["place_name"] = pair(place.name_bn, place.name_en) if place else pair("", "")
    ctx.values["scheduled_on"] = booking.scheduled_on or ""
    ctx.values["start_time"] = booking.start_time or ""
    ctx.values["division_id"] = str(booking.division_id)
    ctx.values["assigned_to_id"] = str(booking.assigned_to_id or "")
    ctx.officer_path = "/officer/police/bookings"
    ctx.citizen_path = f"/citizen/applications/{booking.application_id}/booking"
    return ctx


for _code in (
    "booking.requested",
    "booking.confirmed",
    "booking.rescheduled",
    "booking.cancelled",
    "booking.no_show",
    "booking.reminder_day",
    "booking.reminder_soon",
):
    event(_code, BOOKING_VARS)(_booking)


@event(
    "application.decision_warning",
    {
        **APP_VARS,
        "days_left": ("Working days left", "বাকি কার্যদিবস"),
        "due_on": ("Decision due on", "সিদ্ধান্তের শেষ দিন"),
        "sla_days": ("Working days allowed (rule)", "অনুমোদিত কার্যদিবস (নিয়ম)"),
    },
)
def _decision_warning(payload: dict[str, Any]) -> EventContext | None:
    """W5.1: the decision clock of Rule 4(3); its length is the rule ``DECISION_SLA_WD``."""
    from datetime import date as date_cls

    from django.utils import timezone

    from apps.core import rules

    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    ctx.values["days_left"] = str(payload.get("days_left", ""))
    ctx.values["sla_days"] = str(rules.int_("DECISION_SLA_WD", timezone.localdate()))
    due = payload.get("due_on")
    ctx.values["due_on"] = date_cls.fromisoformat(str(due)) if due else app.legal_due_on
    return ctx


@event(
    "application.reg_fee_due_soon",
    {
        **APP_VARS,
        "due_on": ("Pay by", "পরিশোধের শেষ দিন"),
        "days_left": ("Days left", "বাকি দিন"),
        "amount": ("Amount due", "প্রদেয় টাকা"),
    },
)
def _reg_fee_due_soon(payload: dict[str, Any]) -> EventContext | None:
    from datetime import date as date_cls

    from apps.finance.models import Invoice

    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    due = payload.get("due_on")
    ctx.values["due_on"] = date_cls.fromisoformat(str(due)) if due else ""
    ctx.values["days_left"] = str(payload.get("days_left", ""))
    invoice = Invoice.objects.filter(pk=_id(payload, "invoice_id")).first()
    ctx.values["amount"] = _money(invoice.balance if invoice else 0)
    return ctx


@event(
    "application.decision_overdue",
    {**APP_VARS, "due_on": ("Decision due on", "সিদ্ধান্তের শেষ দিন")},
)
def _decision_overdue(payload: dict[str, Any]) -> EventContext | None:
    return _decision_warning(payload)


@event(
    "application.rejected",
    {**APP_VARS, "appeal_deadline": ("Last day to appeal", "আপিলের শেষ দিন")},
)
def _rejected(payload: dict[str, Any]) -> EventContext | None:
    from apps.workflow import letters

    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    ctx.values["appeal_deadline"] = letters.appeal_deadline(app)
    return ctx


@event("application.appealed", {**APP_VARS})
def _appealed(payload: dict[str, Any]) -> EventContext | None:
    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    ctx.officer_path = f"/officer/appeals/{payload.get('appeal_id', '')}"
    return ctx


@event(
    "appeal.decided",
    {
        **APP_VARS,
        "decision": ("Decision on the appeal", "আপিলের সিদ্ধান্ত"),
        "appeal_no": ("Appeal number", "আপিল নম্বর"),
    },
)
def _appeal_decided(payload: dict[str, Any]) -> EventContext | None:
    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    ctx.values["decision"] = labels.pair(labels.DECISION, str(payload.get("decision", "")))
    appeal = Appeal.objects.filter(pk=_id(payload, "appeal_id")).first()
    ctx.values["appeal_no"] = appeal.appeal_no if appeal else ""
    return ctx


TASK_VARS = {
    **APP_VARS,
    "step_name": ("Approval step", "অনুমোদনের ধাপ"),
    "due_on": ("Deadline of the task", "কাজের সময়সীমা"),
}


def _task_context(payload: dict[str, Any]) -> EventContext | None:
    task = (
        ApprovalTask.objects.select_related("step__role", "application__op_zone", "claimed_by")
        .filter(pk=_id(payload, "task_id"))
        .first()
    )
    if task is None:
        return None
    ctx = _application_context(task.application)
    ctx.task = task
    ctx.values["step_name"] = {
        "bn": task.step.name_bn,
        "en": task.step.name_en or task.step.name_bn,
    }
    ctx.values["due_on"] = task.due_on
    ctx.officer_path = f"/officer/approvals/{task.pk}"
    ctx.citizen_path = ""
    return ctx


for _code in (
    "task.assigned",
    "task.claimed",
    "task.approved",
    "task.sla_amber",
    "task.sla_breached",
):
    event(_code, TASK_VARS)(_task_context)


@event("task.escalated", {**TASK_VARS, "reason": ("Why it was escalated", "কেন পাঠানো হলো")})
def _escalated(payload: dict[str, Any]) -> EventContext | None:
    ctx = _task_context({"task_id": payload.get("new_task_id") or payload.get("task_id")})
    if ctx is None:
        return None
    ctx.from_user = User.objects.filter(pk=_id(payload, "from_user_id")).first()
    ctx.to_user = User.objects.filter(pk=_id(payload, "to_user_id")).first()
    ctx.values["reason"] = str(payload.get("reason", ""))[:200]
    return ctx


@event("task.reassigned", TASK_VARS)
def _reassigned(payload: dict[str, Any]) -> EventContext | None:
    ctx = _task_context(payload)
    if ctx is not None:
        ctx.to_user = User.objects.filter(pk=_id(payload, "to_user_id")).first()
    return ctx


def _registration_context(reg: Registration) -> EventContext:
    owner = reg.owner_person
    return EventContext(
        values={
            "registration_no": reg.registration_no,
            "plate_no": {"bn": reg.plate_no_bn, "en": reg.plate_no_en},
            "valid_until": reg.valid_until,
            "zone_name": _zone_name(reg.op_zone),
        },
        zone=reg.op_zone,
        registration=reg,
        vehicle=reg.vehicle,
        owner=owner,
        officer_path=f"/officer/vehicles/{reg.vehicle_id}",
        citizen_path="/citizen/vehicles",
    )


def _registration(payload: dict[str, Any]) -> Registration | None:
    return (
        Registration.objects.select_related("op_zone", "vehicle", "owner_person")
        .filter(pk=_id(payload, "registration_id"))
        .first()
    )


@event("registration.issued", {**REG_VARS, "zone_name": APP_VARS["zone_name"]})
def _issued(payload: dict[str, Any]) -> EventContext | None:
    reg = _registration(payload)
    return _registration_context(reg) if reg else None


REASON_VARS = {
    **REG_VARS,
    "zone_name": APP_VARS["zone_name"],
    "reason": ("Reason given by the officer", "কর্মকর্তার দেওয়া কারণ"),
}


def _status_context(payload: dict[str, Any], status: str) -> EventContext | None:
    """The registration with the reason of its last change to ``status`` (read from the history,
    so a later change does not rewrite this message)."""
    reg = _registration(payload)
    if reg is None:
        return None
    ctx = _registration_context(reg)
    row = reg.status_history.filter(to_status=status).order_by("-at", "-created_at").first()
    ctx.values["reason"] = row.reason if row else ""
    return ctx


# reasons the jobs write as codes
_REASON_WORDS = {"END_OF_LIFE": {"bn": "অর্থনৈতিক আয়ু শেষ", "en": "End of economic life"}}


@event("registration.cancelled", REASON_VARS)
def _cancelled(payload: dict[str, Any]) -> EventContext | None:
    ctx = _status_context(payload, "CANCELLED")
    if ctx is not None:
        ctx.values["reason"] = _REASON_WORDS.get(ctx.values["reason"], ctx.values["reason"])
    return ctx


@event("registration.suspended", REASON_VARS)
def _suspended(payload: dict[str, Any]) -> EventContext | None:
    return _status_context(payload, "SUSPENDED")


@event("registration.reinstated", REASON_VARS)
def _reinstated(payload: dict[str, Any]) -> EventContext | None:
    return _status_context(payload, "ACTIVE")


@event("registration.qr_reissued", {**REG_VARS, "zone_name": APP_VARS["zone_name"]})
def _qr_reissued(payload: dict[str, Any]) -> EventContext | None:
    return _issued(payload)


@event("registration.transferred", {**REG_VARS, "zone_name": APP_VARS["zone_name"]})
def _transferred(payload: dict[str, Any]) -> EventContext | None:
    reg = _registration(payload)
    if reg is None:
        return None
    ctx = _registration_context(reg)
    ctx.owner = Person.objects.filter(pk=_id(payload, "from_person_id")).first()  # the old owner
    ctx.new_owner = Person.objects.filter(pk=_id(payload, "to_person_id")).first()
    return ctx


CASE_VARS = {
    "case_no": ("Case number", "মামলার নম্বর"),
    "offence_code": ("Offence code", "অপরাধ কোড"),
    "offence_name": ("Offence", "অপরাধ"),
    "fine_amount": ("Fine amount", "জরিমানার পরিমাণ"),
    "payer_name": ("Who pays the fine", "জরিমানা কে দেবেন"),
    "due_date": ("Last day to pay", "পরিশোধের শেষ তারিখ"),
}


def _enforcement_case(payload: dict[str, Any]) -> EventContext | None:
    """A case has no application: its message is built from the case itself. ``owner`` is the
    person who pays; ``vehicle_owner`` is set only when the vehicle's owner is somebody else, who
    is told for information (X4.1)."""
    from apps.enforcement.models import EnfCase

    case = (
        EnfCase.objects.select_related(
            "offence_type",
            "owner_person",
            "vehicle_owner_person",
            "fine_invoice",
            "driver_profile__person",
            "registration__vehicle__op_zone",
            "application__op_zone",
        )
        .filter(pk=_id(payload, "case_id"))
        .first()
    )
    if case is None:
        return None
    vehicle = case.registration.vehicle if case.registration else None
    zone = vehicle.op_zone if vehicle else (case.application.op_zone if case.application else None)
    who = case.owner_person
    # a vehicle case may name a driver who does not pay: never tell them the fine is theirs
    if who is None and case.subject_type == "DRIVER" and case.driver_profile:
        who = case.driver_profile.person
    informed = case.vehicle_owner_person
    if informed is not None and who is not None and informed.pk == who.pk:
        informed = None
    invoice = case.fine_invoice
    return EventContext(
        values={
            "case_no": case.case_no,
            "offence_code": case.offence_type.offence_code,
            "offence_name": {"bn": case.offence_type.title_bn, "en": case.offence_type.title_en},
            # what is to be paid: the invoice's balance (VAT included), else the fine
            "fine_amount": _money(
                invoice.total - invoice.paid_total
                if invoice and invoice.status in ("UNPAID", "PARTIAL")
                else (invoice.total if invoice else case.fine_amount)
            ),
            "payer_name": {"bn": who.name_bn, "en": who.name_en or who.name_bn} if who else "—",
            "due_date": invoice.due_date if invoice else None,
            "zone_name": _zone_name(zone),
        },
        zone=zone,
        vehicle=vehicle,
        registration=case.registration,
        applicant=who,
        owner=who,
        vehicle_owner=informed,
        officer_path="/officer/enforcement",
        citizen_path="/citizen/cases",
    )


for _code in (
    "enforcement.case_filed",
    "enforcement.case_settled",
    "enforcement.case_forwarded",
    "enforcement.case_withdrawn",
    "enforcement.case_reopened",  # X1.3: the fine's payment was reversed or refunded
    "fine.due_reminder",  # X4.1: an unpaid fine is due soon or overdue
):
    event(_code, {**APP_VARS, **CASE_VARS})(_enforcement_case)


ACCIDENT_VARS = {
    "accident_no": ("Accident number", "দুর্ঘটনার নম্বর"),
    "accident_date": ("Accident date", "দুর্ঘটনার তারিখ"),
    "vehicle_chassis": ("Vehicle chassis", "যানবাহনের চেসিস"),
}


@event("accident.recorded", {**APP_VARS, **ACCIDENT_VARS})
def _accident_recorded(payload: dict[str, Any]) -> EventContext | None:
    """One event per involved vehicle (X4.2): its owner on that day, its identified driver and
    its zone's officers."""
    from apps.enforcement.models import EnfAccident, EnfAccidentVehicle

    accident = EnfAccident.objects.filter(pk=_id(payload, "accident_id")).first()
    if accident is None:
        return None
    row = (
        EnfAccidentVehicle.objects.select_related(
            "vehicle__op_zone", "owner_person", "driver_profile__person"
        )
        .filter(accident=accident, pk=_id(payload, "involvement_id"))
        .first()
    )
    vehicle = row.vehicle if row else None
    zone = vehicle.op_zone if vehicle else None
    owner = row.owner_person if row else None
    driver = row.driver_profile.person if row and row.driver_profile else None
    return EventContext(
        values={
            "accident_no": accident.accident_no,
            "accident_date": accident.accident_date,
            "vehicle_chassis": vehicle.chassis_no if vehicle else "-",
            "zone_name": _zone_name(zone),
        },
        zone=zone,
        vehicle=vehicle,
        applicant=owner,
        owner=owner,
        driver=driver,
        officer_path=f"/officer/enforcement/accidents/{accident.pk}",
    )


EXPORT_VARS = {
    "export_id": ("Export id", "রপ্তানি নম্বর"),
    "definition_name": ("Report name", "রিপোর্টের নাম"),
    "format": ("Format", "প্রকার"),
}


@event("export.ready", EXPORT_VARS)
def _export_ready(payload: dict[str, Any]) -> EventContext | None:
    from apps.reports.models import ReportExport

    export = (
        ReportExport.objects.select_related("definition", "created_by")
        .filter(pk=_id(payload, "export_id"))
        .first()
    )
    if export is None or export.created_by is None or export.definition is None:
        return None
    return EventContext(
        values={
            "export_id": str(export.pk),
            "definition_name": export.definition.name_en or export.definition.name_bn,
            "format": export.format,
            "requester_id": str(export.created_by_id),
        },
        officer_path=f"/officer/reports?export={export.pk}",
    )


FITNESS_VARS = {
    "inspection_no": ("Inspection number", "পরিদর্শন নম্বর"),
    "result": ("Result", "ফলাফল"),
    "cert_no": ("Certificate number", "সনদ নম্বর"),
    "zone_name": APP_VARS["zone_name"],
}


def _fitness_context(payload: dict[str, Any]) -> EventContext | None:
    vehicle = Vehicle.objects.select_related("op_zone").filter(pk=_id(payload, "vehicle")).first()
    if vehicle is None:
        return None
    owner = fleet_selectors.current_owner(vehicle)
    result = str(payload.get("result", ""))
    return EventContext(
        values={
            "inspection_no": str(payload.get("inspection_no", "")),
            "result": {
                "PASS": {"bn": "উত্তীর্ণ", "en": "passed"},
                "FAIL": {"bn": "অনুত্তীর্ণ", "en": "failed"},
            }.get(result, {"bn": result, "en": result}),
            "cert_no": str(payload.get("cert_no", "")),
            "zone_name": _zone_name(vehicle.op_zone),
        },
        zone=vehicle.op_zone,
        vehicle=vehicle,
        owner=owner.person if owner else None,
        officer_path=f"/officer/vehicles/{vehicle.pk}",
        citizen_path="/citizen/vehicles",
    )


for _code in (
    "fitness.failed",
    "fitness.passed",
    "fitness.countersigned",
    "fitness.revoked",
    "fitness.inspected",
):
    event(_code, FITNESS_VARS)(_fitness_context)


@event("issuance.failed", {**APP_VARS, "error": ("Error code", "ত্রুটির কোড")})
def _issuance_failed(payload: dict[str, Any]) -> EventContext | None:
    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    ctx.values["error"] = str(payload.get("error", ""))[:60]
    return ctx


# X1.4: failures a person has to act on (they were announced to nobody before)
FAILURE_VARS = {**APP_VARS, "error": ("Error code", "ত্রুটির কোড")}


def _failed_application(payload: dict[str, Any]) -> EventContext | None:
    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    ctx.values["error"] = str(payload.get("code", ""))[:60]
    return ctx


for _code in ("application.form_number_failed", "application.stage_resume_failed"):
    event(_code, FAILURE_VARS)(_failed_application)
for _code in ("application.fitness_failed", "rejection.letter_failed"):
    event(_code, APP_VARS)(_simple_application)


@event(
    "appeal.letter_failed",
    {**APP_VARS, "appeal_no": ("Appeal number", "আপিল নম্বর")},
)
def _appeal_letter_failed(payload: dict[str, Any]) -> EventContext | None:
    appeal = Appeal.objects.select_related("application").filter(pk=_id(payload, "appeal_id"))
    found = appeal.first()
    if found is None or found.application is None:
        return None
    ctx = _application_context(found.application)
    ctx.values["appeal_no"] = found.appeal_no
    ctx.officer_path = f"/officer/appeals/{found.pk}"
    return ctx


@event("issuance.documents_failed", {**REG_VARS, "error": ("Error code", "ত্রুটির কোড")})
def _documents_failed(payload: dict[str, Any]) -> EventContext | None:
    reg = _registration(payload)
    if reg is None:
        return None
    ctx = _registration_context(reg)
    ctx.values["error"] = str(payload.get("error", ""))[:60]
    return ctx


@event(
    "nid_limit.flagged",
    {**APP_VARS, "count": ("Registrations held", "ধারণকৃত নিবন্ধন"), "limit": ("Limit", "সীমা")},
)
def _nid_flagged(payload: dict[str, Any]) -> EventContext | None:
    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    ctx.values["count"] = str(payload.get("count", ""))
    ctx.values["limit"] = str(payload.get("limit", ""))
    return ctx


@event(
    "nid_limit.owner_flagged",
    {"count": ("Registrations held", "ধারণকৃত নিবন্ধন"), "limit": ("Limit", "সীমা")},
)
def _owner_flagged(payload: dict[str, Any]) -> EventContext | None:
    person = Person.objects.filter(pk=_id(payload, "person_id")).first()
    if person is None:
        return None
    return EventContext(
        values={"count": str(payload.get("count", "")), "limit": str(payload.get("limit", ""))},
        owner=person,
        officer_path=f"/officer/owners/{person.pk}",
    )


@event(
    "notify.daily_cap_near",
    {"sent": ("Emails sent today", "আজ পাঠানো ইমেইল"), "cap": ("Daily cap", "দৈনিক সীমা")},
)
def _cap_near(payload: dict[str, Any]) -> EventContext | None:
    return EventContext(
        values={"sent": str(payload.get("sent", "")), "cap": str(payload.get("cap", ""))},
        officer_path="/officer/settings/notifications",
    )


# ------------------------------------------------------------------ sample data for previews

_SAMPLES: dict[str, Any] = {
    "recipient_name": {"bn": "রহিম উদ্দিন", "en": "Rahim Uddin"},
    "link": "https://example.dscc.gov.bd/open/0000",
    "application_no": "APP-2026-000042",
    "application_type": labels.TYPE["NEW"],
    "zone_name": {"bn": "অঞ্চল গ", "en": "Zone GA"},
    "inspection_no": "INS-2026-000001",
    "cert_no": "FIT-2026-000001",
    "appeal_no": "APL-2026-000001",
    "step_name": {"bn": "নথি ও এনআইডি যাচাই", "en": "Document and NID verification"},
    "decision": labels.DECISION["OVERTURNED"],
    "result": {"bn": "অনুত্তীর্ণ", "en": "failed"},
    "reason": "needs a senior",
    "error": "NID_LIMIT_EXCEEDED",
    "count": "5",
    "limit": "5",
    "sent": "360",
    "cap": "400",
}
_SAMPLE_DATES = ("valid_until", "due_on", "deadline", "appeal_deadline", "valid_to")


def sample_values(code: str) -> dict[str, Any]:
    """Made-up values for every variable of an event, for the template editor's preview."""
    from datetime import date, timedelta

    from apps.core import city

    c = city.get_city()
    # samples that carry the city's own words (X2.5): its number prefix and plate prefix
    own: dict[str, Any] = {
        "application_state": labels.pair(labels.STATE, "UNDER_DSCC_VERIFICATION"),
        "registration_no": f"{city.registration_prefix()}-2026-000001",
        "plate_no": {"bn": f"{c.plate_bn}-গ-০০০১", "en": f"{c.plate_en}-GA-0001"},
        **city.message_values(),
    }
    base = date.today()
    out: dict[str, Any] = {}
    for name in variables_of(code):
        if name in _SAMPLE_DATES:
            out[name] = base + timedelta(days=10 if name != "valid_until" else 4380)
        else:
            out[name] = own.get(name, _SAMPLES.get(name, "…"))
    return out


# ------------------------------------------------------------------ P4.1: invoices, renewals

INVOICE_VARS = {
    "invoice_no": ("Invoice number", "চালান নম্বর"),
    "invoice_kind": ("What the invoice is for", "চালান কিসের জন্য"),
    "total": ("Amount (BDT)", "টাকার পরিমাণ"),
    "due_date": ("Last day to pay", "পরিশোধের শেষ তারিখ"),
}
CYCLE_VARS = {
    **REG_VARS,
    "zone_name": APP_VARS["zone_name"],
    "cycle_no": ("Renewal year number", "নবায়ন বছরের ক্রম"),
    "due_on": ("Renewal due date", "নবায়নের শেষ তারিখ"),
    "days_left": ("Days left", "বাকি দিন"),
    "amount": ("Amount due (BDT)", "বকেয়া টাকা"),
}


def _money(amount: Any) -> dict[str, str]:
    from decimal import Decimal

    from apps.finance.documents import money_bn, money_en

    return {"bn": money_bn(Decimal(amount)), "en": money_en(Decimal(amount))}


def _plain_money(amount: Any) -> dict[str, str]:
    """An amount without the taka sign in Bangla, for the texts that say "টাকা" themselves."""
    if amount in (None, ""):
        return {"bn": "", "en": ""}
    money = _money(amount)
    return {"bn": money["bn"].removeprefix("৳ "), "en": money["en"]}


def _iso_date(value: Any) -> Any:
    """A date that travelled in an event payload as text, so that it is written like the others."""
    from datetime import date as date_cls

    return date_cls.fromisoformat(str(value)) if value else ""


def _has_its_own_fee_message(invoice: Any) -> bool:
    """A driving or garage licence fee is announced by the module (``driving.fee_due`` …): with
    this message too the applicant got two texts for one fee (B-155)."""
    from apps.driving import notifications as driving
    from apps.garage import notifications as garage

    codes: tuple[str, ...] = {
        "DRIVING_LICENCE": (driving.FEE_CODE, driving.LICENCE_FEE_CODE),
        "GARAGE_LICENCE": (garage.FEE_CODE, *garage.LICENCE_FEE_CODES),
    }.get(invoice.application.type if invoice.application else "", ())
    return bool(codes) and invoice.lines.filter(code__in=codes).exists()


def _fee_due_on(app: Any) -> Any:
    """Until when the application's newest invoice is to be paid."""
    invoice = app.invoices.order_by("created_at").last()
    return invoice.due_date if invoice is not None else ""


@event("invoice.created", INVOICE_VARS)
def _invoice_created(payload: dict[str, Any]) -> EventContext | None:
    """Only invoices the payer still has to pay and that no other message already announces: an
    unpaid application-stage, request or manual invoice (renewals have their own reminders, a
    counter-paid invoice is already settled)."""
    from apps.finance.enums import InvoiceKind, InvoiceStatus
    from apps.finance.models import Invoice

    invoice = (
        Invoice.objects.select_related("payer_person", "registration__op_zone", "application")
        .filter(pk=_id(payload, "invoice_id"))
        .first()
    )
    if (
        invoice is None
        or invoice.payer_person is None
        or invoice.status != InvoiceStatus.UNPAID
        or invoice.kind not in (InvoiceKind.APPLICATION, InvoiceKind.REQUEST, InvoiceKind.MANUAL)
    ):
        return None
    if _has_its_own_fee_message(invoice):
        return None
    zone = invoice.registration.op_zone if invoice.registration else None
    return EventContext(
        values={
            "invoice_no": invoice.invoice_no,
            "invoice_kind": labels.pair(labels.INVOICE_KIND, invoice.kind),
            "total": _money(invoice.total),
            "due_date": invoice.due_date,
        },
        zone=zone,
        application=invoice.application,
        applicant=invoice.payer_person,
        owner=invoice.payer_person,
        officer_path="/officer/revenue",
        citizen_path="/citizen/dues",
    )


PAYMENT_VARS = {
    "invoice_no": INVOICE_VARS["invoice_no"],
    "receipt_no": ("Receipt number", "রসিদ নম্বর"),
    "payment_no": ("Payment number", "পরিশোধ নম্বর"),
    "amount": ("Amount (BDT)", "টাকার পরিমাণ"),
    "channel": ("Payment channel", "পরিশোধ মাধ্যম"),
    "reason": ("Reason or code", "কারণ বা কোড"),
}


# why a payment did not complete, in words; a code not listed here is for the finance office
_FAILURES = {
    "FAILED": ("পেমেন্ট সেবা পরিশোধটি গ্রহণ করেনি", "the payment service did not accept it"),
    "CANCELLED": ("পরিশোধ বাতিল করা হয়েছে", "it was cancelled"),
    "EXPIRED": ("সময় শেষ হয়ে গেছে", "the time ran out"),
    "GATEWAY_ERROR": ("পেমেন্ট সেবা সাড়া দেয়নি", "the payment service did not answer"),
    "SLIP_REJECTED": ("জমার স্লিপ গ্রহণ করা হয়নি", "the deposit slip was not accepted"),
}


def _failure(code: str) -> dict[str, str]:
    bn, en = _FAILURES.get(code, (code, code))
    return {"bn": bn, "en": en}


def _payment_context(payload: dict[str, Any]) -> EventContext | None:
    from apps.finance.models import Payment
    from apps.finance.receipts import CHANNEL_LABELS

    payment = (
        Payment.objects.select_related(
            "invoice__payer_person", "invoice__registration__op_zone", "invoice__application"
        )
        .filter(pk=_id(payload, "payment_id"))
        .first()
    )
    if payment is None:
        return None
    invoice = payment.invoice
    receipt = getattr(payment, "receipt", None)
    bn, en = CHANNEL_LABELS.get(payment.channel, (payment.channel, payment.channel))
    return EventContext(
        values={
            "invoice_no": invoice.invoice_no,
            "receipt_no": receipt.receipt_no if receipt else "—",
            "payment_no": payment.payment_no,
            "amount": _money(payment.amount),
            "channel": {"bn": bn, "en": en},
            "reason": _failure(payment.failure_code)
            if payment.failure_code
            else payment.reverse_reason or "",
        },
        zone=invoice.registration.op_zone if invoice.registration else None,
        application=invoice.application,
        applicant=invoice.payer_person,
        owner=invoice.payer_person,
        officer_path="/officer/payments",
        citizen_path="/citizen/payments",
    )


@event("payment.received", PAYMENT_VARS)
def _payment_received(payload: dict[str, Any]) -> EventContext | None:
    return _payment_context(payload)


@event("payment.failed", PAYMENT_VARS)
def _payment_failed(payload: dict[str, Any]) -> EventContext | None:
    return _payment_context(payload)


@event("payment.reversed", PAYMENT_VARS)
def _payment_reversed(payload: dict[str, Any]) -> EventContext | None:
    return _payment_context(payload)


@event("payment.mismatch", PAYMENT_VARS)
def _payment_mismatch(payload: dict[str, Any]) -> EventContext | None:
    ctx = _payment_context(payload)
    if ctx is not None:
        ctx.values["reason"] = str(payload.get("code", ""))[:40]
    return ctx


MANUFACTURER_VARS = {
    "manufacturer": ("Manufacturer name", "প্রস্তুতকারকের নাম"),
    "licence_no": ("Licence number", "লাইসেন্স নম্বর"),
    "valid_to": ("Licence valid until", "লাইসেন্সের মেয়াদ"),
    "batch_no": ("Batch number", "ব্যাচ নম্বর"),
    "count": ("Number of chassis", "চেসিসের সংখ্যা"),
    "organisation_code": ("Organisation code", "প্রতিষ্ঠানের কোড"),
    "days_left": ("Days left", "বাকি দিন"),
    "decision": ("Decision", "সিদ্ধান্ত"),
    "note": ("Reviewer's reason", "পর্যালোচকের কারণ"),
}

_CHASSIS_DECISIONS = {
    "VERIFIED": ("যাচাইকৃত", "Verified"),
    "RETURNED": ("ফেরত", "Returned"),
    "REJECTED": ("প্রত্যাখ্যাত", "Rejected"),
    "APPROVED": ("অনুমোদিত", "Approved"),
    "DISAPPROVED": ("অননুমোদিত", "Disapproved"),
}


def _manufacturer_context(payload: dict[str, Any]) -> EventContext | None:
    from apps.fleet.models import ChassisBatch, Manufacturer

    maker = (
        Manufacturer.objects.select_related("organisation")
        .filter(pk=_id(payload, "manufacturer"))
        .first()
    )
    if maker is None:
        return None
    values: dict[str, Any] = {
        "manufacturer": {"bn": maker.name_bn, "en": maker.name_en or maker.name_bn},
        "licence_no": maker.licence_no,
        "valid_to": maker.licence_valid_to,
        "organisation_code": maker.organisation.code if maker.organisation else "",
        "batch_no": "",
        "count": str(payload.get("count", "")),
        "decision": "",
        "days_left": str(payload.get("days_left", "")),
        "note": str(payload.get("note", "")),
    }
    pair = _CHASSIS_DECISIONS.get(str(payload.get("decision", "")))
    if pair:
        values["decision"] = {"bn": pair[0], "en": pair[1]}
    if payload.get("batch"):
        batch = ChassisBatch.objects.filter(pk=_id(payload, "batch")).first()
        values["batch_no"] = batch.batch_no if batch else ""
    # the maker gets the portal page, the reviewers the review page
    maker_side = bool(payload.get("decision")) and payload.get("decision") != "VERIFIED"
    return EventContext(
        values=values,
        officer_path=("/officer/manufacturer/chassis" if maker_side else "/officer/chassis-review"),
    )


event("manufacturer.licence_expired", MANUFACTURER_VARS)(_manufacturer_context)
event("manufacturer.licence_expiring", MANUFACTURER_VARS)(_manufacturer_context)
event("chassis.batch_submitted", MANUFACTURER_VARS)(_manufacturer_context)
event("chassis.batch_verified", MANUFACTURER_VARS)(_manufacturer_context)
event("chassis.batch_reviewed", MANUFACTURER_VARS)(_manufacturer_context)


CHASSIS_ALERT_VARS = {
    "chassis_no": ("Chassis number", "চেসিস নম্বর"),
    "manufacturer": ("Manufacturer", "প্রস্তুতকারক"),
    "reason": ("Why", "কারণ"),
    "inspection_no": ("Inspection number", "পরিদর্শন নম্বর"),
}
_FREEZE_REASONS = {
    "FAILED_ATTEMPTS": ("বারবার ভুল বিক্রয় কোড", "repeated wrong sale codes"),
    "DUPLICATE_SERIAL": (
        "একই চেসিস বা মোটর নম্বরের আরেকটি যানবাহন",
        "another vehicle with the same number",
    ),
    "CHIP_MISMATCH": ("চিপ মেলেনি", "the chip did not match"),
}
_PART_NAMES = {
    "motor": ("মোটর", "motor"),
    "controller": ("কন্ট্রোলার", "controller"),
    "battery": ("ব্যাটারি", "battery"),
    "speedometer": ("স্পিডোমিটার", "speedometer"),
}


def _chassis_alert_context(payload: dict[str, Any]) -> EventContext | None:
    """X5.4: a frozen chassis, or parts that do not match at the fitness inspection."""
    from apps.fleet.models import ChassisMaster

    chassis = (
        ChassisMaster.objects.select_related("manufacturer")
        .filter(pk=_id(payload, "chassis"))
        .first()
    )
    if chassis is None:
        return None
    maker = chassis.manufacturer
    parts = [_PART_NAMES[p] for p in payload.get("parts", []) if p in _PART_NAMES]
    pair = _FREEZE_REASONS.get(str(payload.get("reason", "")))
    if parts:
        pair = (", ".join(p[0] for p in parts), ", ".join(p[1] for p in parts))
    return EventContext(
        values={
            "chassis_no": chassis.chassis_no,
            "manufacturer": {"bn": maker.name_bn, "en": maker.name_en or maker.name_bn},
            "reason": {"bn": pair[0], "en": pair[1]} if pair else "",
            "inspection_no": str(payload.get("inspection_no", "")),
        },
        officer_path=f"/officer/settings/chassis/{chassis.pk}",
    )


CHASSIS_POLICY_VARS = {
    "setting": ("Setting changed", "যা বদলানো হয়েছে"),
    "change": ("Before and after", "আগে ও পরে"),
    "off": ("Protections now off", "এখন বন্ধ সুরক্ষা"),
}


def _chassis_protection_context(payload: dict[str, Any]) -> EventContext | None:
    """X16: a chassis protection switch (or "allow chassis numbers not in the system") changed.
    Names the setting and lists what is off now; no record, no person."""
    from apps.fleet import chassis_policy

    key = str(payload.get("key", ""))
    known = {k: (bn, en) for k, bn, en in chassis_policy.SWITCHES.values()}
    known[chassis_policy.ALLOW_UNKNOWN_KEY] = (
        "তালিকায় নেই এমন চেসিস অনুমোদন",
        "Allow chassis numbers not in the system",
    )
    known["ALL"] = ("সব চেসিস সুরক্ষা", "All chassis protections")
    name = known.get(key, (key, key))
    word = {True: ("চালু", "on"), False: ("বন্ধ", "off")}
    before, after = word[bool(payload.get("before"))], word[bool(payload.get("after"))]
    off = chassis_policy.labels([str(k) for k in payload.get("off", [])])
    return EventContext(
        values={
            "setting": {"bn": name[0], "en": name[1]},
            "change": {"bn": f"{before[0]} → {after[0]}", "en": f"{before[1]} → {after[1]}"},
            "off": {
                "bn": ", ".join(o["bn"] for o in off) or "কোনোটি নয়",
                "en": ", ".join(o["en"] for o in off) or "none",
            },
        },
        officer_path="/officer/settings/chassis",
    )


event("chassis.protection_changed", CHASSIS_POLICY_VARS)(_chassis_protection_context)
event("chassis.suspicious_attempt", CHASSIS_ALERT_VARS)(_chassis_alert_context)
event("chassis.duplicate_found", CHASSIS_ALERT_VARS)(_chassis_alert_context)
event("chassis.mismatch", CHASSIS_ALERT_VARS)(_chassis_alert_context)


def _chip_mismatch_context(payload: dict[str, Any]) -> EventContext | None:
    """X13.2: the chassis chip failed a check (at the fitness inspection or on the road). The
    reason code is shown to staff in words; a citizen is never an audience of this event."""
    from apps.tags.chips import reason_text

    ctx = _chassis_alert_context(payload)
    if ctx is None:
        return None
    bn, en = reason_text(str(payload.get("reason", "")))
    ctx.values["reason"] = {"bn": bn, "en": en}
    frozen = bool(payload.get("frozen"))
    ctx.values["action"] = (
        {"bn": "চেসিসটি স্থগিত করা হয়েছে।", "en": "The chassis is frozen."}
        if frozen
        else {"bn": "চেসিসটি স্থগিত করা হয়নি।", "en": "The chassis was not frozen."}
    )
    return ctx


event(
    "chassis.chip_mismatch",
    {
        **CHASSIS_ALERT_VARS,
        "action": ("What was done", "কী করা হয়েছে"),
    },
)(_chip_mismatch_context)


APPOINTMENT_VARS = {
    "application_no": ("Application number", "আবেদন নম্বর"),
    "purpose": ("Kind of appointment", "অ্যাপয়েন্টমেন্টের ধরন"),
    "scheduled_on": ("Date", "তারিখ"),
    "start_time": ("Time", "সময়"),
    "place_name": ("Place", "স্থান"),
}
_PURPOSES = {
    "DL_EXAM": ("ড্রাইভিং পরীক্ষা", "driving exam"),
    "SITE_VISIT": ("স্থান পরিদর্শন", "site visit"),
    "FACTORY_VISIT": ("কারখানা পরিদর্শন", "factory visit"),
}


def _appointment_context(payload: dict[str, Any]) -> EventContext | None:
    """X3.3: an exam or visit of a licence application. The applicant and the officers put on it."""
    from apps.licensing.models import Appointment

    appt = (
        Appointment.objects.select_related(
            "application__applicant_person", "application__op_zone", "place"
        )
        .filter(pk=_id(payload, "appointment"))
        .first()
    )
    if appt is None:
        return None
    app = appt.application
    bn, en = _PURPOSES.get(appt.purpose, (appt.purpose, appt.purpose))
    place_bn = appt.place.name_bn if appt.place else appt.location or "আবেদনে দেওয়া ঠিকানা"
    place_en = appt.place.name_en if appt.place else appt.location or "the address you gave"
    return EventContext(
        values={
            "application_no": app.application_no,
            "purpose": {"bn": bn, "en": en},
            "scheduled_on": appt.date,
            "start_time": appt.start_time or "",
            "place_name": {"bn": place_bn, "en": place_en},
            "officer_ids": (
                [str(i) for i in payload["only_officers"]]
                if "only_officers" in payload
                else [str(u.pk) for u in appt.officers.all()]
            ),
        },
        zone=app.op_zone,
        application=app,
        # officers newly put on it: only they are told
        applicant=None if "only_officers" in payload else app.applicant_person,
        officer_path="/officer/appointments",
        citizen_path=f"/citizen/licence-applications/{app.pk}",
    )


for _code in ("appointment.scheduled", "appointment.changed", "appointment.cancelled"):
    event(_code, APPOINTMENT_VARS)(_appointment_context)


ACCOUNT_VARS = {
    "changed": ("What was changed (mobile, e-mail or username)", "কী বদলানো হয়েছে"),
    "channel": ("The channel the link was sent by", "যে মাধ্যমে লিংক পাঠানো হয়েছে"),
}


_CHANGED = {
    "mobile": {"bn": "মোবাইল", "en": "mobile"},
    "email": {"bn": "ইমেইল", "en": "e-mail"},
    "username": {"bn": "ইউজারনেম", "en": "username"},
}


def _changed_text(codes: str) -> dict[str, str]:
    """``mobile, email`` as the reader's own words (B-142)."""
    parts = [c.strip() for c in codes[:60].split(",") if c.strip()]
    return {lg: ", ".join(_CHANGED.get(c, {}).get(lg, c) for c in parts) for lg in ("bn", "en")}


def _account_context(payload: dict[str, Any]) -> EventContext | None:
    """X9.3: an officer changed a citizen account. Told to the account itself, never with the
    contact, the password or the officer's name in the message."""
    account = User.objects.select_related("person").filter(pk=_id(payload, "user_id")).first()
    if account is None:
        return None
    return EventContext(
        values={
            "changed": _changed_text(str(payload.get("changed", ""))),
            "channel": str(payload.get("channel", ""))[:10],
        },
        to_user=account,
        citizen_path="/citizen/home",
    )


for _code in (
    "citizen_account.contact_changed",
    "citizen_account.password_reset_by_officer",
    "citizen_account.locked",
    "citizen_account.unlocked",
    "citizen_account.password_set_by_officer",
    "citizen_account.signed_out_by_officer",
):
    event(_code, ACCOUNT_VARS)(_account_context)


COMMITTEE_VARS = {
    "application_no": ("Application number", "আবেদন নম্বর"),
    "committee_name": ("Committee", "কমিটি"),
    "round_no": ("Round number", "পর্যায় নম্বর"),
    "decision": ("Decision", "সিদ্ধান্ত"),
}
_DECISIONS = {
    "APPROVE": ("অনুমোদন", "approved"),
    "REJECT": ("প্রত্যাখ্যান", "rejected"),
    "RETURN": ("ফেরত", "returned"),
}


def _committee_context(payload: dict[str, Any]) -> EventContext | None:
    """X3.4: a round of a licence committee. Told to the sitting members only (the applicant
    hears of a return or a decision through the application's own events)."""
    from apps.licensing.committees import sitting_members
    from apps.licensing.models import CommitteeRound

    round_ = (
        CommitteeRound.objects.select_related("committee", "application__op_zone")
        .filter(pk=_id(payload, "round"))
        .first()
    )
    if round_ is None or round_.committee is None:
        return None
    bn, en = _DECISIONS.get(round_.decision, ("", ""))
    return EventContext(
        values={
            "application_no": round_.application.application_no,
            "committee_name": {"bn": round_.committee.name_bn, "en": round_.committee.name_en},
            "round_no": round_.number,
            "decision": {"bn": bn, "en": en},
            "member_ids": payload.get("members")
            or [str(s.user_id) for s in sitting_members(round_.committee_id)],
        },
        zone=round_.application.op_zone,
        application=round_.application,
        applicant=None,
        officer_path=f"/officer/committee/rounds/{round_.pk}",
    )


for _code in ("committee.round_opened", "committee.decided"):
    event(_code, COMMITTEE_VARS)(_committee_context)


LICENCE_VARS = {
    "licence_no": ("Licence number", "লাইসেন্স নম্বর"),
    "licence_kind": ("Kind of licence", "লাইসেন্সের ধরন"),
    "holder": ("Licence holder", "লাইসেন্সধারী"),
    "valid_until": ("Licence valid until", "লাইসেন্সের মেয়াদ"),
    "days_left": ("Days left", "বাকি দিন"),
}


def _licence_context(payload: dict[str, Any]) -> EventContext | None:
    """X3.1: a licence of any kind. The holder person is the APPLICANT audience, the company's
    users are EVENT_ORGANISATION (manufacturer kinds)."""
    from apps.licensing import selectors as licensing_selectors
    from apps.licensing.documents import TITLES
    from apps.licensing.models import Licence

    licence = (
        Licence.objects.select_related("holder_person", "organisation", "ward__op_zone")
        .filter(pk=_id(payload, "licence"))
        .first()
    )
    if licence is None:
        return None
    title = TITLES.get(licence.kind, (licence.kind, licence.kind))
    return EventContext(
        values={
            "licence_no": licence.licence_no,
            "licence_kind": {"bn": title[0], "en": title[1]},
            "holder": licensing_selectors.holder_label(licence),
            "valid_until": licence.valid_until,
            "days_left": str(payload.get("days_left", "")),
            "organisation_code": licence.organisation.code if licence.organisation else "",
        },
        zone=licence.ward.op_zone if licence.ward else None,
        applicant=licence.holder_person,
        officer_path=f"/officer/licences/{licence.pk}",
        company_path="/officer/manufacturer/models",
        citizen_path="/citizen/licences",
    )


event("licence.expiring", LICENCE_VARS)(_licence_context)


def _licence_status_context(payload: dict[str, Any]) -> EventContext | None:
    """The licence with the reason the officer gave for this change."""
    ctx = _licence_context(payload)
    if ctx is not None:
        ctx.values["reason"] = str(payload.get("reason", ""))
    return ctx


LICENCE_REASON_VARS = {**LICENCE_VARS, "reason": REASON_VARS["reason"]}
for _code in ("licence.suspended", "licence.reinstated", "licence.cancelled"):
    event(_code, LICENCE_REASON_VARS)(_licence_status_context)


def _licence_expired_context(payload: dict[str, Any]) -> EventContext | None:
    """The generic expiry message, except for the garage and charging licences: the garage module
    sends its own (``garage.licence_expired``, which names the garage), so the holder gets one
    message, not two (XR-3 review)."""
    from apps.licensing.models import Licence

    kind = Licence.objects.filter(pk=_id(payload, "licence")).values_list("kind", flat=True).first()
    if kind in ("GARAGE", "CHARGING"):
        return None
    return _licence_context(payload)


event("licence.expired", LICENCE_VARS)(_licence_expired_context)


def _cycle_context(payload: dict[str, Any]) -> EventContext | None:
    from datetime import date as date_cls

    from apps.compliance.models import AnnualCycle

    cycle = (
        AnnualCycle.objects.select_related(
            "invoice", "registration__op_zone", "registration__vehicle"
        )
        .filter(pk=_id(payload, "cycle_id"))
        .first()
    )
    if cycle is None:
        return None
    ctx = _registration_context(cycle.registration)
    # the money is asked of whoever was billed (after a transfer, a year already begun stays
    # with the former owner, who alone can see and pay it)
    payer = cycle.invoice.payer_person if cycle.invoice else None
    if payer is None:
        current = fleet_selectors.current_owner(cycle.registration.vehicle)
        payer = current.person if current else ctx.owner
    ctx.owner = payer
    due_on = payload.get("due_on")
    ctx.values.update(
        {
            "cycle_no": cycle.cycle_no,
            "due_on": date_cls.fromisoformat(str(due_on)) if due_on else cycle.renewal_due_on,
            "days_left": int(payload.get("days_left", 0)),
            "amount": _money(cycle.invoice.balance if cycle.invoice else 0),
        }
    )
    ctx.citizen_path = "/citizen/dues"
    ctx.officer_path = "/officer/revenue"
    return ctx


event("renewal.due", CYCLE_VARS)(_cycle_context)
event("renewal.overdue", CYCLE_VARS)(_cycle_context)


@event("fitness.expired", {**FITNESS_VARS, "valid_until": REG_VARS["valid_until"]})
def _fitness_expired(payload: dict[str, Any]) -> EventContext | None:
    from apps.compliance.models import FitnessCertificate

    cert = FitnessCertificate.objects.filter(pk=_id(payload, "certificate_id")).first()
    if cert is None:
        return None
    ctx = _fitness_context({"vehicle": cert.vehicle_id, "cert_no": cert.cert_no})
    if ctx is not None and cert.valid_until:
        ctx.values["valid_until"] = cert.valid_until
    return ctx


@event(
    "fitness.renewal_due",
    {
        **FITNESS_VARS,
        "valid_until": REG_VARS["valid_until"],
        "days_left": ("Days left", "বাকি দিন"),
    },
)
def _fitness_renewal_due(payload: dict[str, Any]) -> EventContext | None:
    from datetime import date as date_cls

    ctx = _fitness_context(
        {"vehicle": _id(payload, "vehicle_id"), "cert_no": payload.get("cert_no")}
    )
    if ctx is None:
        return None
    until = payload.get("valid_until")
    if until:
        ctx.values["valid_until"] = date_cls.fromisoformat(str(until))
    ctx.values["days_left"] = int(payload.get("days_left", 0))
    ctx.citizen_path = "/citizen/vehicles"
    return ctx


@event(
    "registration.life_ending",
    {
        **REG_VARS,
        "zone_name": APP_VARS["zone_name"],
        "life_end": ("End of economic life", "অর্থনৈতিক আয়ুষ্কালের শেষ"),
        "days_left": ("Days left", "বাকি দিন"),
    },
)
def _life_ending(payload: dict[str, Any]) -> EventContext | None:
    from datetime import date as date_cls

    reg = _registration(payload)
    if reg is None:
        return None
    ctx = _registration_context(reg)
    current = fleet_selectors.current_owner(reg.vehicle)
    ctx.owner = current.person if current else ctx.owner
    ctx.values["life_end"] = date_cls.fromisoformat(str(payload["life_end"]))
    ctx.values["days_left"] = int(payload.get("threshold", 0))
    return ctx


# ------------------------------------------------------------------ manufacturer (X5.2)

MFR_APPLICATION_VARS = {
    "application_no": ("Application number", "আবেদন নম্বর"),
    "company": ("Company", "প্রতিষ্ঠান"),
    "decision": ("Decision", "সিদ্ধান্ত"),
    "amount": ("Amount due", "বকেয়া অর্থ"),
    "licence_no": ("Licence number", "লাইসেন্স নম্বর"),
    "login_email": ("Company login email", "প্রতিষ্ঠানের লগইন ইমেইল"),
}


def _manufacturer_application_context(payload: dict[str, Any]) -> EventContext | None:
    """A manufacturer application: the applicant, and (once issued) the company's users."""
    from apps.finance.enums import InvoiceStatus
    from apps.licensing.models import Licence

    app = _application(payload)
    if app is None:
        return None
    form = app.form_data or {}
    company = (form.get("sections") or {}).get("company") or {}
    licence = (
        Licence.objects.select_related("organisation").filter(pk=_id(payload, "licence")).first()
    )
    invoice = app.invoices.filter(status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL))
    due = invoice.order_by("-created_at").first()
    bn, en = _DECISIONS.get(str(payload.get("decision", "")), ("", ""))
    organisation = licence.organisation if licence else None
    return EventContext(
        values={
            "application_no": app.application_no,
            "company": {
                "bn": company.get("name_bn", ""),
                "en": company.get("name_en", "") or company.get("name_bn", ""),
            },
            "decision": {"bn": bn, "en": en},
            "amount": _money(due.balance) if due else {"bn": "", "en": ""},
            "licence_no": licence.licence_no if licence else "",
            "login_email": (form.get("issue") or {}).get("login_email", ""),
            "organisation_code": organisation.code if organisation else "",
        },
        application=app,
        applicant=app.applicant_person,
        officer_path=f"/officer/licence-applications/{app.pk}",
        citizen_path=f"/citizen/licence-applications/{app.pk}",
    )


for _code in (
    "manufacturer.decided",
    "manufacturer.fee_due",
    "manufacturer.awaiting_issue",
    "manufacturer.licence_issued",
):
    event(_code, MFR_APPLICATION_VARS)(_manufacturer_application_context)


# X5.3: a company's model approval (a new model, or a larger quota). Told to the company's users.
MFR_MODEL_VARS = {
    "application_no": ("Application number", "আবেদন নম্বর"),
    "company": ("Company", "প্রতিষ্ঠান"),
    "model_name": ("Model", "মডেল"),
    "decision": ("Decision", "সিদ্ধান্ত"),
    "quota": ("Number approved", "অনুমোদিত সংখ্যা"),
    "licence_no": ("Licence number", "লাইসেন্স নম্বর"),
}


def _company_model_context(payload: dict[str, Any]) -> EventContext | None:
    from apps.licensing import selectors as licensing_selectors
    from apps.licensing.models import Licence

    app = _application(payload)
    if app is None:
        return None
    form = app.form_data or {}
    part = form.get("licence") or {}
    company = licensing_selectors.manufacturer_licence(part.get("organisation_id"))
    organisation = company.organisation if company else None
    if organisation is None:
        return None
    licence_id = payload.get("licence") and _id(payload, "licence")
    pk = licence_id or part.get("target")
    licence = Licence.objects.filter(pk=pk).first() if pk else None
    model_name = ((form.get("sections") or {}).get("model") or {}).get("model_name", "")
    if not model_name and licence is not None:
        model_name = licensing_selectors.subject_label(licence)["en"]
    bn, en = _DECISIONS.get(str(payload.get("decision", "")), ("", ""))
    return EventContext(
        values={
            "application_no": app.application_no,
            "company": {"bn": organisation.name_bn, "en": organisation.name_en},
            "model_name": model_name,
            "decision": {"bn": bn, "en": en},
            "quota": str(payload.get("count", "")),
            "licence_no": licence.licence_no if licence else "",
            "organisation_code": organisation.code,
        },
        application=app,
        officer_path=f"/officer/manufacturer/applications/{app.pk}",
    )


event("manufacturer.model_decided", MFR_MODEL_VARS)(_company_model_context)
event("manufacturer.model_licensed", MFR_MODEL_VARS)(_company_model_context)


# ---- X6.1: the driving licence (the learner permit)
DRIVING_VARS = {
    **NEXT_VARS,
    "application_no": ("Application number", "আবেদন নম্বর"),
    "permit_kind": ("Kind of permit", "অনুমতিপত্রের ধরন"),
    "fee_amount": ("Amount to pay", "পরিশোধযোগ্য টাকা"),
    "due_on": ("Pay by", "পরিশোধের শেষ তারিখ"),
    "fee_code": ("Fee code", "ফির কোড"),
    "reason": ("Why the application was returned", "ফেরত দেওয়ার কারণ"),
    "licence_no": ("Permit number", "অনুমতিপত্র নম্বর"),
    "valid_until": ("Permit valid until", "অনুমতিপত্রের মেয়াদ"),
    # X6.2: the exam result
    "exam_outcome": ("Exam result", "পরীক্ষার ফলাফল"),
    "attempt_no": ("Which attempt", "কত নম্বর সুযোগ"),
    "exam_date": ("Date of the exam", "পরীক্ষার তারিখ"),
    "next_attempt_on": ("Next attempt may be taken on", "পরবর্তী সুযোগের তারিখ"),
    "attempts_left": ("Attempts left", "বাকি সুযোগ"),
    # X6.3: the driving licence
    "licence_kind": ("Kind of licence", "লাইসেন্সের ধরন"),
}


def _driving_context(payload: dict[str, Any]) -> EventContext | None:
    """X6.1: the learner permit application. The applicant is the APPLICANT audience; the values
    hold the application number, the fee, the permit number and the reason — never a NID, a mobile
    number or an address (the catalogue's rule). X6.2 adds the exam result."""
    from apps.licensing.models import Licence

    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    licence = Licence.objects.filter(source_application=app, kind="LEARNER").first()
    amount = payload.get("amount")
    if amount is None:
        invoice = app.invoices.order_by("created_at").last()
        amount = invoice.total if invoice is not None else ""
    ctx.values.update(
        {
            "permit_kind": labels.pair(labels.TYPE, app.type),
            "fee_amount": _plain_money(amount),
            "due_on": _fee_due_on(app),
            "fee_code": str(payload.get("fee_code", "") or "DL_LEARNER"),
            "reason": str(payload.get("reason", "") or ""),
            "licence_no": licence.licence_no if licence is not None else "",
            "valid_until": licence.valid_until if licence is not None else "",
        }
    )
    ctx.values.update(_exam_values(app, payload))
    ctx.citizen_path = f"/citizen/licence-applications/{app.pk}"
    return ctx


def _driving_licence_context(payload: dict[str, Any]) -> EventContext | None:
    """X6.3: the driving licence of a passed applicant. The values hold the driving licence's
    own number and the day it is valid until — never a NID, a mobile number or an address."""
    from apps.licensing.models import Licence

    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    licence = Licence.objects.filter(source_application=app, kind="DRIVING").first()
    amount = payload.get("amount")
    if amount is None:
        invoice = app.invoices.order_by("created_at").last()
        amount = invoice.total if invoice is not None else ""
    ctx.values.update(
        {
            "permit_kind": labels.pair(labels.TYPE, app.type),
            "fee_amount": _plain_money(amount),
            "due_on": _fee_due_on(app),
            "fee_code": str(payload.get("fee_code", "") or "DL_LIC"),
            "reason": str(payload.get("reason", "") or ""),
            "licence_no": licence.licence_no if licence is not None else "",
            "valid_until": licence.valid_until if licence is not None else "",
            "licence_kind": str(payload.get("licence_kind", "") or "DRIVING"),
        }
    )
    ctx.citizen_path = f"/citizen/licence-applications/{app.pk}"
    return ctx


_EXAM_WORDS = {
    "PASS": {"bn": "উত্তীর্ণ", "en": "PASS"},
    "FAIL": {"bn": "অনুত্তীর্ণ", "en": "FAIL"},
    "ABSENT": {"bn": "অনুপস্থিত", "en": "ABSENT"},
}


def _exam_values(app: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """X6.2: what the exam result message says — the outcome, the attempt and when the next one
    may be taken. Empty for the events that are not about the exam."""
    from apps.driving import exam

    outcome = str(payload.get("outcome") or "")
    if not outcome:
        return {
            "exam_outcome": "",
            "attempt_no": "",
            "exam_date": "",
            "next_attempt_on": "",
            "attempts_left": "",
        }
    attempt_no = payload.get("attempt_no")
    next_on = exam.retake_available_on(app)
    return {
        "exam_outcome": _EXAM_WORDS.get(outcome, outcome),
        "attempt_no": str(attempt_no or ""),
        "exam_date": "",
        "next_attempt_on": next_on or "",
        "attempts_left": str(exam.attempts_left(app)),
    }


event("driving.fee_due", DRIVING_VARS)(_driving_context)
event("driving.returned", DRIVING_VARS)(_driving_context)
event("driving.approved", DRIVING_VARS)(_driving_context)
event("driving.exam_result", DRIVING_VARS)(_driving_context)  # X6.2
# X6.3: the driving licence's own two events
event("driving.licence_fee_due", DRIVING_VARS)(_driving_licence_context)
event("driving.licence_issued", DRIVING_VARS)(_driving_licence_context)


# ---- X7.1: the garage and charging point licence (the application and its verification)
GARAGE_VARS = {
    **NEXT_VARS,
    "application_no": ("Application number", "আবেদন নম্বর"),
    "licence_kind": ("Kind of licence applied for", "আবেদনের লাইসেন্সের ধরন"),
    "fee_amount": ("Amount to pay", "পরিশোধযোগ্য টাকা"),
    "due_on": ("Pay by", "পরিশোধের শেষ তারিখ"),
    "fee_code": ("Fee code", "ফির কোড"),
    "reason": ("Why the application was returned", "ফেরত দেওয়ার কারণ"),
    # X7.2: the licence itself (its number and the day it is valid until)
    "licence_no": ("Licence number", "লাইসেন্স নম্বর"),
    "valid_until": ("Last valid day", "মেয়াদ শেষের তারিখ"),
}


def _garage_context(payload: dict[str, Any]) -> EventContext | None:
    """X7.1: the garage and charging point licence application. The applicant is the APPLICANT
    audience; the values hold the application number, the fee, the kind of licence applied for
    and the reason — never a NID, a mobile number or an address (the catalogue's rule)."""
    app = _application(payload)
    if app is None:
        return None
    ctx = _application_context(app)
    amount = payload.get("amount")
    if amount is None:
        invoice = app.invoices.order_by("created_at").last()
        amount = invoice.total if invoice is not None else ""
    wants = ((app.form_data or {}).get("sections") or {}).get("request") or {}
    kinds: list[tuple[str, str]] = []
    if wants.get("wants_garage"):
        kinds.append(("গ্যারেজ", "Garage"))
    if wants.get("wants_charging"):
        kinds.append(("চার্জিং পয়েন্ট", "Charging"))
    # X8.2: the text message is English (the gateway carries ASCII only for now), so the kind of
    # licence is offered in both languages and each text is written in its own. The English kinds
    # are joined with a plus sign: the whole text has 60 characters, the prefix counted.
    ctx.values.update(
        {
            "licence_kind": {
                "bn": ", ".join(bn for bn, _en in kinds),
                "en": "+".join(en for _bn, en in kinds),
            },
            "fee_amount": _plain_money(amount),
            "due_on": _fee_due_on(app),
            "fee_code": str(payload.get("fee_code", "") or "GAR_APP"),
            "reason": str(payload.get("reason", "") or ""),
            "licence_no": str(payload.get("licence_no", "") or ""),
            "valid_until": _iso_date(payload.get("valid_until")),
        }
    )
    ctx.citizen_path = f"/citizen/licence-applications/{app.pk}"
    return ctx


event("garage.fee_due", GARAGE_VARS)(_garage_context)
event("garage.returned", GARAGE_VARS)(_garage_context)
event("garage.approved", GARAGE_VARS)(_garage_context)
# X7.2: the licence fee (after the CRO's decision) and the licence itself
event("garage.licence_fee_due", GARAGE_VARS)(_garage_context)
event("garage.licence_issued", GARAGE_VARS)(_garage_context)


# ---- X7.2: the expiry of a garage or charging point licence (the owner is told)
GARAGE_EXPIRY_VARS = {
    "licence_no": ("Licence number", "লাইসেন্স নম্বর"),
    "licence_kind": ("Kind of licence", "লাইসেন্সের ধরন"),
    "valid_until": ("Last valid day", "মেয়াদ শেষের তারিখ"),
}


def _garage_expiry_context(payload: dict[str, Any]) -> EventContext | None:
    """X7.2: a garage or charging point licence has ended. The holder (the owner) is the
    APPLICANT audience; the values hold the licence number, its kind and the last day — never a
    NID, a mobile number or an address (the catalogue's rule)."""
    from apps.licensing.documents import TITLES
    from apps.licensing.models import Licence

    licence = (
        Licence.objects.select_related("holder_person", "organisation", "ward__op_zone")
        .filter(pk=_id(payload, "licence_id"))
        .first()
    )
    if licence is None:
        return None
    title = TITLES.get(licence.kind, (licence.kind, licence.kind))
    return EventContext(
        values={
            "licence_no": licence.licence_no,
            "licence_kind": {"bn": title[0], "en": title[1]},
            "valid_until": licence.valid_until,
        },
        zone=licence.ward.op_zone if licence.ward else None,
        applicant=licence.holder_person,
        officer_path=f"/officer/licences/{licence.pk}",
        company_path="/officer/manufacturer/models",
        citizen_path="/citizen/licences",
    )


event("garage.licence_expired", GARAGE_EXPIRY_VARS)(_garage_expiry_context)


# ---- X13.1: a chip that looks cloned, fake or tampered with (staff are told; no citizen audience)
TAG_ALARM_VARS = {
    "tag_uid": ("Chip UID or TID", "চিপের ইউআইডি বা টিআইডি"),
    "tag_kind": ("Kind of chip", "চিপের ধরন"),
    "reason": ("Why the check failed", "যাচাই ব্যর্থ হওয়ার কারণ"),
    "blocked": ("Was the chip blocked", "চিপ আটকানো হয়েছে কি না"),
}


def _tag_alarm_context(payload: dict[str, Any]) -> EventContext | None:
    """X13.1: only the UID of the chip, its kind, the reason code and whether it was blocked —
    never a key, a decrypted block or a MAC (ADR-X111). The UID is the chip's public identity."""
    from apps.tags.enums import TagKind

    kind = str(payload.get("kind", "") or "")
    label = dict(TagKind.choices).get(kind, kind)
    blocked = bool(payload.get("blocked"))
    return EventContext(
        values={
            "tag_uid": str(payload.get("uid", "") or ""),
            "tag_kind": str(label),
            "reason": str(payload.get("reason", "") or ""),
            "blocked": {"bn": "হ্যাঁ" if blocked else "না", "en": "yes" if blocked else "no"},
        },
        officer_path="/officer/tags",
    )


PLATE_ALARM_VARS = {
    "registration_no": ("Registration number", "নিবন্ধন নম্বর"),
    "reason": ("Why the check failed", "যাচাই ব্যর্থ হওয়ার কারণ"),
    "place": ("Where", "কোথায়"),
}


def _plate_mismatch_context(payload: dict[str, Any]) -> EventContext | None:
    """X13.3: a plate check failed against its registration. Staff only (no citizen audience);
    the reason is shown as words, never a key or a MAC."""
    from apps.fleet.models import Registration
    from apps.tags.chips import reason_text

    reg_id = payload.get("registration")
    reg = Registration.objects.filter(pk=reg_id).first() if reg_id else None
    if reg is None:
        return None
    bn, en = reason_text(str(payload.get("reason", "")))
    return EventContext(
        values={
            "registration_no": reg.registration_no,
            "reason": {"bn": bn, "en": en},
            "place": str(payload.get("place", "") or ""),
        },
        officer_path="/officer/tags",
    )


event("plate.mismatch", PLATE_ALARM_VARS)(_plate_mismatch_context)
event("tag.clone_suspected", TAG_ALARM_VARS)(_tag_alarm_context)
event("tag.tamper_open", TAG_ALARM_VARS)(_tag_alarm_context)

# ---- X13.4/X13.5: a UHF reader flagged something (the police of that area are told)

WATCH_HIT_VARS = {
    "reason": ("Why it was flagged", "কেন চিহ্নিত হয়েছে"),
    "subject": ("The registration number, or the tag when none is known", "নিবন্ধন নম্বর বা ট্যাগ"),
    "reader": ("The reader that read it", "যে রিডার পড়েছে"),
    "proof": ("Whether the tag answered its challenge", "ট্যাগ প্রমাণ দিয়েছে কি না"),
}


def _watch_hit_context(payload: dict[str, Any]) -> EventContext | None:
    """The reason in words, the registration (or tag) and the reader. Never a key, a NID or the
    reader's credential. The zone and the police division route it to the officers of that area."""
    from apps.fleet.models import Registration
    from apps.tags.watch import RULE_TEXT

    reg_id = str(payload.get("registration") or "")
    reg = (
        Registration.objects.filter(pk=reg_id).select_related("op_zone").first() if reg_id else None
    )
    bn, en = RULE_TEXT.get(str(payload.get("rule", "")), ("নজরদারি", "Watch"))
    proven = bool(payload.get("authentic"))
    return EventContext(
        values={
            "reason": {"bn": bn, "en": en},
            "subject": reg.registration_no if reg else str(payload.get("uid", "") or ""),
            "reader": str(payload.get("reader", "") or ""),
            "proof": {
                "bn": "প্রমাণিত" if proven else "প্রমাণহীন",
                "en": "proven" if proven else "not proven",
            },
            "police_division_id": str(payload.get("police_division") or ""),
            "sms": bool(payload.get("sms")),
        },
        zone=reg.op_zone if reg is not None else None,
        registration=reg,
        officer_path="/officer/watch",
    )


event("watch.hit", WATCH_HIT_VARS)(_watch_hit_context)


# ---- X8.2: the real SMS gateway refused our messages (a wrong key, no credit left)


SMS_FAULT_VARS = {
    "provider": ("The SMS provider", "এসএমএস প্রদানকারী"),
    "response": ("What the provider answered", "প্রদানকারী যা বলেছে"),
}


@event("sms.provider_fault", SMS_FAULT_VARS)
def _sms_provider_fault(payload: dict[str, Any]) -> EventContext | None:
    """The gateway refused a message. The administrator is told (once an hour).

    Only the provider and its answer go into the context — never a phone number and never the
    message itself: the catalogue's rule (no contact details in a context) holds here too, and the
    number is in the SMS log, which the administrator can open.
    """
    return EventContext(
        values={
            "provider": str(payload.get("provider", "") or ""),
            "response": str(payload.get("response", "") or ""),
        },
    )
