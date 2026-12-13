"""The base licence PDF (X3.1): Bangla only (a value stored only in English is printed as stored,
ADR-X89), the city identity, the holder's photo, the QR and the signatory. A module adds its own
block later by naming a template
in ``KIND_BLOCKS`` (X5 to X7); the base prints every kind.

The QR holds only the opaque link ``{OFFICER_BASE_URL}/q/<token>`` (R2.2): staff who scan it open
the licence profile, a citizen gets nothing.
"""

from typing import Any

import segno
from django.utils import timezone

from apps.core import pdf
from apps.core.bangla_calendar import format_gregorian_bn
from apps.core.i18n import bn_digits

from . import selectors
from .enums import LicenceKind, LicenceStatus
from .models import Licence

TEMPLATE = "pdf/licence.html"
# kind → the template of its own block (added by the module that owns the kind)
KIND_BLOCKS: dict[str, str] = {}

TITLES: dict[str, tuple[str, str]] = {
    LicenceKind.MANUFACTURER: ("ই-রিকশা প্রস্তুতকারক লাইসেন্স", "E-rickshaw Manufacturer Licence"),
    LicenceKind.MODEL: ("ই-রিকশা মডেল অনুমোদন", "E-rickshaw Model Approval"),
    LicenceKind.LEARNER: ("শিক্ষানবিশ অনুমতিপত্র", "Learner Permit"),
    LicenceKind.DRIVING: ("ই-রিকশা ড্রাইভিং লাইসেন্স", "E-rickshaw Driving Licence"),
    LicenceKind.GARAGE: ("গ্যারেজ লাইসেন্স", "Garage Licence"),
    LicenceKind.CHARGING: ("চার্জিং পয়েন্ট লাইসেন্স", "Charging Point Licence"),
}
# REVISION_X §7: what the paper itself must say
NOTES: dict[str, tuple[str, str]] = {
    LicenceKind.LEARNER: (
        "শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না",
        "For learning only; passengers may not be carried on the road.",
    ),
}
PLACE_HEADINGS: dict[str, str] = {
    LicenceKind.GARAGE: "গ্যারেজের বিবরণ",
    LicenceKind.CHARGING: "চার্জিং পয়েন্টের বিবরণ",
}
STATUS_WORDS: dict[str, tuple[str, str]] = {
    LicenceStatus.ACTIVE: ("চালু", "Active"),
    LicenceStatus.EXPIRED: ("মেয়াদোত্তীর্ণ", "Expired"),
    LicenceStatus.SUSPENDED: ("স্থগিত", "Suspended"),
    LicenceStatus.CANCELLED: ("বাতিল", "Cancelled"),
    LicenceStatus.CLOSED: ("বন্ধ", "Closed"),
}


def qr_data_uri(licence: Licence) -> str:
    from apps.fleet import qr, qr_services

    token = qr_services.live_target_token("LICENCE", licence.pk)
    if token is None:
        return ""
    code = segno.make(qr.qr_url(token.token), error="m")
    uri: str = code.svg_data_uri(scale=4, border=4, dark="#000000", light="#ffffff", xmldecl=False)
    return uri


def _date(day: Any) -> dict[str, str]:
    if day is None:
        return {"bn": "", "en": ""}
    return {"bn": format_gregorian_bn(day), "en": day.strftime("%d %B %Y")}


def _signatory(licence: Licence) -> dict[str, Any]:
    """The licence signatory of the settings (audit X3); without one, whoever issued the licence
    by hand (a licence issued after a paid fee has no issuer)."""
    from apps.compliance.documents import staff_signature_uri
    from apps.iam import signatory
    from apps.iam.models import User

    chosen = signatory.current()
    picked = chosen.get("licence")
    user = User.objects.filter(pk=picked["user_id"]).first() if picked else None
    user = user or licence.issued_by
    return {
        "name_bn": (user.full_name_bn or user.full_name_en) if user else "",
        "name_en": (user.full_name_en or "") if user else "",
        "designation_bn": user.designation_bn if user else "",
        "designation_en": user.designation_en if user else "",
        "signature": staff_signature_uri(user) if user else "",
        "office_bn": chosen["office_bn"],
        "office_en": chosen["office_en"],
    }


