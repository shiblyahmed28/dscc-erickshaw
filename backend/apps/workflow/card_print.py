# ruff: noqa: RUF001
"""Printing the owner's registration card (R5.3, R-D15, R-D19, R-D24, R-D27b).

Same gate as the plate (``plate_print``): an ACTIVE registration, every invoice of the current
cycle paid and one unused paid invoice carrying a ``CARD_PRINT`` line. The card is two pages in one
PDF (front, then the rules on the back) in A6 or CR80 portrait. The front shows the **full NID**
(no audit, R-D19), the owner photo of the application (printing is blocked without one) and a QR
that opens the owner profile after login (R2.2). The rules text is the setting ``CARD_RULES_BN``.
"""

import base64
import re
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, bangla_calendar, city, photos, pii
from apps.core import pdf as core_pdf
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits
from apps.core.models import File
from apps.fleet import card_settings, documents, qr, qr_services
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import DocumentPrint, Registration
from apps.iam import signatory

from . import plate_print
from . import selectors as workflow_selectors
from .plate_print import CARD, current_cycle

VEHICLE_TYPE_BN = "ই-রিকশা"
_TAGS = re.compile(r"<[^>]+>")

# mm and pt for each size. CR80 is the compact layout: smaller type, shorter text (see _clip).
DIMENSIONS: dict[str, dict[str, float]] = {
    "A6": {
        "pad": 6, "logo": 15, "text_left": 24, "photo_w": 24, "photo_h": 30, "photo_w_pad": 36,
        "rule_top": 24, "title_top": 26, "rows_top": 36, "k_w": 31, "row_gap": 1.6,
        "f_org": 12, "f_small": 7.5, "f_title": 13, "f_row": 8.6, "f_sign": 7, "qr": 22,
        "holo": 18, "holo_half": 9, "sign_w": 34, "sign_h": 11, "rules_top": 18,
        "list_indent": 5, "li_gap": 1.4,
    },
    "CR80": {
        "pad": 3, "logo": 8, "text_left": 12.5, "photo_w": 13, "photo_h": 16, "photo_w_pad": 19,
        "rule_top": 12, "title_top": 13, "rows_top": 19.5, "k_w": 15.5, "row_gap": 0.4,
        "f_org": 6.4, "f_small": 4, "f_title": 6.8, "f_row": 4.5, "f_sign": 3.6, "qr": 13,
        "holo": 10, "holo_half": 5, "sign_w": 19, "sign_h": 6, "rules_top": 9,
        "list_indent": 3, "li_gap": 0.5,
    },
}  # fmt: skip
CLIP = {"A6": {"name": 60, "address": 140}, "CR80": {"name": 30, "address": 62}}
MIN_RULES_PT = {"A6": 7.0, "CR80": 4.0}
MAX_RULES_PT = {"A6": 8.6, "CR80": 5.0}


def _clip(text: str, limit: int) -> str:
    """The compact layout cuts long text with an ellipsis instead of overflowing the card."""
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def fit_rules(rules_html: str, size: str) -> tuple[float, bool]:
    """(font size in pt, fits) for the rules page: the largest size, down to the size's minimum,
    at which the estimated text height fits. ``fits`` is False when even the minimum is too big
    (the text is then clipped, and the settings page warns)."""
    dim = DIMENSIONS[size]
    width, height = card_settings.SIZES[size]
    plain = _TAGS.sub(" ", rules_html)
    chars = len(" ".join(plain.split()))
    items = rules_html.count("<li") + rules_html.count("<p")
    box_w = width - 2 * dim["pad"] - dim["list_indent"]
    box_h = height - dim["rules_top"] - dim["pad"]
    pt = MAX_RULES_PT[size]
    while True:
        char_w = pt * 0.3528 * 0.62  # Bengali glyphs average a little over half an em
        line_h = pt * 0.3528 * 1.3
        lines = chars / max(box_w / char_w, 1) + items * 0.6  # a partly filled last line per item
        need = lines * line_h + items * dim["li_gap"]
        if need <= box_h or pt <= MIN_RULES_PT[size]:
            return pt, need <= box_h
        pt = round(pt - 0.1, 2)


def _qr_uri(url: str) -> str:
    import segno

    code = segno.make(url, error="m")
    uri: str = code.svg_data_uri(scale=4, border=3, dark="#000000", light="#ffffff", xmldecl=False)
    return uri


