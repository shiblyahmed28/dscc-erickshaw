"""``POST /mobile/scan/`` (M1.2): what a scanned plate, owner card or licence QR leads to.

The web's QR resolver (``fleet.qr_views``) for the officer app: the same permission, rate limit
and ``ops_qr_resolution`` log, and a ``ops_field_scan`` row for a plate. The answer is a header
only (title, subtitle, status), and never more than the caller may open on the web: a police
officer whose division scope opens no vehicle profile gets the plate number and nothing else
(ADR-X37), enough to file a case about it.
"""

import re
from typing import Any

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import user_has_permission
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import QrTargetType, RegistrationStatus
from apps.fleet.models import QrToken, Registration
from apps.licensing import selectors as licensing_selectors
from apps.licensing.documents import STATUS_WORDS as LICENCE_STATUS_WORDS
from apps.ops import services as ops_services
from apps.ops.enums import ScanSource
from apps.person.models import Person

PERMISSION = "profile.view_via_qr"

_TOKEN = re.compile(r"[A-Za-z0-9_-]{8,32}")

REGISTRATION_STATUS_WORDS: dict[str, tuple[str, str]] = {
    RegistrationStatus.ACTIVE: ("সচল", "Active"),
    RegistrationStatus.SUSPENDED: ("স্থগিত", "Suspended"),
    RegistrationStatus.CANCELLED: ("বাতিল", "Cancelled"),
    RegistrationStatus.EXPIRED: ("মেয়াদোত্তীর্ণ", "Expired"),
}
# the app's chip colours (mobileapp/UI_GUIDE.md)
COLOURS: dict[str, str] = {
    "ACTIVE": "green",
    "SUSPENDED": "amber",
    "EXPIRED": "red",
    "CANCELLED": "red",
    "CLOSED": "grey",
}

CARD_TITLES = {
    QrTargetType.OWNER: ("মালিক কার্ড", "Owner card"),
    QrTargetType.LICENCE: ("লাইসেন্স", "Licence"),
}


def token_of(text: str) -> str | None:
    """The token inside what a QR holds: any ``…/q/<token>`` address, or the bare token."""
    value = text.strip()
    if "/q/" in value:
        value = value.rsplit("/q/", 1)[1]
    value = value.split("?", 1)[0].split("#", 1)[0].strip("/")
    return value if _TOKEN.fullmatch(value) else None


def status(code: str, words: dict[str, tuple[str, str]]) -> dict[str, str]:
    bn, en = words.get(code, (code, code))
    return {"code": code, "label_bn": bn, "label_en": en, "colour": COLOURS.get(code, "grey")}


def registration_status(registration: Registration) -> dict[str, str]:
    return status(registration.status, REGISTRATION_STATUS_WORDS)


def licence_status(code: str) -> dict[str, str]:
    return status(code, LICENCE_STATUS_WORDS)


def _bare(title_bn: str, title_en: str) -> dict[str, Any]:
    return {
        "title_bn": title_bn,
        "title_en": title_en,
        "subtitle_bn": "",
        "subtitle_en": "",
        "status": None,
    }


def _vehicle_summary(user: Any, row: QrToken) -> dict[str, Any]:
    registration = row.registration
    if registration is None:
        return _bare("যানবাহন", "Vehicle")
    out = _bare(registration.plate_no_bn, registration.plate_no_en)
    if fleet_selectors.may_open_profile(user, row.target_id):
        out["subtitle_bn"] = out["subtitle_en"] = registration.registration_no
        out["status"] = registration_status(registration)
    return out


def _owner_summary(user: Any, row: QrToken) -> dict[str, Any]:
    person = (
        Person.objects.filter(pk=str(row.target_id)).first()
        if user_has_permission(user, "page.owners")
        else None
    )
    out = _bare(*CARD_TITLES[QrTargetType.OWNER])
    if person is not None:
        out.update(
            title_bn=person.name_bn,
            title_en=person.name_en or person.name_bn,
            subtitle_bn=CARD_TITLES[QrTargetType.OWNER][0],
            subtitle_en=CARD_TITLES[QrTargetType.OWNER][1],
        )
    return out


def _licence_summary(user: Any, row: QrToken) -> dict[str, Any]:
    licence = licensing_selectors.readable_licences(user).filter(pk=str(row.target_id)).first()
    out = _bare(*CARD_TITLES[QrTargetType.LICENCE])
    if licence is not None:
        holder = licensing_selectors.holder_label(licence)
        out.update(
            title_bn=licence.licence_no,
            title_en=licence.licence_no,
            subtitle_bn=holder["bn"],
            subtitle_en=holder["en"],
            status=licence_status(licence.status),
        )
    return out


_SUMMARIES = {
    QrTargetType.VEHICLE: _vehicle_summary,
    QrTargetType.OWNER: _owner_summary,
    QrTargetType.LICENCE: _licence_summary,
}


def resolve(*, actor: Any, text: str, log: Any) -> dict[str, Any]:
    """The target and header of a scanned QR. ``log(token, result, target_type)`` records the
    attempt; a plate's scan also becomes a field scan (revoked and unknown ones included)."""
    token = token_of(text)
    if token is None:
        raise BusinessRuleError.from_code("BAD_QR", status=400)
    row = QrToken.objects.select_related("registration").filter(token=token).first()
    if row is None or row.target_id is None:
        log(token, "NOT_FOUND", "")
        ops_services.record_scan(actor=actor, token=token, source=ScanSource.FIELD_APP)
        raise BusinessRuleError.from_code("UNKNOWN_QR", status=404)
    is_plate = row.target_type == QrTargetType.VEHICLE
    if row.revoked_at is not None:
        log(token, "NOT_FOUND", row.target_type)
        if is_plate:
            ops_services.record_scan(actor=actor, token=token, source=ScanSource.FIELD_APP)
        raise BusinessRuleError.from_code("REVOKED_QR", status=410)
    log(token, "OK", row.target_type)
    if is_plate:
        ops_services.record_scan(actor=actor, token=token, source=ScanSource.FIELD_APP)
    return {
        "target_type": row.target_type,
        "target_id": str(row.target_id),
        "summary": _SUMMARIES[QrTargetType(row.target_type)](actor, row),
    }
