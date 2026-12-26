# ruff: noqa: E501
"""Data intents for a signed-in citizen (X10.5). Each one reads only the citizen's **own**
records through the same selectors the portal pages use, and answers a neutral sentence when there
is nothing (never whether somebody else's record exists, hard rule 19)."""

import re
from datetime import date
from decimal import Decimal
from typing import Any

from django.utils import timezone, translation

from apps.core import city
from apps.core.i18n import bn_digits
from apps.reports.values import word

from .reply import Reply

# not the tail of a longer number: DSCC-ER-2026-000001 is a registration, not an application
APP_NO = re.compile(r"(?<![A-Z0-9-])([A-Z]{2,6}-\d{4}-\d{6})\b")


def _t(lang: str, bn: str, en: str) -> str:
    return bn if lang == "bn" else en


def _d(value: Any, lang: str) -> str:
    text = value.strftime("%d/%m/%Y") if isinstance(value, date) else str(value)
    return bn_digits(text) if lang == "bn" else text


def _n(value: Any, lang: str) -> str:
    return bn_digits(value) if lang == "bn" else str(value)


def _money(value: Any, lang: str) -> str:
    text = f"{Decimal(str(value)):,.2f}".removesuffix(".00")
    return bn_digits(text) if lang == "bn" else text


def find_application_no(message: str) -> str | None:
    """An application number typed in the message (``APP-2026-000123``, also with Bangla digits)."""
    from .normalise import to_ascii_digits

    found = APP_NO.search(to_ascii_digits(message).upper())
    return found.group(1) if found else None


def next_steps(user: Any, lang: str, message: str) -> Reply:
    from apps.citizen import selectors

    rows = selectors.needs_action(user)
    if not rows:
        return Reply(
            _t(
                lang,
                "এখন আপনার জন্য কোনো করণীয় নেই। আবেদনগুলো দপ্তরের বা অন্য কারও অপেক্ষায় থাকতে পারে; অবস্থা দেখতে আবেদন পাতা খুলুন।",
                "Nothing is waiting for you right now. Your applications may be waiting for the office or someone else; open Applications to see where each one is.",
            ),
            links=[{"label": _t(lang, "আমার আবেদনসমূহ", "My applications"), "path": "/applications"}],
        )
    lines: list[str] = []
    links: list[dict[str, str]] = []
    for app, step in rows[:3]:
        title = step["title_bn" if lang == "bn" else "title_en"]
        text = step["text_bn" if lang == "bn" else "text_en"]
        extra = ""
        if step.get("amount"):
            extra = _t(
                lang,
                f" (৳ {_money(step['amount'], lang)})",
                f" (Tk {_money(step['amount'], lang)})",
            )
        lines.append(f"{app.application_no}: {title}{extra}{_t(lang, '। ', '. ')}{text}")
        button = step.get("button")
        if button:
            links.append(
                {
                    "label": button["label_bn" if lang == "bn" else "label_en"],
                    "path": button["target"],
                }
            )
    head = _t(
        lang,
        f"আপনার জন্য {_n(len(rows), lang)}টি আবেদনে করণীয় আছে:",
        f"{len(rows)} application{'s' if len(rows) != 1 else ''} wait for you:",
    )
    return Reply("\n".join([head, *lines]), links=links)


