"""Plate and Blue Book PDFs (``core.pdf``) and the QR image (``segno``).

The licence plate (R5.2) is a landscape sheet in DSCC's yellow layout built from the plate settings
(``plate_settings``); it is rendered by ``workflow.plate_print`` after the gating checks.
"""

from datetime import date
from typing import Any

import segno
from django.conf import settings
from django.utils import timezone

from apps.core import pdf, settings_store
from apps.core.models import File

from . import bluebook, plate_settings, qr
from .models import BlueBook, QrToken, Registration

IMAGE_DIR = settings.BASE_DIR / "static" / "images"
PLATE_GREEN = "#0B7A3E"
PLATE_RED = "#D7261E"
PLATE_WEBSITE = "www.dscc.gov.bd"
DESIGN_W_MM = 210.0  # the template is drawn on A5 landscape and scaled to the chosen size
DESIGN_H_MM = 148.0
OFFICE_BN = "ঢাকা দক্ষিণ সিটি কর্পোরেশন"


def live_token(registration: Registration) -> QrToken | None:
    return registration.qr_tokens.filter(revoked_at__isnull=True).first()


def qr_data_uri(registration: Registration) -> str:
    """SVG data URI of the registration's current QR ("" when it has no live token)."""
    token = live_token(registration)
    if token is None:
        return ""
    code = segno.make(qr.qr_url(token.token), error="m")
    uri: str = code.svg_data_uri(scale=4, border=4, dark="#000000", light="#ffffff", xmldecl=False)
    return uri


def plate_context(
    layout: plate_settings.PlateLayout,
    *,
    registration_no_bn: str,
    qr: str,
    application_no: str,
    dates: list[dict[str, str]],
    signatory: dict[str, Any] | None,
    signature_uri: str,
    zone_colour: str = "",
) -> dict[str, Any]:
    """Everything the plate template prints. ``dates`` are already formatted (Bangla digits).
    ``zone_colour`` is the background of the Gazette Form-3 plate (W7.2)."""
    width, height = layout.size_mm
    scale = min(width / DESIGN_W_MM, height / DESIGN_H_MM)
    qr_mm = 30.0  # the QR is never printed below 25 mm (R5.2)
    return {
        "width_mm": width,
        "height_mm": height,
        "background": layout.background,
        "zone_colour": zone_colour or layout.background,
        "green": PLATE_GREEN,
        "red": PLATE_RED,
        "office_bn": OFFICE_BN,
        "website": PLATE_WEBSITE,
        "vehicle_label": layout.vehicle_label,
        "registration_no_bn": registration_no_bn,
        "application_no": application_no,
        "dates": dates,
        "qr": qr,
        "qr_mm": qr_mm,
        "icon_right_mm": 8.0 + qr_mm + 8.0,
        "design_scale": round(scale, 4),
        "design_width_mm": round(width / scale, 2),
        "design_height_mm": round(height / scale, 2),
        "logo": (IMAGE_DIR / "dscc-logo.png").as_uri(),
        "icon": (IMAGE_DIR / "erickshaw-icon.svg").as_uri(),
        "signatory": signatory,
        "signature": signature_uri,
    }


def sample_qr() -> str:
    """A QR for the settings preview (a dummy link, never a live token)."""
    code = segno.make(qr.qr_url("preview-only"), error="m")
    uri: str = code.svg_data_uri(scale=4, border=4, dark="#000000", light="#ffffff", xmldecl=False)
    return uri


PLATE_TEMPLATES = {"DSCC": "pdf/plate.html", "FORM3": "pdf/plate_form3.html"}


def plate_template() -> str:
    """The DSCC setting ``PLATE_TEMPLATE`` (W7.2): ``DSCC`` yellow or the Gazette ``FORM3``."""
    value = str(settings_store.get_value("PLATE_TEMPLATE", default="DSCC"))
    return value if value in PLATE_TEMPLATES else "DSCC"


def render_plate(context: dict[str, Any], *, actor: Any, name: str) -> File:
    return pdf.render(
        PLATE_TEMPLATES[plate_template()], context, actor=actor, name=name, app="fleet"
    )


def render_blue_book(book: BlueBook, *, actor: Any) -> File:
    """Rendered from the stored snapshot only, so the PDF always matches what was recorded."""
    snap = bluebook.display_snapshot(book.snapshot)
    reg = book.registration
    ctx = {
        "snap": snap,
        "blue_book_no": book.blue_book_no,
        "registration_no": reg.registration_no,
        "qr": qr_data_uri(reg),
        "issued_on": _date_pair(date.fromisoformat(snap["issued_on"])),
        "valid_until": _date_pair(date.fromisoformat(snap["registration"]["valid_until"])),
        "valid_from": _date_pair(date.fromisoformat(snap["registration"]["valid_from"])),
        "life_end": _date_pair(date.fromisoformat(snap["registration"]["economic_life_end"])),
        "history": [
            {"no": b.blue_book_no, "on": _date_pair(b.issued_on)}
            for b in reg.blue_books.order_by("issued_on", "created_at")
        ],
        "printed_at": timezone.localtime().strftime("%d %B %Y, %H:%M"),
    }
    return pdf.render(
        "pdf/blue_book.html",
        ctx,
        actor=actor,
        name=f"blue-book-{book.blue_book_no}.pdf",
        app="fleet",
    )


def _date_pair(d: date) -> dict[str, str]:
    from apps.compliance.documents import date_bn, date_en

    return {"bn": date_bn(d), "en": date_en(d)}
