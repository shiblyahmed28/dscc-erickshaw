# ruff: noqa: RUF001
"""Printing the licence plate (R5.2, R-D15, R-D27b).

A plate may be printed only when the registration is ACTIVE, no invoice of the current renewal
cycle is open and, for a reprint, one paid invoice carrying a ``PLATE_PRINT`` line is not used yet.
The first plate of a registration is free (W7.2), and so is one reprint after a service changed what
it shows (``SERVICE_DOCS_FREE``); the registration card works the same way with ``CARD_PRINT``.
If the fee is not configured it is not asked for. Every print is stored in
``fleet_document_print``; the plate is not made before this check passes. Lives in ``workflow``
because it reads compliance cycles and finance invoices, which sit above ``fleet``.
"""

import base64
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.compliance import selectors as compliance_selectors
from apps.compliance.models import AnnualCycle
from apps.core import audit, bangla_calendar, city, photos, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits
from apps.core.models import File
from apps.finance import invoices
from apps.finance.enums import OPEN_INVOICE_STATUSES, FeeCode, InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet import documents, plate_settings
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import DocumentPrintType, RegistrationStatus
from apps.fleet.models import DocumentPrint, Registration
from apps.geo.models import OpZone
from apps.iam import signatory

from . import blocks
from .enums import ApplicationType, Decision

MAX_SIGNATURE_BYTES = 5 * 1024 * 1024  # the upload limit


@dataclass(frozen=True)
class PrintKind:
    """What is printed: the document type, the fee that pays for it and the error-code prefix."""

    doc_type: str
    fee: str
    prefix: str


PLATE = PrintKind(DocumentPrintType.PLATE, str(FeeCode.PLATE_PRINT), "PLATE")
CARD = PrintKind(DocumentPrintType.CARD, str(FeeCode.CARD_PRINT), "CARD")


def current_cycle(registration: Registration, today: date) -> AnnualCycle | None:
    """The cycle whose period holds ``today`` (else the latest one that has started)."""
    cycles = AnnualCycle.objects.filter(registration=registration)
    return (
        cycles.filter(period_start__lte=today, period_end__gte=today).first()
        or cycles.filter(period_start__lte=today).order_by("-cycle_no").first()
        or cycles.order_by("cycle_no").first()
    )


def _cycle_invoices(registration: Registration, cycle: AnnualCycle | None) -> QuerySet[Invoice]:
    """Invoices that belong to the cycle: the registration's own invoices issued in its period,
    the cycle's renewal invoice, and (cycle 1) the application's invoices from before issue.
    Traffic fines are not among them: whether an unpaid fine stops anything is the police
    setting's decision (``_fine_blocks``), and it may be somebody else's fine."""
    scope = Q(registration=registration)
    if registration.application_id:
        scope |= Q(application_id=registration.application_id)
    qs = (
        Invoice.objects.filter(scope)
        .exclude(status__in=[InvoiceStatus.CANCELLED, InvoiceStatus.REFUNDED])
        .exclude(kind=InvoiceKind.FINE)
    )
    if cycle is None:
        return qs
    in_period = Q(issue_date__gte=cycle.period_start, issue_date__lte=cycle.period_end)
    owned = Q(pk=cycle.invoice_id) if cycle.invoice_id else Q(pk__in=[])
    if cycle.cycle_no == 1:
        in_period |= Q(issue_date__lt=cycle.period_start)
    return qs.filter(in_period | owned)


def _fine_blocks(registration: Registration) -> bool:
    """An unpaid fine on the vehicle stops printing, when ``ENF_UNPAID_FINE_BLOCKS_SERVICES``
    is on (X4.1; the check is registered by enforcement)."""
    try:
        blocks.require_clear(actor=None, vehicle=registration.vehicle)
    except BusinessRuleError:
        return True
    return False


def _fee_invoices(registration: Registration, kind: PrintKind) -> QuerySet[Invoice]:
    """Invoices carrying the kind's print-fee line (``PLATE_PRINT`` / ``CARD_PRINT``): the
    registration invoice and each renewal invoice include both (R4.1); a reprint gets its own."""
    scope = Q(registration=registration)
    if registration.application_id:
        scope |= Q(application_id=registration.application_id)
    return (
        Invoice.objects.filter(scope, lines__code=kind.fee)
        .exclude(status__in=[InvoiceStatus.CANCELLED, InvoiceStatus.REFUNDED])
        .distinct()
    )


