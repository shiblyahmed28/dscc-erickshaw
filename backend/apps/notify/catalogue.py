"""The events that can notify, what each one may show and how its context is built.

Every builder returns an ``EventContext`` whose ``values`` hold **only whitelisted** facts: numbers
that are on the paper forms anyway (application, registration, plate), names, dates, deadlines and
links. A NID, a mobile number or an address is never put in a context, so a template cannot show
it (docs/SECURITY.md). A builder returns ``None`` when the thing the event is about no longer
exists; the event is then skipped with a log line, never an error.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings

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
    from_user: User | None = None
    to_user: User | None = None
    # path of the page the message links to, per portal (joined with PUBLIC_BASE_URL)
    officer_path: str = ""
    citizen_path: str = ""


# variable name → (English description, Bangla description), shown in the template editor
COMMON_VARIABLES = {
    "recipient_name": ("Name of the person who gets the message", "প্রাপকের নাম"),
    "link": ("Link to the page", "পাতার লিংক"),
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
    return f"{str(settings.PUBLIC_BASE_URL).rstrip('/')}{path}" if path else ""


# ------------------------------------------------------------------ builders

APP_VARS = {
    "application_no": ("Application number", "আবেদন নম্বর"),
    "application_type": ("Type of application", "আবেদনের ধরন"),
    "application_state": ("State of the application", "আবেদনের অবস্থা"),
    "zone_name": ("Operating zone", "অপারেটিং অঞ্চল"),
}
REG_VARS = {
    "registration_no": ("Registration number", "নিবন্ধন নম্বর"),
    "plate_no": ("Number plate", "নম্বর প্লেট"),
    "valid_until": ("Registration valid until", "নিবন্ধনের মেয়াদ"),
}


def _zone_name(zone: OpZone | None) -> dict[str, str]:
    return (
        {"bn": zone.name_bn, "en": zone.name_en or zone.name_bn} if zone else {"bn": "", "en": ""}
    )


def _application_context(app: Application) -> EventContext:
    return EventContext(
        values={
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
        officer_path=f"/officer/applications/{app.pk}",
        citizen_path=f"/citizen/applications/{app.pk}",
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
):
    event(_code, APP_VARS)(_simple_application)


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


@event("registration.cancelled", {**REG_VARS, "zone_name": APP_VARS["zone_name"]})
def _cancelled(payload: dict[str, Any]) -> EventContext | None:
    return _issued(payload)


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
    "application_state": labels.STATE["SUBMITTED"],
    "zone_name": {"bn": "অঞ্চল গ", "en": "Zone GA"},
    "registration_no": "DSCC-ER-2026-000001",
    "plate_no": {"bn": "ঢাকা দক্ষিণ-গ-০০০১", "en": "Dhaka South-GA-0001"},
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
_SAMPLE_DATES = ("valid_until", "due_on", "deadline", "appeal_deadline")


def sample_values(code: str) -> dict[str, Any]:
    """Made-up values for every variable of an event, for the template editor's preview."""
    from datetime import date, timedelta

    base = date.today()
    out: dict[str, Any] = {}
    for name in variables_of(code):
        if name in _SAMPLE_DATES:
            out[name] = base + timedelta(days=10 if name != "valid_until" else 4380)
        else:
            out[name] = _SAMPLES.get(name, "…")
    return out
