# ruff: noqa: E501
"""X14: what an officer may look up through the assistant. Each lookup asks the same permission
and reads through the same selectors as the portal page that shows the record, so the assistant
gives exactly the officer's portal access; the data is in full (ADR-X01). Every lookup writes an
audit row with the kind of query and the record's id, never the text that was typed."""

import re
import unicodedata
from collections.abc import Callable
from typing import Any

from django.db.models import Q
from django.utils import timezone, translation

from apps.core import audit, pii
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits
from apps.iam.selectors import effective_access
from apps.reports.values import word

from .identifiers import CODE, MOBILE, NID, Identifier, compact
from .normalise import to_ascii_digits
from .reply import Reply

PERSON_PAGES = ("page.owners", "page.drivers")
APPLICATION_PREFIX = "APP-"
CASE_PREFIX = "CASE-"
LIMIT = 5
AUDIT_ENTITY = "assistant.lookup"


def _t(lang: str, bn: str, en: str) -> str:
    return bn if lang == "bn" else en


def _n(value: Any, lang: str) -> str:
    return bn_digits(value) if lang == "bn" else str(value)


def _d(value: Any, lang: str) -> str:
    return _n(value.strftime("%d/%m/%Y"), lang) if value else "—"


def _name(obj: Any, lang: str) -> str:
    return (obj.name_bn if lang == "bn" else obj.name_en) or obj.name_bn or obj.name_en or ""


def _holds(user: Any, *codes: str) -> bool:
    access = effective_access(user)
    return any(access.has(code) for code in codes)


def record(user: Any, query: str, kind: str, ids: list[Any], result: str = "found") -> None:
    """One audit row per record shown (one with ``-`` when nothing was shown)."""
    for entity_id in ids or ["-"]:
        audit.record(
            actor=user,
            action=AuditAction.VIEW_SENSITIVE,
            entity=AUDIT_ENTITY,
            entity_id=str(entity_id),
            after={"query": query, "record": kind, "result": result},
        )


def _named(reply: Reply, kind: str) -> Reply:
    """The intent says which kind of record was asked for (for the anonymised log)."""
    reply.intent = f"task:officer.find_{kind}" if kind != "record" else "task:officer.lookup"
    return reply


def denied(user: Any, lang: str, query: str, kind: str) -> Reply:
    record(user, query, kind, [], "denied")
    text = _t(
        lang, "এই তথ্য দেখার অনুমতি আপনার নেই।", "You do not have permission to see this information."
    )
    return _named(Reply(text), kind)


def not_found(user: Any, lang: str, query: str, kind: str, text: Reply | None = None) -> Reply:
    record(user, query, kind, [], "none")
    reply = text or Reply(
        _t(
            lang,
            "আপনি যা দেখতে পারেন তার মধ্যে এই তথ্যের কোনো রেকর্ড পাওয়া গেল না।",
            "I found no record for that among what you may see.",
        )
    )
    return _named(reply, kind)


def _no_permission_line(label_bn: str, label_en: str, lang: str) -> str:
    return _t(
        lang,
        f"{label_bn}: দেখার অনুমতি আপনার নেই",
        f"{label_en}: you do not have permission to see this",
    )


# ------------------------------------------------------------------------------ persons


def _person_link(user: Any, person: Any) -> str | None:
    owner = getattr(person, "owner_profile", None)
    driver = getattr(person, "driver_profile", None)
    if owner and _holds(user, "page.owners"):
        return f"/owners/{person.pk}"
    if driver and _holds(user, "page.drivers"):
        return f"/drivers/{person.pk}"
    return f"/persons/{person.pk}" if _holds(user, *PERSON_PAGES) else None


def _plates(vehicle_ids: list[Any]) -> dict[Any, Any]:
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration

    return {
        r.vehicle_id: r
        for r in Registration.objects.filter(
            vehicle_id__in=vehicle_ids, status__in=LIVE_REGISTRATION_STATUSES
        )
    }


def _plate(vehicle: Any, reg: Any, lang: str) -> str:
    if reg is None:
        return vehicle.chassis_no
    return reg.plate_no_bn if lang == "bn" else reg.plate_no_en