def status(user: Any, lang: str, message: str) -> Reply:
    from apps.citizen import selectors
    from apps.citizen.next_actions import next_action

    number = find_application_no(message)
    none = Reply(
        _t(
            lang,
            "এই নম্বরে আপনার কোনো আবেদন পাওয়া গেল না। নম্বরটি আবার দেখুন, অথবা আবেদন পাতায় আপনার সব আবেদন দেখুন।",
            "I could not find an application of yours with that number. Check the number, or open Applications to see all of yours.",
        ),
        links=[{"label": _t(lang, "আমার আবেদনসমূহ", "My applications"), "path": "/applications"}],
    )
    if number is None:
        return Reply(
            _t(
                lang,
                "আবেদন নম্বরটি লিখুন (যেমন APP-২০২৬-০০০১২৩), অথবা আবেদন পাতায় সব আবেদনের অবস্থা দেখুন।",
                "Type the application number (for example APP-2026-000123), or open Applications to see the status of all of them.",
            ),
            links=[{"label": _t(lang, "আমার আবেদনসমূহ", "My applications"), "path": "/applications"}],
        )
    app = selectors.my_appealable_applications(user).filter(application_no=number).first()
    if app is None:  # not theirs and not found look the same
        return none
    step = next_action(app, user)
    text = _t(
        lang,
        f"{app.application_no}: {step['title_bn']}। {step['text_bn']}",
        f"{app.application_no}: {step['title_en']}. {step['text_en']}",
    )
    links = (
        [{"label": _t(lang, "আবেদন খুলুন", "Open the application"), "path": step["button"]["target"]}]
        if step.get("button")
        else []
    )
    return Reply(text, links=links)


def dues(user: Any, lang: str, message: str) -> Reply:
    from apps.finance import selectors as finance

    own = finance.own_invoices(user)
    summary = finance.due_summary(own)
    links = [{"label": _t(lang, "আমার বকেয়া", "My dues"), "path": "/dues"}]
    if summary["open_count"] == 0:
        return Reply(_t(lang, "আপনার কোনো বকেয়া নেই।", "You owe nothing right now."), links=links)
    text = _t(
        lang,
        f"আপনার {_n(summary['open_count'], lang)}টি অপরিশোধিত ইনভয়েস আছে, মোট ৳ {_money(summary['open_total'], lang)}।",
        f"You have {summary['open_count']} unpaid invoice{'s' if summary['open_count'] != 1 else ''}, Tk {_money(summary['open_total'], lang)} in all.",
    )
    if summary["overdue_count"]:
        text += _t(
            lang,
            f" এর মধ্যে {_n(summary['overdue_count'], lang)}টির সময় পেরিয়ে গেছে (৳ {_money(summary['overdue_total'], lang)})।",
            f" {summary['overdue_count']} of them are overdue (Tk {_money(summary['overdue_total'], lang)}).",
        )
    return Reply(text, links=links)


def cases(user: Any, lang: str, message: str) -> Reply:
    from apps.enforcement import selectors as enf

    rows = list(enf.citizen_cases(getattr(user, "person_id", None))[:5])
    links = [{"label": _t(lang, "আমার মামলা ও জরিমানা", "My cases and fines"), "path": "/cases"}]
    if not rows:
        return Reply(
            _t(
                lang,
                "আপনার নামে বা আপনার গাড়ির বিরুদ্ধে কোনো মামলা নেই।",
                "There is no case on you or your vehicle.",
            ),
            links=links,
        )
    lines = []
    for row in rows:
        title = row.offence_type.title_bn if lang == "bn" else row.offence_type.title_en
        lines.append(f"{row.case_no}: {title} ({word(row.status, lang, row.get_status_display())})")
    head = _t(lang, "আপনার মামলাগুলো:", "Your cases:")
    return Reply("\n".join([head, *lines]), links=links)


