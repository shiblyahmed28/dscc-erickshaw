"""``/citizen/mine/`` (M4.3): the "vehicles and licences" tab of the mobile app.

A vehicle and a licence are the same kind of card: a title, a number, a state, some lines, papers
to download, perhaps a renewal, and the QR an officer scans. The words and what may be done come
with the answer; the rules are those of the web pages (``CitizenVehicleSerializer``,
``CitizenLicenceSerializer``). The app keeps the last answer to show it without internet, so the
QR is a picture in the answer."""

import base64
import io
from datetime import date
from typing import Any

import segno
from django.utils import timezone

from apps.core import settings_store
from apps.core.bangla_calendar import format_gregorian_bn
from apps.core.models import File
from apps.fleet import documents as fleet_documents
from apps.fleet import qr, qr_services
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.licensing import selectors as licensing_selectors
from apps.licensing.documents import STATUS_WORDS, TITLES
from apps.licensing.enums import LicenceStatus
from apps.licensing.models import Licence
from apps.workflow import licence_apps

from . import selectors, services
from .my_payments import Words, pair
from .serializers import CitizenVehicleSerializer

_VEHICLE_STATUS: dict[str, tuple[str, str, str]] = {
    "VALID": ("বৈধ", "Valid", "green"),
    "NOT_ELIGIBLE": ("চলাচলের যোগ্য নয়", "Not eligible to operate", "amber"),
    "SUSPENDED": ("স্থগিত", "Suspended", "red"),
    "CANCELLED": ("বাতিল", "Cancelled", "red"),
}
_LICENCE_COLOUR = {
    LicenceStatus.ACTIVE: "green",
    LicenceStatus.EXPIRED: "amber",
    LicenceStatus.SUSPENDED: "red",
    LicenceStatus.CANCELLED: "red",
    LicenceStatus.CLOSED: "grey",
}
_NOT_REGISTERED: Words = ("এখনও নিবন্ধিত নয়", "Not registered yet")
_REGISTRATION_NO: Words = ("নিবন্ধন নম্বর", "Registration number")
_CHASSIS: Words = ("চেসিস নম্বর", "Chassis number")
_VALID_UNTIL: Words = ("মেয়াদ শেষ", "Valid until")
_FITNESS: Words = ("ফিটনেস", "Fitness")
_DRIVER: Words = ("চালক", "Driver")
_NO_DRIVER: Words = ("চালক নেই", "No driver")
_FOLLOWS: Words = ("প্রস্তুতকারক লাইসেন্সের মেয়াদ পর্যন্ত", "While the company licence is valid")
_REASON: Words = ("কারণ", "Reason")
_FITNESS_TEXT: dict[str, Words] = {
    "VALID": ("{} পর্যন্ত বৈধ", "Valid until {}"),
    "EXPIRING": ("{} তারিখে শেষ হবে", "Ends on {}"),
    "EXPIRED": ("{} তারিখে শেষ হয়েছে", "Ended on {}"),
}
_MAY_NOT_OPERATE: Words = (
    "ফিটনেস নবায়ন না হওয়া পর্যন্ত এই ই-রিকশা চলাচল করতে পারবে না।",
    "This e-rickshaw may not operate until the fitness is renewed.",
)
_TRANSFER_SENT: Words = (
    "মালিকানা হস্তান্তরের আবেদন {} পাঠানো হয়েছে। মালিকানা বদলালে আপনাকে জানানো হবে।",
    "Ownership transfer {} was sent. You will be told when the ownership changes.",
)
_RENEW_FITNESS: Words = ("ফিটনেস নবায়ন করুন", "Renew the fitness")
_RENEW_LICENCE: Words = ("লাইসেন্স নবায়ন করুন", "Renew the licence")
_RENEWAL_OPEN: Words = ("নবায়নের আবেদন দেখুন", "See the renewal")
_PAPERS: dict[str, Words] = {
    "card": ("কার্ড", "Card"),
    "blue-book": ("ব্লু-বুক", "Blue Book"),
    "plate": ("প্লেট", "Plate"),
    "pdf": ("পিডিএফ", "PDF"),
}
# the pages of the portal that change a registration; each has its buttons on "/vehicles"
_VEHICLE_SERVICES: tuple[Words, ...] = (
    ("মালিকানা হস্তান্তর", "Transfer ownership"),
    ("মালিকের তথ্য পরিবর্তন", "Change owner details"),
    ("ব্যাটারি পরিবর্তন", "Change battery"),
    ("চালক পরিবর্তন", "Change driver"),
    ("ডুপ্লিকেট প্লেট", "Duplicate plate"),
    ("ডুপ্লিকেট ব্লু-বুক", "Duplicate Blue Book"),
    ("নিবন্ধন বাতিল", "Cancel registration"),
)
_MAKER_LICENCE: Words = ("প্রস্তুতকারক লাইসেন্স", "Manufacturer licence")


