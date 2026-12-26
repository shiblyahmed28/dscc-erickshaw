"""``GET /mobile/profile/<vehicle|person|licence>/<id>/`` (M1.3).

The officer app's one-screen view, made from the web's own profile data and scope checks:
warnings first, then ready-made sections with Bangla and English labels and values, so the app
draws every type the same way. Staff see NID and mobile in full (ADR-X01).

Who sees what is the web's rule: a vehicle through ``page.vehicles``, ``page.fitness`` or
``page.enforcement`` with that page's scope; whoever may file a case but cannot open the vehicle
(a police division, ADR-X37) gets the plate and the case button only; a person's owner part
through ``page.owners`` and driver part through ``page.drivers``; a licence as the licence page
and the case form allow.
"""

from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.core import pii
from apps.core.i18n import bn_digits
from apps.core.permissions import user_has_permission
from apps.enforcement import selectors as enforcement
from apps.enforcement.enums import CaseStatus, SubjectType
from apps.enforcement.models import EnfCase
from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.fleet import profiles as fleet_profiles
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration
from apps.licensing import selectors as licensing_selectors
from apps.licensing.documents import TITLES as LICENCE_TITLES
from apps.licensing.enums import LicenceKind, LicenceStatus
from apps.licensing.models import Licence
from apps.person.models import Person

from . import scan, tags

VEHICLE_PAGES = ("page.vehicles", "page.fitness", "page.enforcement")
PERMISSIONS = (
    *VEHICLE_PAGES,
    "page.owners",
    "page.drivers",
    "page.licences",
    "violation.record",
)
FILE_CASE = "violation.record"
RECENT_CASES = 5

CASE_STATUS_WORDS: dict[str, tuple[str, str]] = {
    CaseStatus.FILED: ("দায়ের করা", "Filed"),
    CaseStatus.SETTLED: ("নিষ্পত্তি", "Settled"),
    CaseStatus.FORWARDED_TO_COURT: ("আদালতে প্রেরিত", "Forwarded to court"),
    CaseStatus.WITHDRAWN: ("প্রত্যাহার", "Withdrawn"),
}
SHIFT_WORDS = {"DAY": ("দিন", "Day"), "NIGHT": ("রাত", "Night"), "BOTH": ("সবসময়", "Both")}

Pair = tuple[str, str]


def _today() -> date:
    return timezone.localdate()


def day(value: Any) -> Pair:
    """A date (or its ISO text) as both languages write it."""
    if not value:
        return ("", "")
    if isinstance(value, str):
        value = date.fromisoformat(value[:10])
    text = value.strftime("%d-%m-%Y")
    return (bn_digits(text), text)


def number(value: int) -> Pair:
    return (bn_digits(value), str(value))


def money(value: Decimal) -> Pair:
    text = f"{value:,.2f}".removesuffix(".00")
    return (f"৳ {bn_digits(text)}", f"Tk {text}")


def row(
    label_bn: str, label_en: str, value: Pair | str | None, link: dict[str, str] | None = None
) -> dict[str, Any] | None:
    """One line; None when there is nothing to say."""
    bn, en = value if isinstance(value, tuple) else (value or "", value or "")
    if not bn and not en:
        return None
    out: dict[str, Any] = {
        "label_bn": label_bn,
        "label_en": label_en,
        "value_bn": bn or en,
        "value_en": en or bn,
    }
    if link:
        out["link"] = link
    return out


def section(key: str, title_bn: str, title_en: str, rows: list[Any]) -> dict[str, Any] | None:
    kept = [r for r in rows if r]
    if not kept:
        return None
    return {"key": key, "title_bn": title_bn, "title_en": title_en, "rows": kept}


def alert(level: str, bn: str, en: str) -> dict[str, str]:
    return {"level": level, "text_bn": bn, "text_en": en}


def _document(
    kind: str,
    pk: Any,
    title: Pair,
    *,
    subtitle: Pair = ("", ""),
    status: dict[str, str] | None = None,
    photo: str | None = None,
    alerts: list[Any] | None = None,
    sections: list[Any] | None = None,
    file_case: bool = False,
    check_tags: bool = False,
) -> dict[str, Any]:
    return {
        "type": kind,
        "id": str(pk),
        "title_bn": title[0],
        "title_en": title[1],
        "subtitle_bn": subtitle[0],
        "subtitle_en": subtitle[1],
        "photo_file_id": photo,
        "status": status,
        "alerts": alerts or [],
        "sections": [s for s in (sections or []) if s],
        "actions": {"file_case": file_case, "check_tags": check_tags},
    }