def _dates(
    registration: Registration, layout: card_settings.CardLayout, today: date
) -> list[dict[str, str]]:
    from apps.compliance import selectors as compliance_selectors

    cycle = current_cycle(registration, today)
    wanted: dict[str, date | None] = {"registration": registration.valid_until, "renewal": None}
    wanted["renewal"] = cycle.period_end if cycle else None
    wanted["fitness"] = None
    if "fitness" in layout.show_dates:
        cert = compliance_selectors.valid_certificate(registration.vehicle)
        wanted["fitness"] = cert.valid_until if cert else None
    out = []
    for key in layout.show_dates:
        day = wanted[key]
        if day is not None:
            out.append(
                {
                    "label": card_settings.DATE_LABELS_BN[key],
                    "gregorian": bangla_calendar.format_gregorian_bn(day),
                    "bangla": bangla_calendar.format_date_bn(day),
                }
            )
    return out


def _owner_rows(registration: Registration, compact: bool, size: str) -> tuple[Any, list[Any]]:
    from apps.fleet.numbering_format import get_label_bn

    owner = fleet_selectors.current_owner(registration.vehicle)
    if owner is None:
        raise BusinessRuleError.from_code("CARD_NO_OWNER")
    person = owner.person
    nid = ""
    if person.has_nid and person.nid_encrypted is not None:  # full NID, no audit (R-D19)
        nid = bn_digits(pii.decrypt(bytes(person.nid_encrypted)))
    ward = person.present_ward.number if person.present_ward else None
    capacity = registration.vehicle.passenger_capacity
    clip = CLIP[size]
    return person, [
        ("ক্রমিক নম্বর", bn_digits(_application_no(registration))),
        (get_label_bn(), registration.plate_no_bn),
        ("যানবাহনের ধরণ", f"{VEHICLE_TYPE_BN} ({bn_digits(capacity)} আসন)"),
        ("নাম", _clip(person.name_bn, clip["name"]) if compact else person.name_bn),
        ("পিতার নাম", _clip(person.father_name, clip["name"]) if compact else person.father_name),
        ("মাতার নাম", _clip(person.mother_name, clip["name"]) if compact else person.mother_name),
        ("জাতীয় পরিচয়পত্র (এনআইডি)", nid or "—"),
        ("ওয়ার্ড", bn_digits(ward) if ward is not None else "—"),
        (
            "ঠিকানা",
            _clip(person.present_address, clip["address"]) if compact else person.present_address,
        ),
    ]


def _application_no(registration: Registration) -> str:
    from apps.workflow.models import Application

    app = (
        Application.objects.filter(pk=registration.application_id).first()
        if registration.application_id
        else None
    )
    return app.application_no if app else ""


def _context(
    layout: card_settings.CardLayout,
    *,
    rows: list[Any],
    photo: str,
    qr_uri: str,
    dates: list[dict[str, str]],
    rules_html: str,
) -> dict[str, Any]:
    width, height = layout.size_mm
    pt, _ = fit_rules(rules_html, layout.size)
    sign = signatory.resolve("card")
    return {
        "width_mm": width,
        "height_mm": height,
        "background": layout.background,
        "crop_marks": layout.crop_marks,
        "d": DIMENSIONS[layout.size],
        "logo": city.logo_data_uri(),
        "website": city.get_city().website,
        "rows": rows,
        "photo": photo,
        "qr": qr_uri,
        "dates": dates,
        "rules": rules_html,
        "rules_pt": pt,
        "signatory": sign,
        "signature": plate_print._signature_uri(sign),
    }


def _owner_photo_uri(registration: Registration, person: Any, box_w: float, box_h: float) -> str:
    """The first candidate photo that can be read, cropped to the printed box and embedded as a
    JPEG (X17). No candidate: ``CARD_NO_PHOTO``; candidates but none readable (cut off, damaged,
    missing): ``CARD_PHOTO_UNREADABLE``, never a card with an empty box."""
    candidates = workflow_selectors.card_photo_candidates(registration, person)
    if not candidates:
        raise BusinessRuleError.from_code("CARD_NO_PHOTO")
    for file_id, _source in candidates:
        file = File.objects.filter(pk=file_id).first()
        if file is None:
            continue
        try:
            return photos.embed_jpeg_uri(file, box_w=box_w, box_h=box_h)
        except BusinessRuleError as exc:
            if exc.code != "CARD_PHOTO_UNREADABLE":
                raise
    raise BusinessRuleError.from_code("CARD_PHOTO_UNREADABLE")