def expiry(user: Any, lang: str, message: str) -> Reply:
    from apps.citizen import selectors
    from apps.compliance.models import FitnessCertificate
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration
    from apps.licensing import selectors as licensing

    today = timezone.localdate()
    lines: list[tuple[Any, str]] = []  # (valid_until, label); the queries leave out an empty date
    vehicles = selectors.my_vehicles(user)
    for reg in Registration.objects.filter(
        vehicle__in=vehicles, status__in=LIVE_REGISTRATION_STATUSES
    ):
        lines.append(
            (
                reg.valid_until,
                _t(lang, f"নিবন্ধন {reg.plate_no_bn}", f"Registration {reg.plate_no_en}"),
            )
        )
    for cert in FitnessCertificate.objects.filter(
        vehicle__in=vehicles, status="VALID", valid_until__isnull=False
    ).select_related("vehicle"):
        # an owner of two vehicles must see whose certificate it is (B-135)
        chassis = cert.vehicle.chassis_no
        what = _t(lang, f"ফিটনেস সনদ, চেসিস {chassis}", f"Fitness certificate, chassis {chassis}")
        lines.append((cert.valid_until, what))
    for lic in licensing.citizen_licences(user).filter(status="ACTIVE", valid_until__isnull=False):
        lines.append(
            (lic.valid_until, f"{word(lic.kind, lang, lic.get_kind_display())} {lic.licence_no}")
        )
    links = [
        {"label": _t(lang, "আমার যানবাহন", "My vehicles"), "path": "/vehicles"},
        {"label": _t(lang, "আমার লাইসেন্সসমূহ", "My licences"), "path": "/licences"},
    ]
    if not lines:
        return Reply(
            _t(
                lang,
                "মেয়াদ দেখানোর মতো কোনো চালু নিবন্ধন, সনদ বা লাইসেন্স পাওয়া গেল না।",
                "I found no current registration, certificate or licence to show an expiry for.",
            ),
            links=links,
        )
    lines.sort(key=lambda r: r[0])
    out = []
    for when, what in lines[:8]:
        left = (when - today).days
        note = (
            _t(lang, "মেয়াদ শেষ", "expired")
            if left < 0
            else _t(lang, f"{_n(left, lang)} দিন বাকি", f"{left} days left")
        )
        out.append(f"{what}: {_d(when, lang)} ({note})")
    return Reply(
        "\n".join(
            [
                _t(lang, "মেয়াদের তারিখ, আগে শেষ হওয়াগুলো আগে:", "Expiry dates, the earliest first:"),
                *out,
            ]
        ),
        links=links,
    )


def vehicles(user: Any, lang: str, message: str) -> Reply:
    from apps.citizen import selectors
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration
    from apps.licensing import selectors as licensing

    mine = list(selectors.my_vehicles(user)[:8])
    plates = {
        r.vehicle_id: r
        for r in Registration.objects.filter(
            vehicle__in=mine, status__in=LIVE_REGISTRATION_STATUSES
        )
    }
    lines: list[str] = []
    with translation.override(lang):
        for v in mine:
            reg = plates.get(v.pk)
            name = (reg.plate_no_bn if lang == "bn" else reg.plate_no_en) if reg else v.chassis_no
            lines.append(
                _t(lang, f"গাড়ি {name}", f"Vehicle {name}")
                + f": {word(v.status, lang, v.get_status_display())}"
            )
        for lic in licensing.citizen_licences(user)[:8]:
            lines.append(
                f"{word(lic.kind, lang, lic.get_kind_display())} {lic.licence_no}: {word(lic.status, lang, lic.get_status_display())}"
            )
    links = [
        {"label": _t(lang, "আমার যানবাহন", "My vehicles"), "path": "/vehicles"},
        {"label": _t(lang, "আমার লাইসেন্সসমূহ", "My licences"), "path": "/licences"},
    ]
    if not lines:
        return Reply(
            _t(
                lang,
                "আপনার নামে কোনো গাড়ি বা লাইসেন্স পাওয়া গেল না।",
                "I found no vehicle or licence in your name.",
            ),
            links=links,
        )
    return Reply(
        "\n".join([_t(lang, "আপনার গাড়ি ও লাইসেন্স:", "Your vehicles and licences:"), *lines]),
        links=links,
    )