def _person_vehicles(user: Any, lang: str, person: Any) -> list[str]:
    """As the owner's and the driver's pages show them: only vehicles in the officer's scope,
    the rest counted."""
    from apps.fleet import selectors as fleet
    from apps.fleet.models import DriverAssignment, VehicleOwnership

    owner = getattr(person, "owner_profile", None)
    driver = getattr(person, "driver_profile", None)
    today = timezone.localdate()
    lines: list[str] = []
    for profile, page, label, visible, all_ids in (
        (
            owner,
            "page.owners",
            ("মালিকানার গাড়ি", "Vehicles owned"),
            fleet.owner_vehicles,
            VehicleOwnership.objects.filter(person=person, period__upper_inf=True).values_list(
                "vehicle_id", flat=True
            ),
        ),
        (
            driver,
            "page.drivers",
            ("চালিত গাড়ি", "Vehicles driven"),
            fleet.driver_vehicles,
            DriverAssignment.objects.filter(
                driver_person=person, period__contains=today
            ).values_list("vehicle_id", flat=True),
        ),
    ):
        if profile is None:
            continue
        if not _holds(user, page):
            lines.append(_no_permission_line(*label, lang))
            continue
        rows = list(visible(person, user))
        regs = _plates([v.pk for v in rows])
        hidden = max(len(set(all_ids)) - len(rows), 0)
        names = ", ".join(_plate(v, regs.get(v.pk), lang) for v in rows[:LIMIT]) or "—"
        text = f"{_t(lang, *label)} ({_n(len(rows), lang)}): {names}"
        if hidden:
            text += _t(
                lang,
                f"; আপনার অধিক্ষেত্রের বাইরে {_n(hidden, lang)}টি",
                f"; {hidden} outside your area",
            )
        lines.append(text)
    return lines


def _person_licences(user: Any, lang: str, person: Any) -> list[str]:
    from apps.fleet import profiles
    from apps.licensing import selectors as licensing
    from apps.licensing.enums import LicenceStatus

    sees_list = _holds(user, licensing.PAGE)
    driver_page = getattr(person, "driver_profile", None) is not None and _holds(
        user, "page.drivers"
    )
    if not sees_list and not driver_page:
        return [_no_permission_line("লাইসেন্স", "Licences", lang)]
    found: dict[str, str] = {}
    with translation.override(lang):
        if sees_list:
            for lic in licensing.staff_licences(user).filter(holder_person=person)[:LIMIT]:
                found[lic.licence_no] = (
                    f"{word(lic.kind, lang, lic.get_kind_display())} {lic.licence_no}: {word(lic.status, lang, lic.get_status_display())}, "
                    + _t(lang, "মেয়াদ", "valid until")
                    + f" {_d(lic.valid_until, lang)}"
                )
        if driver_page:  # the driver's page shows the driving licence
            block = profiles._driving_licence_block(person, timezone.localdate())
            if block and block["licence_no"] not in found:
                found[block["licence_no"]] = (
                    _t(lang, "ড্রাইভিং লাইসেন্স", "Driving licence")
                    + f" {block['licence_no']}: {LicenceStatus(block['status']).label}"
                )
    head = _t(lang, "লাইসেন্স", "Licences")
    return [f"{head}: " + ("; ".join(found.values()) or "—")]


def _person_cases(user: Any, lang: str, person: Any) -> list[str]:
    from apps.enforcement import history, selectors

    if not _holds(user, *selectors.READ_CASES):
        return [_no_permission_line("মামলা", "Cases", lang)]
    data = history.of_person(user, person)
    numbers = ", ".join(c["case_no"] for c in data["cases"][:LIMIT])
    text = _t(
        lang,
        f"মামলা {_n(data['case_count'], lang)}টি, অপরিশোধিত ৳ {_n(data['unpaid_total'], lang)}",
        f"Cases: {data['case_count']}, unpaid Tk {data['unpaid_total']}",
    )
    return [text + (f" ({numbers})" if numbers else "")]


