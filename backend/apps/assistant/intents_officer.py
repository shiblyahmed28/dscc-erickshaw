# ruff: noqa: E501
"""Data intents for a signed-in officer (X10.5). Every one calls the same permission-checked,
zone-scoped function the matching page uses, so the assistant shows nothing the page would not."""

import re
from typing import Any

from apps.core.i18n import bn_digits
from apps.core.permissions import user_has_permission

from .normalise import clean, concept_tokens
from .reply import Reply

# words that ask for the lookup but are not part of the number
_COMMAND_WORDS = frozenset(
    [
        "find",
        "search",
        "show",
        "lookup",
        "look",
        "number",
        "no",
        "plate",
        "vehicle",
        "registration",
        "rickshaw",
        "e-rickshaw",
        "খুঁজুন",
        "খুঁজে",
        "খুঁজ",
        "দেখান",
        "দেখাও",
        "দিন",
        "নম্বর",
        "নাম্বার",
        "নং",
        "প্লেট",
        "গাড়ি",
        "গাড়িটি",
        "নিবন্ধন",
        "রেজিস্ট্রেশন",
        "ই-রিকশা",
        "of",
        "for",
        "with",
        "by",
        "the",
        "a",
        "an",
        "এই",
        "এর",
        "এটি",
    ]
)
_COMMAND_CONCEPTS = frozenset({"vehicle", "registration", "plate", "status", "mobile"})


def _t(lang: str, bn: str, en: str) -> str:
    return bn if lang == "bn" else en


def _n(value: Any, lang: str) -> str:
    return bn_digits(value) if lang == "bn" else str(value)


def vehicle_term(message: str) -> str:
    """The part of the message that is the number: the command words and the stop words dropped.
    ``clean`` has already turned Bangla digits into ASCII (the search matches both scripts)."""
    kept = []
    for token in clean(message).split():
        if token in _COMMAND_WORDS:
            continue
        concepts = concept_tokens(token)
        if not concepts or (
            len(concepts) == 1
            and concepts[0] in _COMMAND_CONCEPTS
            and not any(c.isdigit() for c in token)
        ):
            continue
        kept.append(token)
    return " ".join(kept).strip()


_PARTS = re.compile(r"[\-/.\u2010-\u2015\u2212_\s]+")


def plate_core(term: str) -> str:
    """The series letter and the digit groups of a plate, the city and zone words left out
    (``দক্ষিণ-গ-01-00001`` → ``গ 01 00001``). The fleet search reads a term as a registration
    number only when every part is plain letters or digits, and a Bangla word with a vowel sign or
    a conjunct is neither; the core is what an officer means by the number."""
    parts = [p for p in _PARTS.split(term) if p]
    return " ".join(p for p in parts if p.isdigit() or len(p) <= 2)


def looks_like_vehicle_number(message: str) -> bool:
    """A registration number or a plate typed alone, with or without a command word."""
    term = vehicle_term(message)
    return (
        bool(term)
        and any(ch.isdigit() for ch in term)
        and len(term) <= 40
        and bool(re.search(r"[^\W\d_]", term) or len(term) >= 5)
    )


def find_vehicle(user: Any, lang: str, message: str) -> Reply:
    from apps.core import city
    from apps.core.exceptions import BusinessRuleError
    from apps.workflow import search

    if not user_has_permission(user, "page.vehicles"):
        return Reply(
            _t(lang, "গাড়ি খোঁজার অনুমতি আপনার ভূমিকায় নেই।", "Your role may not search vehicles.")
        )
    term = vehicle_term(message)
    if not term or not any(ch.isdigit() for ch in term):
        example = f"{city.registration_prefix()}-2026-000001"  # the city's own prefix (settings)
        return Reply(
            _t(
                lang,
                f"গাড়ির নিবন্ধন নম্বরটি লিখুন (বাংলা বা ইংরেজি অঙ্কে), যেমন {bn_digits(example)}।",
                f"Type the registration number of the vehicle (in Bangla or English digits), for example {example}.",
            )
        )
    found: list[dict[str, Any]] = []
    for attempt in dict.fromkeys((term, plate_core(term))):
        try:
            found = search.search(user, attempt)["vehicles"] if attempt else []
        except BusinessRuleError:
            found = []
        if found:
            break
    if not found:
        return Reply(
            _t(
                lang,
                "এই নম্বরে আপনার অধিক্ষেত্রে কোনো গাড়ি পাওয়া গেল না। নম্বরটি আবার দেখুন।",
                "I found no vehicle with that number in your area. Check the number.",
            )
        )
    lines, links = [], []
    for row in found[:3]:
        plate = row.get("plate_no_bn" if lang == "bn" else "plate_no_en") or row["chassis_no"]
        lines.append(f"{plate} — {row['status']}")
        links.append({"label": _t(lang, f"{plate} খুলুন", f"Open {plate}"), "path": row["link"]})
    head = _t(
        lang,
        f"{_n(len(found), lang)}টি গাড়ি পাওয়া গেছে:",
        f"{len(found)} vehicle{'s' if len(found) != 1 else ''} found:",
    )
    return Reply("\n".join([head, *lines]), links=links)


def tasks(user: Any, lang: str, message: str) -> Reply:
    from apps.workflow import approval_selectors

    if not user_has_permission(user, "approval.act"):
        return Reply(_t(lang, "আপনার ভূমিকায় অনুমোদনের কাজ নেই।", "Your role has no approval tasks."))
    counts = approval_selectors.counts(user)
    text = _t(
        lang,
        f"আপনার {_n(counts['mine'], lang)}টি কাজ খোলা আছে, দলের তালিকায় {_n(counts['unclaimed'], lang)}টি কেউ নেয়নি, এবং {_n(counts['overdue'], lang)}টির সময় পেরিয়ে গেছে।",
        f"You have {counts['mine']} open task{'s' if counts['mine'] != 1 else ''}, {counts['unclaimed']} unclaimed in the team list, and {counts['overdue']} overdue.",
    )
    return Reply(text, links=[{"label": _t(lang, "অনুমোদন", "Approvals"), "path": "/approvals"}])


def today(user: Any, lang: str, message: str) -> Reply:
    from apps.reports import selectors as report_selectors
    from apps.reports.filters import Filters

    if not user_has_permission(user, "page.dashboard"):
        return Reply(
            _t(lang, "ড্যাশবোর্ডের অনুমতি আপনার ভূমিকায় নেই।", "Your role may not open the dashboard.")
        )
    k = report_selectors.kpis(user, Filters())  # the default filter is today, in Dhaka
    apps = k["applications"]
    text = _t(
        lang,
        f"আজ: জমা {_n(apps['submitted'], lang)}, অনুমোদিত {_n(apps['approved'], lang)}, প্রত্যাখ্যাত {_n(apps['rejected'], lang)}। এখন পর্যালোচনায় {_n(apps['in_review'], lang)}টি; নিবন্ধিত গাড়ি {_n(k['registered'], lang)}।",
        f"Today: {apps['submitted']} submitted, {apps['approved']} approved, {apps['rejected']} rejected. {apps['in_review']} in review now; {k['registered']} vehicles registered.",
    )
    return Reply(text, links=[{"label": _t(lang, "ড্যাশবোর্ড", "Dashboard"), "path": "/"}])


HANDLERS = {
    "officer.find_vehicle": find_vehicle,
    "officer.tasks": tasks,
    "officer.today": today,
}