def appointment(user: Any, lang: str, message: str) -> Reply:
    """The signed-in citizen's coming appointments: licence exams and visits, and the police
    fitness inspection."""
    from apps.citizen import selectors
    from apps.licensing.enums import AppointmentStatus
    from apps.licensing.models import Appointment
    from apps.police.enums import OPEN_STATUSES, BookingStatus
    from apps.police.models import InspectionBooking

    today = timezone.localdate()
    own = selectors.my_appealable_applications(user)
    rows: list[tuple[Any, str]] = []
    links: list[dict[str, str]] = []
    with translation.override(lang):
        for a in Appointment.objects.filter(
            application__in=own, status=AppointmentStatus.SCHEDULED, date__gte=today
        ).select_related("application", "place"):
            place = (
                (a.place.name_bn if lang == "bn" else a.place.name_en) if a.place else a.location
            )
            at = f" {_n(a.start_time.strftime('%H:%M'), lang)}" if a.start_time else ""
            rows.append(
                (
                    a.date,
                    f"{a.application.application_no}: {word(a.purpose, lang, a.get_purpose_display())}, "
                    f"{_d(a.date, lang)}{at}, {place}".rstrip(", "),
                )
            )
    for b in InspectionBooking.objects.filter(
        application__in=own, status__in=OPEN_STATUSES
    ).select_related("application", "place"):
        number = b.application.application_no
        if b.status != BookingStatus.CONFIRMED or b.scheduled_on is None:
            rows.append(
                (
                    today,
                    _t(
                        lang,
                        f"{number}: ফিটনেস পরিদর্শনের সময় এখনও পুলিশ নিশ্চিত করেনি।",
                        f"{number}: the police have not yet confirmed the inspection time.",
                    ),
                )
            )
        elif b.scheduled_on >= today:
            place = (b.place.name_bn if lang == "bn" else b.place.name_en) if b.place else ""
            at = f" {_n(b.start_time.strftime('%H:%M'), lang)}" if b.start_time else ""
            rows.append(
                (
                    b.scheduled_on,
                    _t(lang, f"{number}: ফিটনেস পরিদর্শন", f"{number}: fitness inspection")
                    + f", {_d(b.scheduled_on, lang)}{at}, {place}".rstrip(", "),
                )
            )
    links.append({"label": _t(lang, "আমার আবেদনসমূহ", "My applications"), "path": "/applications"})
    if not rows:
        return Reply(
            _t(lang, "আপনার সামনে কোনো অ্যাপয়েন্টমেন্ট নেই।", "You have no coming appointment."),
            links=links,
        )
    rows.sort(key=lambda r: r[0])
    head = _t(lang, "আপনার অ্যাপয়েন্টমেন্ট:", "Your appointments:")
    return Reply("\n".join([head, *[text for _, text in rows[:6]]]), links=links)


def office(user: Any, lang: str, message: str) -> Reply:
    from apps.citizen import selectors
    from apps.iam.models import Office

    zone_ids = list(selectors.my_vehicles(user).values_list("op_zone_id", flat=True).distinct())
    offices = (
        list(
            Office.objects.filter(
                is_active=True, op_zone_id__in=[z for z in zone_ids if z]
            ).order_by("code")[:3]
        )
        if zone_ids
        else []
    )
    c = city.get_city()
    lines = [
        f"{o.name_bn if lang == 'bn' else o.name_en}: {(o.address_bn if lang == 'bn' else o.address_en) or ''} {o.phone}".strip()
        for o in offices
    ]
    head_office = _t(lang, f"প্রধান কার্যালয়: {c.address_bn}", f"Head office: {c.address_en}")
    parts: list[str] = []
    if lines:
        parts += [_t(lang, "আপনার জোনের অফিস:", "Your zone's offices:"), *lines]
    parts.append(head_office)
    if c.hotline:
        parts.append(_t(lang, f"হটলাইন: {bn_digits(c.hotline)}", f"Hotline: {c.hotline}"))
    text = "\n".join(parts)
    return Reply(text)


HANDLERS = {
    "citizen.next_steps": next_steps,
    "citizen.status": status,
    "citizen.dues": dues,
    "citizen.cases": cases,
    "citizen.expiry": expiry,
    "citizen.office": office,
    "citizen.vehicles": vehicles,
    "citizen.appointment": appointment,
}