def _person_dues(user: Any, lang: str, person: Any) -> list[str]:
    """The dues of the owner's page."""
    from apps.finance import selectors as finance

    if not _holds(user, "page.owners"):
        return [_no_permission_line("বকেয়া", "Dues", lang)]
    if getattr(person, "owner_profile", None) is None:
        return []
    dues = finance.person_dues(person, user)
    return [
        _t(
            lang,
            f"বকেয়া ইনভয়েস {_n(dues['open_invoices'], lang)}টি, ৳ {_n(dues['arrears'], lang)} (মেয়াদোত্তীর্ণ ৳ {_n(dues['overdue'], lang)})",
            f"Open invoices: {dues['open_invoices']}, Tk {dues['arrears']} (overdue Tk {dues['overdue']})",
        )
    ]


def _person_card(user: Any, lang: str, person: Any) -> Reply:
    owner = getattr(person, "owner_profile", None)
    driver = getattr(person, "driver_profile", None)
    lines = [_name(person, lang)]
    if owner:
        lines.append(_t(lang, f"মালিক নম্বর: {owner.owner_no}", f"Owner no: {owner.owner_no}"))
    if driver:
        lines.append(_t(lang, f"চালক নম্বর: {driver.driver_no}", f"Driver no: {driver.driver_no}"))
    lines.append(_t(lang, "এনআইডি", "NID") + f": {pii.plain_nid(person) or '—'}")
    lines.append(_t(lang, "মোবাইল", "Mobile") + f": {person.mobile or '—'}")
    lines.append(_t(lang, "ঠিকানা", "Address") + f": {person.present_address or '—'}")
    lines += _person_vehicles(user, lang, person)
    lines += _person_licences(user, lang, person)
    lines += _person_cases(user, lang, person)
    lines += _person_dues(user, lang, person)
    link = _person_link(user, person)
    links = [{"label": _t(lang, "প্রোফাইল খুলুন", "Open the profile"), "path": link}] if link else []
    return Reply("\n".join(lines), links=links)


def persons(user: Any, lang: str, query: str, rows: list[Any]) -> Reply | None:
    """One person: the card. Several: names and numbers to choose from. None: ``None``."""
    if not rows:
        return None
    record(user, query, "person", [p.pk for p in rows])
    if len(rows) == 1:
        return _named(_person_card(user, lang, rows[0]), "person")
    lines, links = [], []
    for p in rows:
        numbers = [
            getattr(getattr(p, "owner_profile", None), "owner_no", None),
            getattr(getattr(p, "driver_profile", None), "driver_no", None),
        ]
        label = " / ".join([_name(p, lang), *[n for n in numbers if n]])
        lines.append(label)
        link = _person_link(user, p)
        if link:
            links.append({"label": label, "path": link})
    head = _t(lang, f"{_n(len(rows), lang)} জন পাওয়া গেছে:", f"{len(rows)} people found:")
    return _named(Reply("\n".join([head, *lines]), links=links), "person")


def _find_persons(value: str, kind: str) -> list[Any]:
    from apps.person import selectors

    if kind == NID:
        try:
            person = selectors.lookup_by_nid(value)
        except BusinessRuleError:
            return []
        return [person] if person else []
    return list(selectors.search_persons(q=value)[:LIMIT])


def person_by_name(user: Any, lang: str, name: str) -> Reply:
    if not _holds(user, *PERSON_PAGES):
        return denied(user, lang, "name", "person")
    rows = _find_persons(name, CODE) if len(name) >= 3 else []
    return persons(user, lang, "name", rows) or not_found(user, lang, "name", "person")


# ------------------------------------------------------------------------------ vehicles