def _day(day: date | None) -> Words:
    if day is None:
        return ("", "")
    return format_gregorian_bn(day).removesuffix(" খ্রিস্টাব্দ"), f"{day.day} {day:%B %Y}"


def _line(label: Words, text: Words) -> dict[str, str]:
    return {**pair("label", label), "text_bn": text[0], "text_en": text[1]}


def _with(template: Words, value: Words) -> Words:
    return template[0].format(value[0]), template[1].format(value[1])


def _qr(token: Any) -> str:
    """The QR as a PNG (base64), or "" without a live token."""
    if token is None:
        return ""
    out = io.BytesIO()
    segno.make(qr.qr_url(token.token), error="m").save(
        out, kind="png", scale=8, border=4, dark="#000000", light="#ffffff"
    )
    return base64.b64encode(out.getvalue()).decode()


def _papers(*codes: str) -> list[dict[str, str]]:
    return [{"code": code, **pair("name", _PAPERS[code])} for code in codes]


def _renewal(label: Words, *, can_start: bool, application_id: Any) -> dict[str, Any] | None:
    """``target`` is the open renewal; empty: a tap starts one."""
    if application_id:
        return {**pair("label", _RENEWAL_OPEN), "target": f"/applications/{application_id}"}
    return {**pair("label", label), "target": ""} if can_start else None


def _vehicle(vehicle: Any) -> dict[str, Any]:
    shown = CitizenVehicleSerializer(vehicle).data
    reg = shown["registration"]
    model: Words = (shown["model_name"] or "", shown["model_name"] or "")
    chassis: Words = (vehicle.chassis_no, vehicle.chassis_no)
    card: dict[str, Any] = {
        "id": vehicle.pk,
        "kind": "VEHICLE",
        "number_bn": "",
        "number_en": "",
        **pair("subtitle", model),
        "note_bn": "",
        "note_en": "",
        "warning_bn": "",
        "warning_en": "",
        "documents": [],
        "renewal": None,
        "qr": "",
    }
    if reg is None:
        return {
            **card,
            "title_bn": vehicle.chassis_no,
            "title_en": vehicle.chassis_no,
            **pair("status", _NOT_REGISTERED),
            "colour": "grey",
            "lines": [],
        }
    fitness = reg["fitness"]
    lines = [
        _line(_REGISTRATION_NO, (reg["registration_no"], reg["registration_no"])),
        _line(_CHASSIS, chassis),
        _line(_VALID_UNTIL, _day(reg["valid_until"])),
    ]
    if fitness["state"] in _FITNESS_TEXT:
        text = _with(_FITNESS_TEXT[fitness["state"]], _day(fitness["valid_until"]))
        lines.append(_line(_FITNESS, text))
    registration = vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
    drivers = services.vehicle_drivers(registration)
    names: Words = (
        ", ".join(d["name_bn"] or d["name_en"] for d in drivers),
        ", ".join(d["name_en"] or d["name_bn"] for d in drivers),
    )
    lines.append(_line(_DRIVER, names if drivers else _NO_DRIVER))
    word_bn, word_en, colour = _VEHICLE_STATUS[reg["status_word"]]
    transfer = reg["transfer_request"]
    number = transfer["application_no"] if transfer else ""
    papers = {"card": "has_card", "blue-book": "has_blue_book", "plate": "has_plate"}
    return {
        **card,
        "title_bn": reg["plate_no_bn"],
        "title_en": reg["plate_no_en"],
        **pair("status", (word_bn, word_en)),
        "colour": colour,
        "lines": lines,
        **pair("note", _with(_TRANSFER_SENT, (number, number)) if transfer else ("", "")),
        **pair("warning", _MAY_NOT_OPERATE if fitness["state"] == "EXPIRED" else ("", "")),
        "documents": _papers(*(code for code, has in papers.items() if reg[has])),
        "renewal": _renewal(
            _RENEW_FITNESS,
            can_start=fitness["state"] in ("EXPIRING", "EXPIRED"),
            application_id=fitness["renewal_application_id"],
        ),
        "qr": _qr(fleet_documents.live_token(registration)),
    }


