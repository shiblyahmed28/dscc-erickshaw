"""The Schedule IV fitness certificate and the defect notice as bilingual PDFs (``core.pdf``)."""

from datetime import date
from typing import Any

from django.utils import timezone

from apps.core import pdf
from apps.core.models import File

from .enums import CertStatus
from .models import FitnessCertificate, Inspection, InspectionResult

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
    parts = [user.designation_bn, user.designation_en]
    return " / ".join(p for p in parts if p) or str(user.job_role or "")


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
        f"{v.passenger_capacity} seats",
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
    results = insp.results.select_related("item").filter(passed=True).order_by("item__sort_order")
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
        "inspected_on_en": date_en(timezone.localtime(insp.inspected_at).date()),
        "vehicle_desc": vehicle_description(insp),
        "items": [_measure(r) for r in results],
        "inspector_name_bn": _name(insp.inspector, "bn"),
        "inspector_name_en": _name(insp.inspector, "en"),
        "inspector_designation": _designation(insp.inspector),
        "countersigner_name_bn": _name(cert.countersigned_by, "bn"),
        "countersigner_name_en": _name(cert.countersigned_by, "en"),
        "countersigner_designation": _designation(cert.countersigned_by),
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
        "failed": [_measure(r) for r in failed],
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
