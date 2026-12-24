"""The Schedule IV fitness certificate and the defect notice as bilingual PDFs (``core.pdf``)."""

import base64
import io
import logging
from datetime import date
from typing import Any

from django.utils import timezone

from apps.core import pdf, storage
from apps.core.i18n import bn_digits
from apps.core.models import File

from . import serials
from .enums import CertStatus
from .models import FitnessCertificate, Inspection, InspectionResult

logger = logging.getLogger(__name__)

# the five items Schedule IV prints, by checklist code (the checklist itself is editable and may
# hold more; only these five are certified on the form)
FORM4_ITEM_CODES = ("BRAKES", "LIGHTS", "HORN", "SPEED_CONTROLLER", "CHASSIS_BODY")
_MAX_SIGNATURE_BYTES = 2 * 1024 * 1024

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS_BN = [
    "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
]  # fmt: skip


def date_en(d: date | None) -> str:
    return f"{d.day} {d:%B %Y}" if d else ""


def date_bn(d: date | None) -> str:
    return f"{d.day} {MONTHS_BN[d.month - 1]} {d.year}".translate(BN_DIGITS) if d else ""


def _name(user: Any, lang: str) -> str:
    if user is None:
        return ""
    if lang == "bn":
        return str(user.full_name_bn or user.full_name_en or user.email)
    return str(user.full_name_en or "")


def _designation(user: Any) -> str:
    if user is None:
        return ""
    return str(user.designation_bn or user.designation_en or user.job_role or "")


def staff_signature_uri(user: Any) -> str:
    """The officer's signature picture (from the staff profile) as an inline PNG, or empty."""
    profile = getattr(user, "staff_profile", None) if user is not None else None
    file = getattr(profile, "signature_file", None)
    if file is None:
        return ""
    try:
        data = storage.read_object(file.object_key, max_bytes=_MAX_SIGNATURE_BYTES)
        from PIL import Image

        with Image.open(io.BytesIO(data)) as picture:
            picture.load()
            out = io.BytesIO()
            picture.convert("RGBA").save(out, "PNG")
    except Exception:
        logger.warning("signature of staff %s not readable for Form-4", user.pk)
        return ""
    return f"data:image/png;base64,{base64.b64encode(out.getvalue()).decode()}"


def _measure(r: InspectionResult) -> dict[str, Any]:
    return {
        "name_bn": r.item.name_bn,
        "name_en": r.item.name_en,
        "criteria_bn": r.item.criteria_bn,
        "criteria_en": r.item.criteria_en,
        "measured": f"{r.measured_value:g}" if r.measured_value is not None else "",
        "limit": f"{r.limit_value:g}" if r.limit_value is not None else "",
        "unit": r.item.measure_unit,
        "remarks": r.remarks,
    }


def vehicle_description(inspection: Inspection) -> str:
    v = inspection.vehicle
    parts = [
        v.model.model_name if v.model else v.manufacturer_name_text,
        f"{bn_digits(v.passenger_capacity)} আসন",
    ]
    return " · ".join(p for p in parts if p)


def _registration_parts(cert: FitnessCertificate) -> tuple[str, str]:
    """The vehicle's live registration number and its QR (empty before the registration exists)."""
    from apps.fleet.documents import qr_data_uri
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration

    reg = Registration.objects.filter(
        vehicle_id=cert.vehicle_id, status__in=LIVE_REGISTRATION_STATUSES
    ).first()
    if reg is None:
        return "", ""
    return reg.registration_no, qr_data_uri(reg)


