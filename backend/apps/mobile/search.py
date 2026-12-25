"""``POST /mobile/search/`` (M2.2). A POST, so a NID or mobile number never sits in a URL. The
web's own searches decide what is found: the top-bar search for whoever has those pages, the
file-case search for whoever files cases, the licence list for licence numbers."""

import re
from typing import Any

from apps.core import city, pii
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import user_has_permission
from apps.enforcement import filing
from apps.enforcement.enums import SubjectType
from apps.fleet import numbering_format
from apps.licensing import selectors as licensing_selectors
from apps.licensing.models import Licence
from apps.person.models import DriverProfile
from apps.workflow import search as web_search

PERMISSIONS = (
    "page.owners",
    "page.drivers",
    "page.vehicles",
    "page.licences",
    "violation.record",
)
LIMIT = 20
_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# what a driving or garage licence number is made of: a word part and digits (DSCC-DL-2026-00045)
_LICENCE = re.compile(r"(?:[A-Z]+-)*(?:DL|GL|ML)-[0-9-]+")


def _result(kind: str, pk: Any, title: tuple[str, str], subtitle: str = "") -> dict[str, str]:
    return {
        "type": kind,
        "id": str(pk),
        "title_bn": title[0],
        "title_en": title[1] or title[0],
        "subtitle": subtitle,
    }


def _from_web(user: Any, term: str, by_nid: bool) -> list[dict[str, str]]:
    if not any(
        user_has_permission(user, p) for p in ("page.owners", "page.drivers", "page.vehicles")
    ):
        return []
    found = web_search.search(user, term, by_nid=by_nid)
    out = []
    for v in found["vehicles"]:
        plate = (v["plate_no_bn"] or v["chassis_no"], v["plate_no_en"] or v["chassis_no"])
        out.append(_result("vehicle", v["id"], plate, v["chassis_no"]))
    for p in found["persons"]:
        number = p["owner_no"] or p["driver_no"]
        if number:  # a person with neither record has no profile to open
            out.append(_result("person", p["id"], (p["name_bn"], p["name_en"]), number))
    return out


def _from_filing(user: Any, term: str, by_nid: bool) -> list[dict[str, str]]:
    if not user_has_permission(user, "violation.record"):
        return []
    out = []
    for hit in filing.search(user, term, by_nid=by_nid):
        label = (hit["label"]["bn"], hit["label"]["en"])
        kind, pk = hit["subject_type"], hit["subject_id"]
        if kind == SubjectType.VEHICLE:
            out.append(_result("vehicle", pk, label, hit["detail"]))
        elif kind == SubjectType.DRIVING_LICENCE:
            out.append(_result("licence", pk, label, hit["detail"]))
        elif kind == SubjectType.DRIVER:
            driver = DriverProfile.objects.filter(pk=pk).first()
            if driver is not None:
                out.append(_result("person", driver.person_id, label, hit["detail"]))
        else:
            out.append(_result("person", pk, label, hit["detail"]))
    return out


def _licences(user: Any, term: str) -> list[dict[str, str]]:
    if not user_has_permission(user, "page.licences"):
        return []
    qs = licensing_selectors.readable_licences(user).filter(licence_no__icontains=term)
    out = []
    for licence in qs.order_by("licence_no")[:5]:
        holder = licensing_selectors.holder_label(licence)
        number = (licence.licence_no, licence.licence_no)
        out.append(_result("licence", licence.pk, number, holder["bn"]))
    return out


def kind_of(term: str) -> str:
    """What was typed: ``nid``, ``mobile``, ``registration``, ``licence`` or ``text``. Only the
    first two change how it is looked for; the others are the hint the app shows."""
    if web_search.looks_like_nid(term):
        return "nid"
    digits = pii.normalise_nid(term)
    if digits.isdigit() and len(digits) == 11 and digits.startswith("01"):
        return "mobile"
    text = term.strip().translate(_BANGLA_DIGITS).upper()
    if _LICENCE.fullmatch(text) or Licence.objects.filter(licence_no__iexact=text).exists():
        return "licence"
    if text.startswith(city.registration_prefix()) or numbering_format.looks_like_number(term):
        return "registration"
    return "text"


def search(user: Any, text: str) -> dict[str, Any]:
    term = text.strip()
    kind = kind_of(term)
    if kind in ("nid", "mobile"):
        term = pii.normalise_nid(term)
    elif kind == "licence" or term.translate(_BANGLA_DIGITS).upper().startswith(
        city.registration_prefix()
    ):
        # these numbers are stored with ASCII digits; a plate is searched in both by the web
        term = term.translate(_BANGLA_DIGITS).upper()
    by_nid = kind == "nid"
    if not by_nid and len(term) < web_search.MIN_CHARS:
        raise BusinessRuleError.from_code("SEARCH_TOO_SHORT", min=web_search.MIN_CHARS)
    found = _from_web(user, term, by_nid) + _from_filing(user, term, by_nid)
    if not by_nid:
        found += _licences(user, term)
    unique = {(r["type"], r["id"]): r for r in found}
    return {"kind": kind, "results": list(unique.values())[:LIMIT]}