def _person_link(user: Any, person_id: Any, *pages: str) -> dict[str, str] | None:
    if any(user_has_permission(user, p) for p in pages):
        return {"type": "person", "id": str(person_id)}
    return None


# --- vehicle ---


def _vehicle_cases(vehicle: Any) -> Any:
    return EnfCase.objects.filter(
        Q(subject_type=SubjectType.VEHICLE, subject_id=vehicle.pk)
        | Q(registration__vehicle=vehicle)
    ).distinct()


def _unpaid(cases: Any) -> int:
    return int(
        cases.filter(
            status=CaseStatus.FILED, fine_invoice__status__in=OPEN_INVOICE_STATUSES
        ).count()
    )


def _unpaid_alert(count: int) -> dict[str, str]:
    return alert("red", f"অপরিশোধিত জরিমানা {bn_digits(count)}টি", f"Unpaid fines: {count}")


def _case_rows(user: Any, cases: Any) -> list[Any]:
    """The latest cases this officer may read, as the web's case list would show them."""
    rows = []
    readable_ids = enforcement.readable_cases(user).values("pk")
    for case in cases.filter(pk__in=readable_ids).order_by("-filed_at")[:RECENT_CASES]:
        words = CASE_STATUS_WORDS.get(case.status, (case.status, case.status))
        rows.append(row(case.case_no, case.case_no, words))
    return rows


def _garage_licence(garage_id: Any) -> Licence | None:
    return (
        Licence.objects.filter(kind=LicenceKind.GARAGE, subject_id=garage_id)
        .order_by("-issued_at")
        .first()
    )


def _owner_section(user: Any, owner: dict[str, Any] | None) -> dict[str, Any] | None:
    if owner is None:
        return section("owner", "মালিক", "Owner", [row("মালিক", "Owner", ("নেই", "None"))])
    link = _person_link(user, owner["person_id"], "page.owners", "page.drivers")
    return section(
        "owner",
        "মালিক",
        "Owner",
        [
            row("নাম", "Name", (owner["name_bn"], owner["name_en"]), link),
            row("এনআইডি", "NID", owner["nid"]),
            row("মোবাইল", "Mobile", owner["mobile"]),
            row("ঠিকানা", "Address", owner["present_address"]),
            row("মালিকানাধীন গাড়ি", "Vehicles owned", number(owner["vehicle_count"])),
        ],
    )


def _driving_licence(person_id: Any) -> Licence | None:
    return (
        Licence.objects.filter(holder_person_id=person_id, kind=LicenceKind.DRIVING)
        .order_by("-issued_at")
        .first()
    )


def _licence_number_row(user: Any, licence: Licence | None) -> dict[str, Any] | None:
    if licence is None:
        return row("ড্রাইভিং লাইসেন্স", "Driving licence", ("নেই", "None"))
    readable = licensing_selectors.readable_licences(user).filter(pk=licence.pk).exists()
    return row(
        "ড্রাইভিং লাইসেন্স",
        "Driving licence",
        licence.licence_no,
        {"type": "licence", "id": str(licence.pk)} if readable else None,
    )


def _driver_section(user: Any, drivers: list[dict[str, Any]]) -> dict[str, Any] | None:
    rows: list[Any] = []
    for d in drivers:
        link = _person_link(user, d["person_id"], "page.drivers", "page.owners")
        shift = SHIFT_WORDS.get(str(d["shift"]), (str(d["shift"]), str(d["shift"])))
        rows += [
            row("নাম", "Name", (d["name_bn"], d["name_en"]), link),
            row("পালা", "Shift", shift),
            row("মোবাইল", "Mobile", d["mobile"]),
            row("এনআইডি", "NID", d["nid"]),
            _licence_number_row(user, _driving_licence(d["person_id"])),
        ]
    if not drivers:
        rows = [row("চালক", "Driver", ("চালক নেই", "No driver"))]
    return section("driver", "চালক", "Driver", rows)