def _place(licence: Licence) -> dict[str, Any] | None:
    """A garage or charging point licence prints the premises and who owns them (ADR-X89)."""
    from apps.core import pii

    heading = PLACE_HEADINGS.get(licence.kind)
    place = licence.subject if heading and licence.subject_id else None
    if place is None:
        return None
    ward = place.ward
    # a charging point has no address of its own: it is that of the application's premises
    sections = (getattr(licence.source_application, "form_data", None) or {}).get("sections") or {}
    premises = sections.get("premises") or {}
    address = (
        getattr(place, "address_bn", "")
        or getattr(place, "address_en", "")
        or str(premises.get("address") or "")
    )
    rows = [
        ("নাম", place.name_bn or place.name_en),
        ("ঠিকানা", address),
        ("ওয়ার্ড", ward.name_bn or bn_digits(ward.number)),
        ("অঞ্চল", ward.op_zone.name_bn or ward.op_zone.name_en if ward.op_zone else ""),
        ("ধারণক্ষমতা", bn_digits(place.capacity) if place.capacity else ""),
    ]
    person = place.owner_person or licence.holder_person
    owner = []
    if person is not None:
        owner = [
            ("নাম", person.name_bn or person.name_en),
            ("পিতার নাম", person.father_name),
            ("মাতার নাম", person.mother_name),
            ("জাতীয় পরিচয়পত্র নম্বর", bn_digits(pii.plain_nid(person) or "")),
            ("মোবাইল", bn_digits(person.mobile)),
            ("ঠিকানা", person.present_address),
        ]
    return {
        "heading": heading,
        "rows": [(k, v) for k, v in rows if v],
        "owner": [(k, v) for k, v in owner if v],
    }


def context(licence: Licence) -> dict[str, Any]:
    from apps.person.services import photo_data_uri

    kind = LicenceKind(licence.kind)
    title = TITLES[kind]
    note = NOTES.get(kind)
    person = licence.holder_person
    status = STATUS_WORDS[LicenceStatus(licence.status)]
    quota = None
    if licence.quota_total is not None:
        quota = {
            "total": bn_digits(licence.quota_total),
            "used": bn_digits(licence.quota_used),
            "total_en": str(licence.quota_total),
            "used_en": str(licence.quota_used),
        }
    return {
        "title_bn": title[0],
        "title_en": title[1],
        "note_bn": note[0] if note else "",
        "note_en": note[1] if note else "",
        "licence_no": licence.licence_no,
        "kind": kind.value,
        "status": licence.status,
        "status_bn": status[0],
        "status_en": status[1],
        "is_active": licence.status == LicenceStatus.ACTIVE,
        "holder": selectors.holder_label(licence),
        "person_name": {"bn": person.name_bn, "en": person.name_en} if person else None,
        "organisation": (
            {"bn": licence.organisation.name_bn, "en": licence.organisation.name_en}
            if licence.organisation
            else None
        ),
        "subject": selectors.subject_label(licence),
        "ward": (
            {"bn": licence.ward.name_bn, "en": licence.ward.name_en} if licence.ward else None
        ),
        "parent_no": licence.parent.licence_no if licence.parent else "",
        "issued_on": _date(timezone.localtime(licence.issued_at).date()),
        "valid_from": _date(licence.valid_from),
        "valid_until": _date(licence.valid_until),
        "quota": quota,
        "place": _place(licence),
        "photo": photo_data_uri(person, box=(28, 34)) if person else "",
        "qr": qr_data_uri(licence),
        "signatory": _signatory(licence),
        "kind_block": KIND_BLOCKS.get(kind, ""),
    }


def render(licence: Licence, *, actor: Any) -> Any:
    """Render and store the PDF; returns the ``core_file`` row."""
    return pdf.render(
        TEMPLATE,
        context(licence),
        actor=actor,
        name=f"licence_{licence.licence_no}.pdf",
        app="licensing",
    )