def _vehicle_card(user: Any, lang: str, vehicle: Any, reg: Any) -> list[str]:
    from apps.fleet import selectors as fleet

    with translation.override(lang):
        lines = [
            _t(lang, "চেসিস", "Chassis") + f": {vehicle.chassis_no}",
            _t(lang, "গাড়ির অবস্থা", "Vehicle status")
            + f": {word(vehicle.status, lang, vehicle.get_status_display())}",
        ]
        if vehicle.op_zone:
            lines.append(_t(lang, "জোন", "Zone") + f": {_name(vehicle.op_zone, lang)}")
        if reg:
            lines.append(
                _t(lang, "নিবন্ধন", "Registration")
                + f": {reg.registration_no}, {word(reg.status, lang, reg.get_status_display())}, "
                + _t(lang, "মেয়াদ", "valid until")
                + f" {_d(reg.valid_until, lang)}"
            )
    ownership = fleet.current_owner(vehicle)
    if ownership:
        p = ownership.person
        lines.append(
            _t(lang, "মালিক", "Owner")
            + f": {_name(p, lang)}, {p.mobile or '—'}, "
            + _t(lang, "এনআইডি", "NID")
            + f" {pii.plain_nid(p) or '—'}"
        )
    drivers = [
        f"{_name(a.driver_person, lang)} ({a.driver_person.mobile or '—'})"
        for a in fleet.current_drivers(vehicle)
    ]
    lines.append(_t(lang, "চালক", "Drivers") + f": {', '.join(drivers) or '—'}")
    link = fleet.current_garage(vehicle)
    garage = f"{link.garage.garage_no} {_name(link.garage, lang)}" if link else "—"
    lines.append(_t(lang, "গ্যারেজ", "Garage") + f": {garage}")
    return lines


def _whole(text: str) -> str:
    """A number as it is compared in full: ASCII digits, upper case, no spaces or marks."""
    return re.sub(r"[\s\-/.]", "", to_ascii_digits(unicodedata.normalize("NFC", text))).upper()


def _exact_vehicles(scoped: Any, terms: list[str], message: str) -> list[Any]:
    """The vehicles whose whole registration, plate, chassis or motor number was typed. For a
    page that opens a vehicle's profile but has no list to search by part of a number."""
    from apps.fleet.models import Registration

    said = _whole(message)
    exact = {_whole(t) for t in terms}
    ids = set(
        scoped.filter(Q(chassis_no__in=exact) | Q(motor_no__in=exact)).values_list("pk", flat=True)
    )
    digit_runs = re.findall(r"\d{3,}", to_ascii_digits(message))
    if digit_runs:  # narrow by a digit group, then require the whole number in the message
        candidates = Registration.objects.filter(vehicle__in=scoped).filter(
            Q(plate_no_en__contains=digit_runs[-1])
            | Q(plate_no_bn__contains=bn_digits(digit_runs[-1]))
            | Q(registration_no__contains=digit_runs[-1])
        )
        for reg in candidates:
            numbers = (reg.registration_no, reg.plate_no_en, reg.plate_no_bn)
            if any(n and _whole(n) in said for n in numbers):
                ids.add(reg.vehicle_id)
    return list(scoped.filter(pk__in=ids).select_related("op_zone")[:LIMIT])


def vehicles(user: Any, lang: str, terms: list[str], message: str) -> Reply | None:
    """The vehicles the message names, among those the officer can open a profile of. Part of a
    number (or an owner's name) finds one only through the vehicle list's own permission and
    scope, as in the portal; the other profile pages need the whole number."""
    from apps.fleet import selectors as fleet
    from apps.workflow import search

    listed = fleet.scope_vehicles(user)  # page.vehicles: empty without it
    # a term without a digit is words, not a number: it would match owners' names
    numbers = [t for t in dict.fromkeys(terms) if len(t) >= 3 and any(c.isdigit() for c in t)]
    rows: list[Any] = []
    for term in numbers:
        rows = list(search.vehicle_matches(listed, term).select_related("op_zone")[:LIMIT])
        if rows:
            break
    if not rows:
        rows = _exact_vehicles(fleet.profile_vehicles(user), numbers, message)
    if not rows:
        return None
    record(user, "vehicle_number", "vehicle", [v.pk for v in rows])
    regs = _plates([v.pk for v in rows])
    lines = [
        _t(
            lang,
            f"{_n(len(rows), lang)}টি গাড়ি পাওয়া গেছে:",
            f"{len(rows)} vehicle{'s' if len(rows) != 1 else ''} found:",
        )
    ]
    links = []
    for v in rows:
        plate = _plate(v, regs.get(v.pk), lang)
        with translation.override(lang):
            lines.append(f"{plate} — {word(v.status, lang, v.get_status_display())}")
        if _holds(user, "page.vehicles"):
            links.append(
                {"label": _t(lang, f"{plate} খুলুন", f"Open {plate}"), "path": f"/vehicles/{v.pk}"}
            )
    if len(rows) == 1:
        lines += _vehicle_card(user, lang, rows[0], regs.get(rows[0].pk))
    return _named(Reply("\n".join(lines), links=links), "vehicle")