def vehicle(user: Any, pk: str) -> dict[str, Any]:
    found = fleet_selectors.vehicle_queryset().filter(pk=pk).first()
    if found is None:
        raise Http404
    files_cases = user_has_permission(user, FILE_CASE)
    if not fleet_selectors.may_open_profile(user, found.pk):
        registration = Registration.objects.filter(vehicle=found).order_by("-created_at").first()
        if not files_cases or registration is None:
            raise Http404
        # only the cases they may read anyway: their own filings, not the vehicle's file
        mine = _vehicle_cases(found).filter(pk__in=enforcement.readable_cases(user).values("pk"))
        count = _unpaid(mine)
        return _document(
            "vehicle",
            found.pk,
            (registration.plate_no_bn, registration.plate_no_en),
            alerts=[_unpaid_alert(count)] if count else [],
            sections=[section("cases", "মামলা", "Cases", _case_rows(user, mine))],
            file_case=True,
        )

    data = fleet_profiles.vehicle_profile(found, user)
    today = _today()
    reg, fitness, dues = data.get("registration"), data.get("fitness"), data.get("dues")
    owner, garage = data["owner"], data["garage"]
    cases = _vehicle_cases(found)
    unpaid = _unpaid(cases)
    garage_licence = _garage_licence(garage["id"]) if garage else None
    master = found.chassis_master
    arrears = Decimal(dues["arrears"]) if dues else Decimal(0)

    alerts: list[Any] = []
    status = None
    title: Pair = (found.chassis_no, found.chassis_no)
    subtitle: Pair = ("", "")
    if reg:
        title = (reg["plate_no_bn"], reg["plate_no_en"])
        subtitle = (reg["registration_no"], reg["registration_no"])
        expired = reg["status"] == "EXPIRED" or date.fromisoformat(reg["valid_until"]) < today
        status = scan.status(reg["status"], scan.REGISTRATION_STATUS_WORDS)
        if reg["status"] == "SUSPENDED":
            alerts.append(alert("red", "নিবন্ধন স্থগিত", "The registration is suspended"))
        if reg["status"] == "CANCELLED":
            alerts.append(alert("red", "নিবন্ধন বাতিল", "The registration is cancelled"))
        if expired:
            alerts.append(alert("red", "নিবন্ধনের মেয়াদ শেষ", "The registration has expired"))
        if (
            fitness is None
            or fitness["status"] != "VALID"
            or (fitness["valid_until"] and date.fromisoformat(fitness["valid_until"]) < today)
        ):
            alerts.append(alert("red", "বৈধ ফিটনেস সনদ নেই", "No valid fitness certificate"))
    else:
        alerts.append(alert("red", "গাড়িটি নিবন্ধিত নয়", "The vehicle is not registered"))
    if unpaid:
        alerts.append(_unpaid_alert(unpaid))
    if arrears > 0:
        bn, en = money(arrears)
        alerts.append(alert("amber", f"বকেয়া ফি {bn}", f"Fees due: {en}"))
    if garage_licence and not licensing_selectors.is_valid(garage_licence, today):
        alerts.append(alert("amber", "গ্যারেজের লাইসেন্স বৈধ নেই", "The garage licence is not valid"))
    if master is not None and master.frozen_at is not None:
        alerts.append(alert("red", "চেসিস স্থগিত রাখা হয়েছে", "The chassis is frozen"))

    detail = data["vehicle"]
    zone = detail["op_zone"]
    garage_rows: list[Any] = []
    if garage:
        readable = (
            garage_licence is not None
            and licensing_selectors.readable_licences(user).filter(pk=garage_licence.pk).exists()
        )
        garage_rows = [
            row("নাম", "Name", (garage["name_bn"], garage["name_en"])),
            row("গ্যারেজ নম্বর", "Garage number", garage["garage_no"]),
            row("ওয়ার্ড", "Ward", number(garage["ward_number"])),
            row(
                "লাইসেন্স",
                "Licence",
                garage_licence.licence_no if garage_licence else ("নেই", "None"),
                {"type": "licence", "id": str(garage_licence.pk)}
                if readable and garage_licence
                else None,
            ),
            row(
                "লাইসেন্সের মেয়াদ",
                "Licence valid until",
                day(garage_licence.valid_until) if garage_licence else None,
            ),
        ]
    case_rows: list[Any] = [
        row("মোট মামলা", "Cases", number(data["violation_count"])),
        row("অপরিশোধিত জরিমানা", "Unpaid fines", number(unpaid)),
        row("দুর্ঘটনা", "Accidents", number(data["accident_count"])),
    ]
    case_rows += _case_rows(user, cases)

    sections = [
        section(
            "registration",
            "নিবন্ধন",
            "Registration",
            [
                row("নিবন্ধন নম্বর", "Registration number", reg["registration_no"]),
                row("মেয়াদ", "Valid until", day(reg["valid_until"])),
                row("অঞ্চল", "Zone", (zone["name_bn"], zone["name_en"]) if zone else None),
            ]
            if reg
            else [],
        ),
        section(
            "vehicle",
            "যানবাহন",
            "Vehicle",
            [
                row("চেসিস নম্বর", "Chassis number", detail["chassis_no"]),
                row("মোটর নম্বর", "Motor number", detail["motor_no"]),
                row("মডেল", "Model", detail["model_name"]),
                row("প্রস্তুতকারক", "Manufacturer", detail["manufacturer_name_text"]),
                row("আসন", "Seats", number(detail["passenger_capacity"])),
                row("রং", "Colour", detail["body_colour"]),
            ],
        ),
        _owner_section(user, owner),
        _driver_section(user, data["drivers"]),
        section("garage", "গ্যারেজ", "Garage", garage_rows),
        section(
            "fitness",
            "ফিটনেস",
            "Fitness",
            [
                row("সনদ নম্বর", "Certificate", fitness["cert_no"]),
                row("মেয়াদ", "Valid until", day(fitness["valid_until"])),
            ]
            if fitness
            else [row("সনদ", "Certificate", ("নেই", "None"))],
        ),
        section(
            "dues",
            "বকেয়া",
            "Dues",
            [row("বকেয়া ফি", "Fees due", money(arrears))] if dues else [],
        ),
        section("cases", "মামলা", "Cases", case_rows),
    ]
    photo = next((p["file"] for p in data["photos"]), None)
    return _document(
        "vehicle",
        found.pk,
        title,
        subtitle=subtitle,
        status=status,
        photo=photo,
        alerts=alerts,
        sections=sections,
        file_case=files_cases and reg is not None,
        check_tags=tags.may_check(user, found),
    )