def _fee_required(registration: Registration, today: date, kind: PrintKind) -> bool:
    """The first plate and the first card of a registration are free (W7.2, REVISION_W §2 step
    11); only a reprint pays the print fee, and only when the fee is configured."""
    last = (
        DocumentPrint.objects.filter(registration=registration, doc_type=kind.doc_type)
        .order_by("-printed_at")
        .first()
    )
    if last is None:
        return False
    if settings_store.get_value("SERVICE_DOCS_FREE") and _changed_since(registration, kind, last):
        return False
    return invoices.billable(kind.fee, on=today)


def _changed_since(registration: Registration, kind: PrintKind, last: DocumentPrint) -> bool:
    """Did a service change what this document shows after it was last printed? A new number
    changes the plate and the card; new owner data or a new owner changes the card. One free
    reprint per change: the next print is newer than the change."""
    if registration.number_history.filter(at__gt=last.printed_at).exists():
        return True
    if kind.doc_type != CARD.doc_type:
        return False
    from .models import Application

    return Application.objects.filter(
        registration_id=registration.pk,
        type__in=(ApplicationType.OWNER_CHANGE, ApplicationType.TRANSFER),
        decision=Decision.APPROVED,
        decided_at__gt=last.printed_at,
    ).exists()


def _unused_paid_fee(registration: Registration, kind: PrintKind) -> Invoice | None:
    used = DocumentPrint.objects.filter(doc_type=kind.doc_type, invoice__isnull=False)
    return (
        _fee_invoices(registration, kind)
        .filter(status=InvoiceStatus.PAID)
        .exclude(pk__in=used.values("invoice_id"))
        .order_by("paid_at")
        .first()
    )


def _open_fee_invoice(registration: Registration, kind: PrintKind) -> Invoice | None:
    return _fee_invoices(registration, kind).filter(status__in=OPEN_INVOICE_STATUSES).first()


def status(
    registration: Registration, today: date | None = None, kind: PrintKind = PLATE
) -> dict[str, Any]:
    """Can this registration's plate be printed now, and if not, what is missing?

    ``reasons`` are catalogue error codes (``PLATE_NOT_ACTIVE``, ``PLATE_UNPAID_INVOICES``,
    ``PLATE_FEE_REQUIRED``, ``PLATE_NO_QR``, ``PLATE_NO_SIGNATORY``);
    ``can_create_fee_invoice`` tells the UI to offer the button.
    """
    day = today or timezone.localdate()
    cycle = current_cycle(registration, day)
    reasons: list[str] = []
    unpaid: list[Invoice] = []
    if registration.status != RegistrationStatus.ACTIVE:
        reasons.append(f"{kind.prefix}_NOT_ACTIVE")
    unpaid = list(_cycle_invoices(registration, cycle).filter(status__in=OPEN_INVOICE_STATUSES))
    if unpaid:
        reasons.append(f"{kind.prefix}_UNPAID_INVOICES")
    if _fine_blocks(registration):
        reasons.append(f"{kind.prefix}_UNPAID_FINE")
    fee_required = _fee_required(registration, day, kind)
    open_fee = _open_fee_invoice(registration, kind)
    paid_fee = _unused_paid_fee(registration, kind)
    if fee_required and paid_fee is None:
        reasons.append(f"{kind.prefix}_FEE_REQUIRED")
    # what the print itself would refuse: the officer is told before pressing the button
    if kind is PLATE and documents.live_token(registration) is None:
        reasons.append("PLATE_NO_QR")
    if signatory.resolve(kind.prefix.lower()) is None:
        reasons.append(f"{kind.prefix}_NO_SIGNATORY")
    return {
        "can_print": not reasons,
        "reasons": reasons,
        "cycle_no": cycle.cycle_no if cycle else 1,
        "unpaid_invoices": [i.invoice_no for i in unpaid],
        "fee_required": fee_required,
        "fee_paid": paid_fee is not None,
        "open_fee_invoice": (
            {"id": str(open_fee.pk), "invoice_no": open_fee.invoice_no} if open_fee else None
        ),
        "can_create_fee_invoice": (
            fee_required
            and paid_fee is None
            and open_fee is None
            and registration.status == RegistrationStatus.ACTIVE
        ),
        "last_print": _describe(
            registration.document_prints.filter(doc_type=kind.doc_type).first()
        ),
    }