# ------------------------------------------------------------------------------ applications


def applications(user: Any, lang: str, number: str) -> Reply | None:
    from apps.workflow import selectors

    app = (
        selectors.visible_applications(user, selectors.DETAIL_PERMISSIONS)
        .filter(application_no__iexact=number)
        .select_related("applicant_person", "op_zone")
        .first()
    )
    if app is None:
        return None
    record(user, "application_number", "application", [app.pk])
    with translation.override(lang):
        lines = [
            f"{app.application_no}: {word(app.type, lang, app.get_type_display())}",
            _t(lang, "অবস্থা", "Status") + f": {word(app.state, lang, app.get_state_display())}",
        ]
    if app.applicant_person:
        p = app.applicant_person
        lines.append(_t(lang, "আবেদনকারী", "Applicant") + f": {_name(p, lang)}, {p.mobile or '—'}")
    if app.op_zone:
        lines.append(_t(lang, "জোন", "Zone") + f": {_name(app.op_zone, lang)}")
    link = {
        "label": _t(lang, "আবেদন খুলুন", "Open the application"),
        "path": f"/applications/{app.pk}",
    }
    return _named(Reply("\n".join(lines), links=[link]), "application")


# ------------------------------------------------------------------------------ licences


def licences(user: Any, lang: str, number: str) -> Reply | None:
    from apps.licensing import selectors

    lic = (
        selectors.readable_licences(user)
        .filter(licence_no__iexact=number)
        .select_related("holder_person", "organisation")
        .first()
    )
    if lic is None:
        return None
    record(user, "licence_number", "licence", [lic.pk])
    with translation.override(lang):
        lines = [
            f"{word(lic.kind, lang, lic.get_kind_display())} {lic.licence_no}",
            _t(lang, "অবস্থা", "Status") + f": {word(lic.status, lang, lic.get_status_display())}",
            _t(lang, "মেয়াদ", "Valid until") + f": {_d(lic.valid_until, lang)}",
        ]
    holder = lic.holder_person or lic.organisation
    if holder:
        lines.append(_t(lang, "ধারক", "Holder") + f": {_name(holder, lang)}")
    links = []
    if _holds(user, selectors.PAGE):
        links = [
            {"label": _t(lang, "লাইসেন্স খুলুন", "Open the licence"), "path": f"/licences/{lic.pk}"}
        ]
    return _named(Reply("\n".join(lines), links=links), "licence")


def cases(user: Any, lang: str, number: str) -> Reply | None:
    """One enforcement case by its number: a person's card names the numbers (B-134)."""
    from apps.enforcement import selectors

    case = selectors.readable_cases(user).filter(case_no__iexact=number).first()
    if case is None:
        return None
    record(user, "case_number", "case", [case.pk])
    offence = case.offence_type.title_bn if lang == "bn" else case.offence_type.title_en
    with translation.override(lang):
        lines = [
            _t(lang, "মামলা", "Case") + f" {case.case_no}: {offence}",
            _t(lang, "অবস্থা", "Status") + f": {word(case.status, lang, case.get_status_display())}",
            _t(lang, "জরিমানা", "Fine") + f": ৳ {_n(case.fine_amount, lang)}",
            _t(lang, "দায়েরের তারিখ", "Filed on")
            + f": {_d(timezone.localtime(case.filed_at), lang)}",
        ]
    links = []
    if _holds(user, "page.enforcement"):
        links = [{"label": _t(lang, "মামলার তালিকা", "Case list"), "path": "/enforcement"}]
    return _named(Reply("\n".join(lines), links=links), "case")