# --- person ---


def person(user: Any, pk: str) -> dict[str, Any]:
    found = Person.objects.select_related("owner_profile", "driver_profile").filter(pk=pk).first()
    owner = (
        getattr(found, "owner_profile", None) if user_has_permission(user, "page.owners") else None
    )
    driver = (
        getattr(found, "driver_profile", None)
        if user_has_permission(user, "page.drivers")
        else None
    )
    if found is None or (owner is None and driver is None):
        raise Http404
    today = _today()
    block = fleet_profiles.person_block(user, found, today)
    alerts: list[Any] = []
    sections: list[Any] = [
        section(
            "person",
            "ব্যক্তিগত তথ্য",
            "Personal details",
            [
                row("এনআইডি", "NID", pii.plain_nid(found)),
                row("মোবাইল", "Mobile", found.mobile),
                row("জন্ম তারিখ", "Date of birth", day(found.date_of_birth)),
                row("বর্তমান ঠিকানা", "Present address", found.present_address),
                row("স্থায়ী ঠিকানা", "Permanent address", found.permanent_address),
            ],
        )
    ]
    if owner is not None:
        if owner.over_limit_flag:
            alerts.append(
                alert("red", "এনআইডি-সীমার বেশি গাড়ি", "More vehicles than one NID may have")
            )
        rows: list[Any] = [row("মালিক নম্বর", "Owner number", owner.owner_no)]
        for v in fleet_selectors.owner_vehicles(found, user).order_by("chassis_no"):
            reg = Registration.objects.filter(vehicle=v).order_by("-created_at").first()
            plate = (reg.plate_no_bn, reg.plate_no_en) if reg else (v.chassis_no, v.chassis_no)
            rows.append(row("গাড়ি", "Vehicle", plate, {"type": "vehicle", "id": str(v.pk)}))
        sections.append(section("owner", "মালিক হিসেবে", "As owner", rows))
    if driver is not None:
        if driver.card_status != "ACTIVE":
            alerts.append(alert("amber", "চালক কার্ড সচল নেই", "The driver card is not active"))
        licence = _driving_licence(found.pk)
        if licence is not None and not licensing_selectors.is_valid(licence, today):
            alerts.append(alert("red", "ড্রাইভিং লাইসেন্স বৈধ নেই", "The driving licence is not valid"))
        rows = [
            row("চালক নম্বর", "Driver number", driver.driver_no),
            _licence_number_row(user, licence),
        ]
        for v in fleet_selectors.driver_vehicles(found, user).order_by("chassis_no"):
            reg = Registration.objects.filter(vehicle=v).order_by("-created_at").first()
            plate = (reg.plate_no_bn, reg.plate_no_en) if reg else (v.chassis_no, v.chassis_no)
            rows.append(row("চালান", "Drives", plate, {"type": "vehicle", "id": str(v.pk)}))
        sections.append(section("driver", "চালক হিসেবে", "As driver", rows))
    billed = EnfCase.objects.filter(owner_person=found)
    if count := _unpaid(billed):
        alerts.append(_unpaid_alert(count))
    sections.append(section("cases", "মামলা", "Cases", _case_rows(user, billed)))
    number_pair = block["owner_no"] if owner else block["driver_no"]
    return _document(
        "person",
        found.pk,
        (found.name_bn, found.name_en or found.name_bn),
        subtitle=(number_pair or "", number_pair or ""),
        photo=block["photo_file"],
        alerts=alerts,
        sections=sections,
        file_case=user_has_permission(user, FILE_CASE),
    )