def has_readable_photo(registration: Registration, person: Any) -> bool:
    """True when the card has a photo it can print; False shows the officer "Upload owner photo"."""
    for file_id, _source in workflow_selectors.card_photo_candidates(registration, person):
        file = File.objects.filter(pk=file_id).first()
        if file is None:
            continue
        try:
            photos.read_image(file)
        except photos.PhotoUnreadable:
            continue
        return True
    return False


def render_context(
    registration: Registration,
    layout: card_settings.CardLayout,
    *,
    actor: Any,
    today: date | None = None,
) -> dict[str, Any]:
    day = today or timezone.localdate()
    person, rows = _owner_rows(registration, layout.compact, layout.size)
    box = DIMENSIONS[layout.size]
    photo = _owner_photo_uri(registration, person, box["photo_w"], box["photo_h"])
    token = qr_services.owner_token(actor=actor, person_id=person.pk)
    return _context(
        layout,
        rows=rows,
        photo=photo,
        qr_uri=_qr_uri(qr.qr_url(token.token)),
        dates=_dates(registration, layout, day),
        rules_html=card_settings.sanitise_rules(card_settings.get_rules()),
    )


def status(registration: Registration) -> dict[str, Any]:
    state = plate_print.status(registration, kind=CARD)
    owner = fleet_selectors.current_owner(registration.vehicle)
    # the officer sees "Upload owner photo" when False: no photo, or none that can be read
    state["has_photo"] = has_readable_photo(registration, owner.person) if owner else False
    return state


def create_fee_invoice(*, actor: Any, registration: Registration, request: Any = None) -> Any:
    return plate_print.create_fee_invoice(
        actor=actor, registration=registration, request=request, kind=CARD
    )


def reprint_defective(
    *, actor: Any, registration: Registration, reason: str, request: Any = None
) -> DocumentPrint:
    """X17: a super admin re-prints a card of the **current cycle** that came out defective (no
    photo, a wrong one). No fee invoice is used or needed; a reason is required; the new print
    record points at the old one and is the card the citizen downloads from then on."""
    reason = reason.strip()
    if not reason:
        raise BusinessRuleError.from_code("CARD_REPRINT_REASON")
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        today = timezone.localdate()
        state = plate_print.status(reg, today, CARD)
        if reg.status != "ACTIVE":
            raise BusinessRuleError.from_code("CARD_NOT_ACTIVE")
        previous = reg.document_prints.filter(doc_type=CARD.doc_type, cycle_no=state["cycle_no"])
        old = previous.select_related("file").first()
        if old is None:
            raise BusinessRuleError.from_code("CARD_REPRINT_NOTHING")
        layout = card_settings.get_layout()
        context = render_context(reg, layout, actor=actor, today=today)
        if context["signatory"] is None:
            raise BusinessRuleError.from_code("CARD_NO_SIGNATORY")
        file = core_pdf.render(
            "pdf/card.html",
            context,
            actor=actor,
            name=f"card-{reg.registration_no}-c{state['cycle_no']}-reprint.pdf",
            app="fleet",
        )
        row = DocumentPrint(
            registration=reg,
            doc_type=CARD.doc_type,
            cycle_no=state["cycle_no"],
            invoice=None,
            file=file,
            reprint_of=old,
            reprint_reason=reason[:500],
            settings_snapshot={"size": layout.size, "defective_reprint": True},
        )
        row.stamp(actor)
        row.save()
        audit.record(
            actor=actor,
            action=AuditAction.EXPORT,
            entity="fleet.document_print",
            entity_id=row.pk,
            after={
                "document": "card",
                "registration_no": reg.registration_no,
                "cycle_no": row.cycle_no,
                "defective_reprint_of": str(old.pk),
                "reason": reason[:500],
            },
            request=request,
        )
        return row