def _describe(row: DocumentPrint | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": str(row.pk),
        "cycle_no": row.cycle_no,
        "printed_at": row.printed_at.isoformat(),
        "invoice_no": row.invoice.invoice_no if row.invoice else "",
    }


def create_fee_invoice(
    *, actor: Any, registration: Registration, request: Any = None, kind: PrintKind = PLATE
) -> Invoice:
    """The invoice for the next print of ``kind`` (fee from the fee table, VAT on top)."""
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        if reg.status != RegistrationStatus.ACTIVE:
            raise BusinessRuleError.from_code(f"{kind.prefix}_NOT_ACTIVE")
        open_fee = _open_fee_invoice(reg, kind)
        if open_fee is not None:
            raise BusinessRuleError.from_code(
                f"{kind.prefix}_FEE_INVOICE_OPEN", invoice=open_fee.invoice_no
            )
        owner = fleet_selectors.current_owner(reg.vehicle)
        return invoices.create_invoice(
            actor=actor,
            kind=InvoiceKind.MANUAL,
            lines=[(kind.fee, 1)],
            payer_person=owner.person if owner else reg.owner_person,
            registration=reg,
            note=f"{kind.doc_type.title()} print {reg.registration_no}",
            request=request,
        )


def check_gate(registration: Registration, kind: PrintKind, today: date) -> dict[str, Any]:
    """The status of a locked registration, or the first missing condition as an error."""
    state = status(registration, today, kind)
    if not state["can_print"]:
        raise BusinessRuleError.from_code(
            state["reasons"][0], invoices=", ".join(state["unpaid_invoices"]) or "-"
        )
    return state


def record_print(
    *,
    actor: Any,
    registration: Registration,
    kind: PrintKind,
    state: dict[str, Any],
    file: File,
    snapshot: dict[str, Any],
    request: Any = None,
) -> DocumentPrint:
    """Store the print, use one paid fee invoice (when a fee applies) and audit it."""
    fee = _unused_paid_fee(registration, kind) if state["fee_required"] else None
    row = DocumentPrint(
        registration=registration,
        doc_type=kind.doc_type,
        cycle_no=state["cycle_no"],
        invoice=fee,
        file=file,
        settings_snapshot=snapshot,
    )
    row.stamp(actor)
    row.save()
    audit.record(
        actor=actor,
        action=AuditAction.EXPORT,
        entity="fleet.document_print",
        entity_id=row.pk,
        after={
            "document": kind.doc_type.lower(),
            "registration_no": registration.registration_no,
            "cycle_no": row.cycle_no,
            "invoice_no": fee.invoice_no if fee else "",
        },
        request=request,
    )
    return row


def _signature_uri(info: dict[str, Any] | None) -> str:
    if not info or not info.get("signature_file"):
        return ""
    file = File.objects.filter(pk=info["signature_file"]).first()
    if file is None:
        return ""
    try:  # read whole or not at all: a cut picture printed as a grey box before (X17)
        data = photos.read_image(file, max_bytes=MAX_SIGNATURE_BYTES)
    except photos.PhotoStoreDown:
        raise BusinessRuleError.from_code(photos.STORE_DOWN, status=503) from None
    except photos.PhotoUnreadable as exc:
        raise BusinessRuleError.from_code("SIGNATURE_UNREADABLE") from exc
    return f"data:{file.mime_type};base64,{base64.b64encode(data).decode()}"