# --- licence ---


def licence(user: Any, pk: str) -> dict[str, Any]:
    if not any(user_has_permission(user, p) for p in ("page.licences", FILE_CASE)):
        raise PermissionDenied
    found = licensing_selectors.readable_licences(user).filter(pk=pk).first()
    if found is None:
        raise Http404
    today = _today()
    kind = LICENCE_TITLES.get(found.kind, (found.kind, found.kind))
    holder = licensing_selectors.holder_label(found)
    subject = licensing_selectors.subject_label(found)
    status = scan.licence_status(found.status)
    alerts: list[Any] = []
    if not licensing_selectors.is_valid(found, today):
        lapsed = found.status == LicenceStatus.ACTIVE
        words = ("মেয়াদোত্তীর্ণ", "Expired") if lapsed else (status["label_bn"], status["label_en"])
        alerts.append(alert("red", f"লাইসেন্স বৈধ নেই: {words[0]}", f"Not valid: {words[1]}"))
    holder_link = (
        _person_link(user, found.holder_person_id, "page.owners", "page.drivers")
        if found.holder_person_id
        else None
    )
    sections = [
        section(
            "licence",
            "লাইসেন্স",
            "Licence",
            [
                row("লাইসেন্স নম্বর", "Licence number", found.licence_no),
                row("ধরন", "Kind", kind),
                row("ধারক", "Holder", (holder["bn"], holder["en"]), holder_link),
                row("বিষয়", "For", (subject["bn"], subject["en"])),
                row("ইস্যুর তারিখ", "Issued on", day(timezone.localtime(found.issued_at).date())),
                row("মেয়াদ", "Valid until", day(found.valid_until)),
                row("ওয়ার্ড", "Ward", number(found.ward.number) if found.ward else None),
            ],
        )
    ]
    filed = EnfCase.objects.filter(subject_type=SubjectType.DRIVING_LICENCE, subject_id=found.pk)
    if count := _unpaid(filed):
        alerts.append(_unpaid_alert(count))
    sections.append(section("cases", "মামলা", "Cases", _case_rows(user, filed)))
    return _document(
        "licence",
        found.pk,
        (found.licence_no, found.licence_no),
        subtitle=kind,
        status=status,
        alerts=alerts,
        sections=sections,
        file_case=found.kind == LicenceKind.DRIVING and user_has_permission(user, FILE_CASE),
    )


BUILDERS = {"vehicle": vehicle, "person": person, "licence": licence}
