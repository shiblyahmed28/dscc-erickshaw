"""Plate, plate print sheet and Blue Book PDFs (``core.pdf``) and the QR image (``segno``).

Plate layout follows Schedule III: white letters on the zone colour, three lines (``ঢাকা দক্ষিণ``,
``<area>-<serial>`` largest, ``ই-রিক্সা``) and the QR on the right with a white quiet zone. The size
comes from the ``PLATE_SIZE_MM`` setting (default 300x150, **not yet confirmed by DSCC**).
"""

from datetime import date
from typing import Any

import segno
from django.conf import settings
from django.utils import timezone

from apps.core import pdf
from apps.core.i18n import bn_digits
from apps.core.models import File

from . import plates, qr
from .models import BlueBook, QrToken, Registration

A4_LANDSCAPE_MM = (297.0, 210.0)
SHEET_MARGIN_MM = 8.0


def plate_size_mm() -> tuple[float, float]:
    width, _, height = str(settings.PLATE_SIZE_MM).lower().partition("x")
    return float(width), float(height)


def live_token(registration: Registration) -> QrToken | None:
    return registration.qr_tokens.filter(revoked_at__isnull=True).first()


def qr_data_uri(registration: Registration) -> str:
    """SVG data URI of the registration's current QR ("" when it has no live token)."""
    token = live_token(registration)
    if token is None:
        return ""
    code = segno.make(qr.qr_url(token.token, token.signature), error="m")
    uri: str = code.svg_data_uri(scale=4, border=2, dark="#000000", light="#ffffff", xmldecl=False)
    return uri


def _sizes(height: float) -> dict[str, float]:
    """Type and QR sizes (mm) as fractions of the plate height."""
    return {
        "pad_mm": round(height * 0.07, 2),
        "f1_mm": round(height * 0.17, 2),
        "f2_mm": round(height * 0.38, 2),
        "f3_mm": round(height * 0.17, 2),
        "qr_mm": round(height * 0.76, 2),
    }


def _plate_context(registration: Registration) -> dict[str, Any]:
    width, height = plate_size_mm()
    return {
        **_sizes(height),
        "plate": plates.AREA_BN,
        "area_bn": registration.area_code_bn,
        "serial_bn": bn_digits(plates.serial_text(registration.plate_serial)),
        "plate_no_en": registration.plate_no_en,
        "colour": registration.op_zone.colour_hex,
        "width_mm": width,
        "height_mm": height,
        "qr": qr_data_uri(registration),
    }


def render_plate(registration: Registration, *, actor: Any) -> File:
    ctx = _plate_context(registration)
    return pdf.render(
        "pdf/plate.html",
        ctx,
        actor=actor,
        name=f"plate-{registration.registration_no}.pdf",
        app="fleet",
    )


def render_plate_sheet(registration: Registration, *, actor: Any) -> File:
    """A4 landscape print sheet: two copies (scaled down to fit) and cut marks."""
    ctx = _plate_context(registration)
    width, height = float(ctx["width_mm"]), float(ctx["height_mm"])
    sheet_w, sheet_h = A4_LANDSCAPE_MM
    # each copy sits in a cell with 3 mm padding, 4 mm gap; the note under them needs ~10 mm
    room_w = sheet_w - 2 * SHEET_MARGIN_MM - 6
    room_h = (sheet_h - 2 * SHEET_MARGIN_MM - 2 * 6 - 4 - 10) / 2
    scale = min(1.0, room_w / width, room_h / height)
    ctx.update(
        {
            **_sizes(height * scale),
            "width_mm": round(width * scale, 2),
            "height_mm": round(height * scale, 2),
            "scale_percent": round(scale * 100),
            "copies": [1, 2],
            "margin_mm": SHEET_MARGIN_MM,
        }
    )
    return pdf.render(
        "pdf/plate_sheet.html",
        ctx,
        actor=actor,
        name=f"plate-sheet-{registration.registration_no}.pdf",
        app="fleet",
    )


def render_blue_book(book: BlueBook, *, actor: Any) -> File:
    """Rendered from the stored snapshot only, so the PDF always matches what was recorded."""
    snap = book.snapshot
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