def _date_lines(
    registration: Registration, layout: plate_settings.PlateLayout, cycle: AnnualCycle | None
) -> list[dict[str, str]]:
    wanted: dict[str, date | None] = {
        "registration": registration.valid_until,
        "renewal": cycle.period_end if cycle else None,
        "fitness": None,
    }
    if "fitness" in layout.show_dates:
        cert = compliance_selectors.valid_certificate(registration.vehicle)
        wanted["fitness"] = cert.valid_until if cert else None
    rows = []
    for key in layout.show_dates:
        day = wanted[key]
        if day is None:
            continue
        rows.append(
            {
                "key": key,
                "label": plate_settings.DATE_LABELS_BN[key],
                "gregorian": bangla_calendar.format_gregorian_bn(day),
                "bangla": bangla_calendar.format_date_bn(day),
            }
        )
    return rows


def _application_no(registration: Registration) -> str:
    from apps.workflow.models import Application

    app = (
        Application.objects.filter(pk=registration.application_id).first()
        if registration.application_id
        else None
    )
    return bn_digits(app.application_no) if app else ""


def _context(
    layout: plate_settings.PlateLayout,
    *,
    registration_no_bn: str,
    qr: str,
    application_no: str,
    dates: list[dict[str, str]],
    zone_colour: str = "",
) -> dict[str, Any]:
    sign = signatory.resolve("plate")
    return documents.plate_context(
        layout,
        registration_no_bn=registration_no_bn,
        qr=qr,
        application_no=application_no,
        dates=dates,
        signatory=sign,
        signature_uri=_signature_uri(sign),
        zone_colour=zone_colour,
    )


def render_context(
    registration: Registration,
    layout: plate_settings.PlateLayout,
    *,
    today: date | None = None,
) -> dict[str, Any]:
    day = today or timezone.localdate()
    return _context(
        layout,
        registration_no_bn=registration.plate_no_bn,
        qr=documents.qr_data_uri(registration),
        application_no=_application_no(registration),
        dates=_date_lines(registration, layout, current_cycle(registration, day)),
        zone_colour=registration.op_zone.colour_hex,
    )


def print_plate(*, actor: Any, registration: Registration, request: Any = None) -> DocumentPrint:
    """Check the gate, use one paid print-fee invoice, make the PDF and record the print."""
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        today = timezone.localdate()
        state = check_gate(reg, PLATE, today)
        if documents.live_token(reg) is None:
            raise BusinessRuleError.from_code("PLATE_NO_QR")
        layout = plate_settings.get_layout()
        context = render_context(reg, layout, today=today)
        if context["signatory"] is None:
            raise BusinessRuleError.from_code("PLATE_NO_SIGNATORY")
        file = documents.render_plate(
            context, actor=actor, name=f"plate-{reg.registration_no}-c{state['cycle_no']}.pdf"
        )
        return record_print(
            actor=actor,
            registration=reg,
            kind=PLATE,
            state=state,
            file=file,
            snapshot={
                "background": layout.background,
                "size": layout.size,
                "size_mm": list(layout.size_mm),
                "vehicle_label": layout.vehicle_label,
                "template": documents.plate_template(),
                "dates": [d["key"] for d in context["dates"]],
            },
            request=request,
        )


def preview_pdf(*, layout: plate_settings.PlateLayout) -> bytes:
    """A sample plate PDF with the given (unsaved) settings; nothing is stored or charged."""
    from apps.core import pdf

    today = timezone.localdate()
    sample = {
        "registration": today.replace(year=today.year + 12),
        "renewal": today.replace(year=today.year + 1),
        "fitness": today.replace(year=today.year + 1),
    }
    dates = [
        {
            "key": k,
            "label": plate_settings.DATE_LABELS_BN[k],
            "gregorian": bangla_calendar.format_gregorian_bn(sample[k]),
            "bangla": bangla_calendar.format_date_bn(sample[k]),
        }
        for k in layout.show_dates
    ]
    context = _context(
        layout,
        registration_no_bn=f"{city.get_city().plate_bn}-ক-০৭-০০০০১",
        qr=documents.sample_qr(),
        application_no="নমুনা",
        dates=dates,
        zone_colour=OpZone.objects.filter(is_active=True)
        .values_list("colour_hex", flat=True)
        .first()
        or layout.background,
    )
    return pdf.render_bytes(documents.PLATE_TEMPLATES[documents.plate_template()], context)