def _licence(licence: Licence, today: date) -> dict[str, Any]:
    holder = licensing_selectors.holder_label(licence)
    told = licence.status in (LicenceStatus.SUSPENDED, LicenceStatus.CANCELLED)
    reason = licence.status_reason if told else ""
    lines = [_line(_VALID_UNTIL, _day(licence.valid_until) if licence.valid_until else _FOLLOWS)]
    if reason:
        lines.append(_line(_REASON, (reason, reason)))
    offer = licence_apps.renewal_offer(licence, today)
    return {
        "id": licence.pk,
        "kind": "LICENCE",
        **pair("title", TITLES.get(licence.kind, (licence.kind, licence.kind))),
        "number_bn": licence.licence_no,
        "number_en": licence.licence_no,
        "subtitle_bn": holder["bn"],
        "subtitle_en": holder["en"],
        **pair("status", STATUS_WORDS[licence.status]),
        "colour": _LICENCE_COLOUR[LicenceStatus(licence.status)],
        "lines": lines,
        "note_bn": "",
        "note_en": "",
        "warning_bn": "",
        "warning_en": "",
        "documents": _papers("pdf"),
        "renewal": _renewal(
            _RENEW_LICENCE,
            can_start=offer["can_start"],
            application_id=offer["application_id"],
        ),
        "qr": _qr(qr_services.live_target_token("LICENCE", licence.pk)),
    }


def build(user: Any) -> dict[str, Any]:
    today = timezone.localdate()
    vehicles = [_vehicle(v) for v in selectors.my_vehicles(user)]
    licences = licensing_selectors.citizen_licences(user).order_by("-issued_at")
    registered = any(v["lines"] for v in vehicles)
    return {
        "cards": [*vehicles, *(_licence(row, today) for row in licences)],
        # each opens in the citizen portal
        "services": [
            *(
                {**pair("name", name), "target": "/vehicles"}
                for name in (_VEHICLE_SERVICES if registered else ())
            ),
            {**pair("name", _MAKER_LICENCE), "target": "/apply?kind=manufacturer"},
        ],
    }


def vehicle_paper(registration: Any, kind: str) -> File | None:
    """The owner's paper as it was last printed; what DSCC does not hand out online is refused by
    the caller (``CITIZEN_CAN_DOWNLOAD_…``)."""
    if kind == "blue-book":
        book = registration.blue_books.filter(superseded_by__isnull=True).first()
        return book.file if book else None
    if kind == "card":
        printed = fleet_selectors.owners_card(registration)
    else:
        printed = registration.document_prints.filter(doc_type="PLATE").first()
    return printed.file if printed else None


GATES = {"blue-book": "CITIZEN_CAN_DOWNLOAD_BLUEBOOK", "card": "CITIZEN_CAN_DOWNLOAD_CARD"}


def may_download(kind: str) -> bool:
    return kind not in GATES or bool(settings_store.get_value(GATES[kind]))