def upload_owner_photo(
    *, actor: Any, registration: Registration, file_id: Any, request: Any = None
) -> Any:
    """X17: the officer's "Upload owner photo" when the card has none. The picture becomes the
    owner's verified PHOTO document (normalised like any photo); the card then finds it."""
    from apps.core.enums import FilePurpose
    from apps.person import services as person_services
    from apps.person.enums import DocumentStatus, DocumentType
    from apps.person.models import PersonDocument

    owner = fleet_selectors.current_owner(registration.vehicle)
    if owner is None:
        raise BusinessRuleError.from_code("CARD_NO_OWNER")
    with transaction.atomic():
        # only the officer's own, unused upload: another person's papers are never re-encoded
        # and attached by guessing a file id
        file = File.objects.filter(
            pk=file_id, purpose=FilePurpose.PERSON_DOC, uploaded_by=actor
        ).first()
        if file is None or PersonDocument.objects.filter(file=file).exists():
            raise BusinessRuleError.from_code("DOCUMENT_NOT_FOUND")
        doc = person_services.add_document(
            actor=actor,
            person=owner.person,
            doc_type=DocumentType.PHOTO,
            file_id=file.pk,
            request=request,
        )
        doc = person_services.verify_document(
            actor=actor, document=doc, status=DocumentStatus.VERIFIED, request=request
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="fleet.registration",
            entity_id=registration.pk,
            after={"card_owner_photo_uploaded": str(doc.pk)},
            request=request,
        )
    return doc


def print_card(*, actor: Any, registration: Registration, request: Any = None) -> DocumentPrint:
    """Check the gate and the photo, use one paid fee invoice, make the PDF and record it."""
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        today = timezone.localdate()
        state = plate_print.check_gate(reg, CARD, today)
        layout = card_settings.get_layout()
        context = render_context(reg, layout, actor=actor, today=today)
        if context["signatory"] is None:
            raise BusinessRuleError.from_code("CARD_NO_SIGNATORY")
        file = core_pdf.render(
            "pdf/card.html",
            context,
            actor=actor,
            name=f"card-{reg.registration_no}-c{state['cycle_no']}.pdf",
            app="fleet",
        )
        return plate_print.record_print(
            actor=actor,
            registration=reg,
            kind=CARD,
            state=state,
            file=file,
            snapshot={
                "background": layout.background,
                "size": layout.size,
                "size_mm": list(layout.size_mm),
                "dates": [d["label"] for d in context["dates"]],
                "rules_default": card_settings.is_default_rules(),
            },
            request=request,
        )


def preview_pdf(*, layout: card_settings.CardLayout, rules: str | None = None) -> bytes:
    """A sample card (invented owner, never a real NID) with the given unsaved settings."""
    today = timezone.localdate()
    long_name = "মোহাম্মদ আব্দুর রহমান খান চৌধুরী"
    compact = layout.compact
    clip = CLIP[layout.size]
    rows = [
        ("ক্রমিক নম্বর", bn_digits("APP-2026-000001")),
        ("ই-রিকশা নিবন্ধন নম্বর", f"{city.get_city().plate_bn}-ক-০৭-০০০০১"),
        ("যানবাহনের ধরণ", f"{VEHICLE_TYPE_BN} ({bn_digits(4)} আসন)"),
        ("নাম", _clip(long_name, clip["name"]) if compact else long_name),
        ("পিতার নাম", "নমুনা পিতা"),
        ("মাতার নাম", "নমুনা মাতা"),
        ("জাতীয় পরিচয়পত্র (এনআইডি)", bn_digits("1234567890")),
        ("ওয়ার্ড", bn_digits(7)),
        ("ঠিকানা", _clip("নমুনা ঠিকানা, ঢাকা", clip["address"])),
    ]
    sample = {
        "registration": today.replace(year=today.year + 12),
        "renewal": today.replace(year=today.year + 1),
        "fitness": today.replace(year=today.year + 1),
    }
    dates = [
        {
            "label": card_settings.DATE_LABELS_BN[k],
            "gregorian": bangla_calendar.format_gregorian_bn(sample[k]),
            "bangla": bangla_calendar.format_date_bn(sample[k]),
        }
        for k in layout.show_dates
    ]
    rules_html = card_settings.sanitise_rules(
        rules if rules is not None else card_settings.get_rules()
    )
    context = _context(
        layout,
        rows=rows,
        photo=_blank_photo(),
        qr_uri=documents.sample_qr(),
        dates=dates,
        rules_html=rules_html,
    )
    return core_pdf.render_bytes("pdf/card.html", context)


def _blank_photo() -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 30 38"><rect width="30" height="38" '
        'fill="#dde"/><circle cx="15" cy="14" r="6" fill="#99a"/>'
        '<path d="M4 38c0-9 5-13 11-13s11 4 11 13z" fill="#99a"/></svg>'
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