# ------------------------------------------------------------------------------ routing


def _by_code(
    user: Any, lang: str, value: str, terms: list[str], message: str
) -> tuple[str, str, bool, Reply | None]:
    """A code may be an application, licence, vehicle or owner/driver number: try each record the
    officer may see. Returns (query, record, permitted, reply)."""
    from apps.enforcement.selectors import READ_CASES
    from apps.licensing import selectors as licensing
    from apps.workflow.selectors import DETAIL_PERMISSIONS

    may_applications = _holds(user, *DETAIL_PERMISSIONS)
    if value.startswith(APPLICATION_PREFIX):
        reply = applications(user, lang, value) if may_applications else None
        return "application_number", "application", may_applications, reply
    if value.startswith(CASE_PREFIX):
        may_cases = _holds(user, *READ_CASES)
        return "case_number", "case", may_cases, cases(user, lang, value) if may_cases else None
    from apps.fleet.selectors import PROFILE_PAGES

    attempts: list[tuple[bool, Callable[[], Reply | None]]] = [
        (may_applications, lambda: applications(user, lang, value)),
        (_holds(user, licensing.PAGE, licensing.FILE_CASE), lambda: licences(user, lang, value)),
        (_holds(user, *PROFILE_PAGES), lambda: vehicles(user, lang, [value, *terms], message)),
        (
            _holds(user, *PERSON_PAGES),
            lambda: persons(
                user,
                lang,
                "owner_or_driver_number",
                [p for p in _find_persons(value, CODE) if compact(value) in _numbers_of(p)],
            ),
        ),
    ]
    for may, attempt in attempts:
        reply = attempt() if may else None
        if reply is not None:
            return "number", "record", True, reply
    return "number", "record", any(may for may, _ in attempts), None


def _numbers_of(person: Any) -> set[str]:
    return {
        compact(getattr(getattr(person, "owner_profile", None), "owner_no", "")),
        compact(getattr(getattr(person, "driver_profile", None), "driver_no", "")),
    }


def look_up(user: Any, lang: str, found: list[Identifier], terms: list[str], message: str) -> Reply:
    """The first identifier of the message that names a record the officer may see. ``terms`` are
    other spellings of a vehicle number in the same message."""
    from apps.fleet.selectors import PROFILE_PAGES

    refusal: tuple[str, str, bool] | None = None
    for item in found:
        if item.kind in (MOBILE, NID):
            query, kind = item.kind, "person"
            permitted = _holds(user, *PERSON_PAGES)
            reply = (
                persons(user, lang, query, _find_persons(item.value, item.kind))
                if permitted
                else None
            )
            # a chassis or motor number may be 10, 13 or 17 digits long, like a NID
            if reply is None and item.kind == NID and _holds(user, *PROFILE_PAGES):
                reply = vehicles(user, lang, [item.value], message)
        elif item.kind == CODE:
            query, kind, permitted, reply = _by_code(user, lang, item.value, terms, message)
        else:
            query, kind = "vehicle_number", "vehicle"
            permitted = _holds(user, *PROFILE_PAGES)
            reply = vehicles(user, lang, [*terms, item.value], message) if permitted else None
        if reply is not None:
            return reply
        refusal = refusal or (query, kind, permitted)
    query, kind, permitted = refusal or ("number", "record", False)  # found is never empty
    if not permitted:
        return denied(user, lang, query, kind)
    if kind == "vehicle":
        return not_found(user, lang, query, kind, no_vehicle(lang))
    return not_found(user, lang, query, kind)


def no_vehicle(lang: str) -> Reply:
    return Reply(
        _t(
            lang,
            "এই নম্বরে আপনার অধিক্ষেত্রে কোনো গাড়ি পাওয়া গেল না। নম্বরটি আবার দেখুন।",
            "I found no vehicle with that number in your area. Check the number.",
        )
    )