def render_certificate(cert: FitnessCertificate, *, actor: Any) -> File:
    """(Re)render the certificate. While pending it carries a "not valid yet" banner."""
    insp = cert.inspection
    registration_no, qr_svg = _registration_parts(cert)
    results = list(
        insp.results.select_related("item").filter(passed=True).order_by("item__sort_order")
    )
    on_form = sorted(
        (r for r in results if r.item.code in FORM4_ITEM_CODES),
        key=lambda r: FORM4_ITEM_CODES.index(r.item.code),
    )  # the five items in Schedule IV order
    results = on_form or results  # a checklist without the Gazette codes prints what passed
    context = {
        "cert_no": cert.cert_no,
        "pending": cert.status == CertStatus.PENDING_COUNTERSIGN,
        "issued_on_en": date_en(cert.issued_on),
        "issued_on_bn": date_bn(cert.issued_on),
        "valid_until_en": date_en(cert.valid_until),
        "valid_until_bn": date_bn(cert.valid_until),
        "registration_no": registration_no,
        "qr_svg": qr_svg,
        "chassis_no": cert.vehicle.chassis_no,
        "inspection_no": insp.inspection_no,
        "inspected_on_bn": date_bn(timezone.localtime(insp.inspected_at).date()),
        "inspected_on_en": date_en(timezone.localtime(insp.inspected_at).date()),
        "vehicle_desc": vehicle_description(insp),
        "items": [_measure(r) for r in results],
        "inspector_name_bn": _name(insp.inspector, "bn"),
        "inspector_name_en": _name(insp.inspector, "en"),
        "inspector_designation": _designation(insp.inspector),
        "countersigner_name_bn": _name(cert.countersigned_by, "bn"),
        "countersigner_name_en": _name(cert.countersigned_by, "en"),
        "countersigner_designation": _designation(cert.countersigned_by),
        "inspector_signature": staff_signature_uri(insp.inspector),
        "countersigner_signature": staff_signature_uri(cert.countersigned_by),
        "countersigned_at_bn": (
            f"{date_bn(timezone.localtime(cert.countersigned_at).date())}, "
            f"{timezone.localtime(cert.countersigned_at):%H:%M}".translate(BN_DIGITS)
            if cert.countersigned_at
            else ""
        ),
        "countersigned_at_en": (
            timezone.localtime(cert.countersigned_at).strftime("%d %B %Y, %H:%M")
            if cert.countersigned_at
            else ""
        ),
    }
    return pdf.render(
        "pdf/fitness_certificate.html",
        context,
        actor=actor,
        name=f"fitness-{cert.cert_no}.pdf",
        app="compliance",
    )


def _chip_item(inspection: Inspection) -> list[dict[str, str]]:
    """X13.2: a chassis chip that failed is told to the owner in one neutral line, never why."""
    from apps.tags import chips

    if not chips.failed_in(inspection):
        return []
    return [
        {
            "name_bn": "পরিদর্শনে সমস্যা, অফিসে যোগাযোগ করুন",
            "name_en": "A problem was found at the inspection; contact the office",
            "criteria_bn": "",
            "criteria_en": "",
            "measured": "",
            "limit": "",
            "unit": "",
            "remarks": "",
        }
    ]


def render_defect_notice(inspection: Inspection, *, actor: Any) -> File:
    failed = (
        inspection.results.select_related("item").filter(passed=False).order_by("item__sort_order")
    )
    day = timezone.localtime(inspection.inspected_at).date()
    context = {
        "inspection_no": inspection.inspection_no,
        "chassis_no": inspection.vehicle.chassis_no,
        "inspected_on_en": date_en(day),
        "inspected_on_bn": date_bn(day),
        "failed": [_measure(r) for r in failed]
        + [
            {  # X5.4: names the part only: the owner reads this, never the recorded number
                "name_bn": f"{row['label_bn']} নথির সাথে মেলেনি",
                "name_en": f"{row['label_en']} does not match the record",
                "criteria_bn": "",
                "criteria_en": "",
                "measured": "",
                "limit": "",
                "unit": "",
                "remarks": "",
            }
            for row in serials.checks(inspection)
            if row["matches"] is False
        ]
        + _chip_item(inspection),
        "inspector_name_bn": _name(inspection.inspector, "bn"),
        "inspector_name_en": _name(inspection.inspector, "en"),
    }
    return pdf.render(
        "pdf/defect_notice.html",
        context,
        actor=actor,
        name=f"defect-{inspection.inspection_no}.pdf",
        app="compliance",
    )
