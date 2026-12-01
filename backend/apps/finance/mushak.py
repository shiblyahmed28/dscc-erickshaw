"""Mushak-6.3 tax invoices and the VAT reports built on them (R4.2, ADR-R-009, ADR-R-019).

* One Mushak-6.3 per paid invoice that carries VAT. The serial comes from ``core_number_sequence``
  in the transaction that marks the invoice paid (``on_invoice_paid`` is a paid hook, which
  ``invoices._settle`` calls inside that transaction), so the sequence has no gaps and a rolled
  back payment gives its number back. A row is never deleted; a cancelled one keeps its serial.
* The PDF is made after the commit and can be regenerated with the same serial (for example after
  the BIN was entered).
* Supplier details (BIN, name, address) are settings, never constants: the BIN is empty until DSCC
  provides it and the PDF then carries a "BIN pending" watermark.
"""

import base64
import csv
import io
import logging
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Count, DecimalField, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone

from apps.core import audit, city, numbering, pdf, pii, settings_store, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.iam import signatory
from apps.iam.scoping import scope_queryset

from . import documents, selectors
from .enums import InvoiceStatus, MushakStatus, RefundStatus
from .models import Invoice, Mushak63, Refund

logger = logging.getLogger(__name__)

VIEW = "finance.mushak_view"
CANCEL = "finance.mushak_cancel"
GROUP = "mushak"
_BN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
ZERO = Decimal("0")
_MONEY = DecimalField(max_digits=14, decimal_places=2)

# ------------------------------------------------------------------ settings (BIN, supplier)


def _default(code: str) -> str:
    """The supplier is the city corporation unless the tax page says otherwise (X2.5)."""
    c = city.get_city()
    return {
        "DSCC_BIN": "",
        "MUSHAK_SUPPLIER_NAME_BN": c.name_bn,
        "MUSHAK_SUPPLIER_NAME_EN": c.name_en,
        "MUSHAK_SUPPLIER_ADDRESS_BN": c.address_bn,
        "MUSHAK_SUPPLIER_ADDRESS_EN": c.address_en,
    }[code]


FIELDS = {
    "bin": "DSCC_BIN",
    "supplier_name_bn": "MUSHAK_SUPPLIER_NAME_BN",
    "supplier_name_en": "MUSHAK_SUPPLIER_NAME_EN",
    "supplier_address_bn": "MUSHAK_SUPPLIER_ADDRESS_BN",
    "supplier_address_en": "MUSHAK_SUPPLIER_ADDRESS_EN",
}


def _setting(code: str) -> str:
    row = settings_store.row(code)
    if row is not None and "v" in row.value:
        return str(row.value["v"])
    return _default(code)


def get_settings() -> dict[str, str]:
    return {key: _setting(code) for key, code in FIELDS.items()}


def normalise_bin(raw: str) -> str:
    """Digits only (hyphens and spaces dropped); empty is allowed (the BIN is pending). A BIN has 9
    to 13 digits."""
    text = "".join(ch for ch in str(raw) if ch not in "- ").strip()
    if not text:
        return ""
    if not text.isdigit() or not 9 <= len(text) <= 13:
        raise BusinessRuleError.from_code("BIN_INVALID")
    return text


def save_settings(*, actor: Any, data: dict[str, Any], request: Any = None) -> dict[str, str]:
    before = get_settings()
    values = {k: str(v).strip() for k, v in data.items() if k in FIELDS}
    if "bin" in values:
        values["bin"] = normalise_bin(values["bin"])
    for key in ("supplier_name_bn", "supplier_name_en"):
        if key in values and not values[key]:
            raise BusinessRuleError.from_code("VALIDATION")
    with transaction.atomic():
        for key, value in values.items():
            settings_store.save_current(
                FIELDS[key], {"v": value}, group=GROUP, actor=actor, reason="Settings → VAT and Tax"
            )
        after = get_settings()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="finance.mushak_settings",
            entity_id="settings",
            before=before,
            after=after,
            request=request,
        )
    return after


# ------------------------------------------------------------------ serial


def fiscal_year(day: date) -> str:
    """The Bangladesh fiscal year (1 July to 30 June) of ``day``: ``2026-27``."""
    start = day.year if day.month >= 7 else day.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def bn(value: Any) -> str:
    return str(value).translate(_BN)


def format_serial(fy: str, seq: int, payee_code: str = "DSCC") -> str:
    """DSCC's serial keeps its format; another payee's carries its code so serials never repeat."""
    mark = "" if payee_code == "DSCC" else f"{payee_code}-"
    return f"৬.৩-{mark}{bn(fy)}-{bn(f'{seq:07d}')}"


def sequence_key(payee_code: str, fy: str) -> str:
    """One number sequence per payee and fiscal year (DSCC's keeps the key it always had)."""
    return f"MUSHAK63-{fy}" if payee_code == "DSCC" else f"MUSHAK63-{payee_code}-{fy}"


def supplier_for(payee: Any) -> dict[str, str]:
    """The supplier printed on a Mushak: DSCC from the VAT and Tax settings, any other payee from
    its own row (its BIN is pending until DSCC gives it)."""
    if payee.code == "DSCC":
        return get_settings()
    return {
        "bin": payee.bin_number,
        "supplier_name_bn": payee.name_bn,
        "supplier_name_en": payee.name_en,
        "supplier_address_bn": "",
        "supplier_address_en": "",
    }


# --------------------------------------------------------- issue (inside the paid transaction)


def _zone_of(invoice: Invoice) -> Any:
    if invoice.registration is not None:
        return invoice.registration.op_zone_id
    if invoice.application is not None:
        return invoice.application.op_zone_id
    return None


def on_invoice_paid(invoice: Invoice) -> None:
    """Paid hook: a fully paid invoice that carries VAT gets its Mushak-6.3 (once)."""
    if invoice.status != InvoiceStatus.PAID or Decimal(invoice.vat_total) <= 0:
        return
    issue(invoice)


def on_invoice_reversed(invoice: Invoice) -> None:
    """Reversed hook: the invoice is no longer paid, so its Mushak-6.3 is cancelled with the
    reason (the serial stays in the sequence). A later payment gets a fresh serial."""
    if invoice.status == InvoiceStatus.PAID:
        return
    row = Mushak63.objects.filter(invoice=invoice, status=MushakStatus.ISSUED).first()
    if row is not None:
        cancel(actor=invoice.updated_by, mushak=row, reason="Payment reversed")


def issue(invoice: Invoice, *, actor: Any = None) -> Mushak63:
    """The Mushak-6.3 of ``invoice``; the existing one when there already is one (idempotent). Must
    run inside the transaction that marks the invoice paid (the serial is allocated there)."""
    existing = Mushak63.objects.filter(invoice=invoice).first()
    if existing is not None:
        return existing
    now = timezone.now()
    fy = fiscal_year(timezone.localdate(now))
    payee = invoice.payee
    seq = numbering.next_value(sequence_key(payee.code, fy))
    row = Mushak63(
        invoice=invoice,
        payee=payee,
        serial=format_serial(fy, seq, payee.code),
        fiscal_year=fy,
        seq=seq,
        issued_at=now,
        base_amount=invoice.subtotal,
        vat_amount=invoice.vat_total,
        tax_amount=invoice.tax_total,
        total_amount=Decimal(invoice.subtotal)
        + Decimal(invoice.vat_total)
        + Decimal(invoice.tax_total),
        op_zone_id=_zone_of(invoice),
    )
    row.stamp(actor if getattr(actor, "pk", None) else None)
    row.save()
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.CREATE,
        entity="finance.mushak63",
        entity_id=row.pk,
        after={
            "serial": row.serial,
            "payee": payee.code,
            "invoice_no": invoice.invoice_no,
            "vat": str(row.vat_amount),
        },
    )
    transaction.on_commit(lambda: _pdf_after_commit(row.pk))
    return row


def _pdf_after_commit(pk: Any) -> None:
    """A failed PDF must never undo a payment: log it, the register can regenerate it."""
    try:
        generate_pdf(Mushak63.objects.get(pk=pk))
    except Exception:
        logger.exception("Mushak-6.3 PDF failed for %s", pk)


# ------------------------------------------------------------------ cancel and regenerate


def cancel(*, actor: Any, mushak: Mushak63, reason: str, request: Any = None) -> Mushak63:
    """Cancel a Mushak-6.3. The serial stays in the sequence with its reason and status."""
    reason = (reason or "").strip()
    if not reason:
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        locked = Mushak63.objects.select_for_update().get(pk=mushak.pk)
        if locked.status == MushakStatus.CANCELLED:
            raise BusinessRuleError.from_code("MUSHAK_ALREADY_CANCELLED")
        locked.status = MushakStatus.CANCELLED
        locked.cancel_reason = reason
        locked.cancelled_at = timezone.now()
        locked.cancelled_by = actor
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.CANCEL,
            entity="finance.mushak63",
            entity_id=locked.pk,
            before={"status": MushakStatus.ISSUED},
            after={"status": MushakStatus.CANCELLED, "serial": locked.serial, "reason": reason},
            request=request,
        )
        transaction.on_commit(lambda: _pdf_after_commit(locked.pk))
    return locked


# ------------------------------------------------------------------ the PDF


def _signature_uri(info: dict[str, Any] | None) -> str:
    file_id = (info or {}).get("signature_file")
    file = File.objects.filter(pk=file_id).first() if file_id else None
    if file is None:
        return ""
    try:
        data = storage.read_object(file.object_key, max_bytes=2 * 1024 * 1024)
    except Exception:
        logger.warning("signature image unreadable for Mushak-6.3")
        return ""
    return f"data:{file.mime_type};base64,{base64.b64encode(data).decode()}"


def _context(mushak: Mushak63, cfg: dict[str, str]) -> dict[str, Any]:
    invoice = mushak.invoice
    payer = invoice.payer_person
    sign = signatory.resolve("mushak")
    ref = ""
    if invoice.registration is not None:
        ref = invoice.registration.registration_no
    elif invoice.application is not None:
        ref = invoice.application.application_no
    lines = []
    for line in invoice.lines.all():
        base = line.base_amount
        lines.append(
            {
                "bn": line.description_bn,
                "en": line.description_en,
                "qty_bn": bn(line.quantity),
                "unit_bn": documents.money_bn(line.unit_amount),
                "base_bn": documents.money_bn(base),
                "rate_bn": bn(f"{Decimal(line.vat_rate).normalize():f}") + "%",
                "vat_bn": documents.money_bn(line.vat_amount),
                "tax_bn": documents.money_bn(line.tax_amount),
                "total_bn": documents.money_bn(line.line_total),
            }
        )
    issued = timezone.localtime(mushak.issued_at)
    return {
        "serial": mushak.serial,
        "cancelled": mushak.status == MushakStatus.CANCELLED,
        "cancel_reason": mushak.cancel_reason,
        "bin_pending": not cfg["bin"],
        "supplier": {
            "name_bn": cfg["supplier_name_bn"],
            "name_en": cfg["supplier_name_en"],
            "address_bn": cfg["supplier_address_bn"],
            "address_en": cfg["supplier_address_en"],
            "bin": bn(cfg["bin"]) if cfg["bin"] else "",
        },
        "buyer": {
            "name_bn": payer.name_bn if payer else "",
            "name_en": payer.name_en if payer else "",
            "address_bn": (payer.present_address if payer else "") or "",
            "nid": pii.plain_nid(payer) if payer else "",
        },
        "invoice_no": invoice.invoice_no,
        "subject_ref": ref,
        "issued_date_bn": documents.date_bn(issued.date()),
        "issued_time_bn": bn(issued.strftime("%H:%M")),
        "lines": lines,
        "show_tax": bool(mushak.tax_amount > 0 or invoice.show_tax),
        "base_bn": documents.money_bn(mushak.base_amount),
        "vat_bn": documents.money_bn(mushak.vat_amount),
        "tax_bn": documents.money_bn(mushak.tax_amount),
        "total_bn": documents.money_bn(mushak.total_amount),
        "total_en": documents.money_en(mushak.total_amount),
        "words_bn": documents.amount_in_words_bn(mushak.total_amount),
        "words_en": documents.amount_in_words_en(mushak.total_amount),
        "signatory": {
            **(sign or {}),
            "signature_uri": _signature_uri(sign),
        }
        if sign
        else None,
    }


def generate_pdf(mushak: Mushak63, *, actor: Any = None) -> Mushak63:
    """(Re)make the PDF from the stored amounts and the settings now in force; the serial and the
    amounts never change. The latest BIN is recorded on the row."""
    cfg = supplier_for(mushak.payee)
    row = Mushak63.objects.select_related(
        "invoice", "invoice__payer_person", "invoice__registration", "invoice__application"
    ).get(pk=mushak.pk)
    file = pdf.render(
        "pdf/mushak63.html",
        _context(row, cfg),
        actor=actor if getattr(actor, "pk", None) else None,
        name=f"mushak63-{row.fiscal_year}-{row.seq:07d}.pdf",
        app="finance",
    )
    row.pdf = file
    row.pdf_generated_at = timezone.now()
    row.supplier_bin = cfg["bin"]
    row.save(update_fields=["pdf", "pdf_generated_at", "supplier_bin", "updated_at"])
    return row


def pdf_link(
    mushak: Mushak63, *, actor: Any, request: Any = None, remake: bool = True
) -> dict[str, Any]:
    """A short-lived link to the PDF (made now if it is missing or the BIN has changed)."""
    row = mushak
    if row.pdf_id is None or (remake and row.supplier_bin != supplier_for(row.payee)["bin"]):
        row = generate_pdf(row, actor=actor)
    file = row.pdf
    assert file is not None  # noqa: S101 (generate_pdf just set it)
    url, expires = storage.presign_get(file.object_key, file.original_name)
    audit.record(
        actor=actor,
        action=AuditAction.EXPORT,
        entity="finance.mushak63",
        entity_id=row.pk,
        after={"document": "mushak63_pdf", "serial": row.serial},
        request=request,
    )
    return {"url": url, "expires_at": expires.isoformat(), "serial": row.serial}


# ------------------------------------------------------------------ register and VAT summary


def register_queryset(
    user: Any, params: dict[str, str], *, permission: str = VIEW
) -> QuerySet[Mushak63]:
    """The Mushak-6.3 register a user may see (their zones), with the filters of the page."""
    qs = Mushak63.objects.select_related(
        "invoice", "invoice__payer_person", "op_zone", "cancelled_by"
    ).prefetch_related("invoice__lines")
    qs = scope_queryset(qs, user, permission, scope_field="op_zone_id")
    qs = selectors.payee_scope(user, qs)  # the Police organisation sees the treasury's only
    if params.get("date_from"):
        qs = qs.filter(issued_at__date__gte=date.fromisoformat(params["date_from"]))
    if params.get("date_to"):
        qs = qs.filter(issued_at__date__lte=date.fromisoformat(params["date_to"]))
    if params.get("fee"):
        qs = qs.filter(invoice__lines__code=params["fee"]).distinct()
    if params.get("zone"):
        qs = qs.filter(op_zone__pk=params["zone"])
    if params.get("status"):
        qs = qs.filter(status=params["status"])
    if params.get("search"):
        term = params["search"].strip()
        qs = qs.filter(Q(serial__icontains=term) | Q(invoice__invoice_no__icontains=term))
    return qs


def _sum(field: str) -> Any:
    return Coalesce(Sum(field), Value(ZERO, output_field=_MONEY))


def _refund_vat(user: Any, *, date_from: date | None, date_to: date | None) -> Decimal:
    """A cancelled document's VAT is not in the totals, so its refunds are not taken off; nor is a
    refunded overpayment, which never had VAT counted."""
    issued = register_queryset(user, {}).filter(status=MushakStatus.ISSUED)
    qs = Refund.objects.filter(
        status=RefundStatus.PAID_OUT, invoice_id__in=issued.values("invoice_id")
    ).exclude(payment__failure_code="OVERPAYMENT")
    if date_from:
        qs = qs.filter(paid_out_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(paid_out_at__date__lte=date_to)
    return Decimal(qs.aggregate(v=_sum("vat_amount"))["v"])


def vat_summary(
    user: Any, *, date_from: date | None, date_to: date | None, group: str = "month"
) -> dict[str, Any]:
    """Period totals of the register: base, VAT, Tax and the net. Cancelled documents are counted
    apart. ``refund_vat`` is the VAT of refunds paid out in the period (by payout date) on
    invoices whose document the user may see and which still stands (X1.4); ``net_vat`` is the
    VAT less it."""
    params: dict[str, str] = {}
    if date_from:
        params["date_from"] = date_from.isoformat()
    if date_to:
        params["date_to"] = date_to.isoformat()
    qs = register_queryset(user, params)
    live = qs.filter(status=MushakStatus.ISSUED)
    totals = live.aggregate(
        count=Count("id"),
        base=_sum("base_amount"),
        vat=_sum("vat_amount"),
        tax=_sum("tax_amount"),
        total=_sum("total_amount"),
    )
    cancelled = qs.filter(status=MushakStatus.CANCELLED).aggregate(
        count=Count("id"), vat=_sum("vat_amount")
    )
    refund_vat = _refund_vat(user, date_from=date_from, date_to=date_to)
    rows = (
        live.annotate(period=TruncMonth("issued_at", tzinfo=timezone.get_current_timezone()))
        .values("period")
        .annotate(
            count=Count("id"),
            base=_sum("base_amount"),
            vat=_sum("vat_amount"),
            tax=_sum("tax_amount"),
            total=_sum("total_amount"),
        )
        .order_by("period")
    )
    periods: list[dict[str, Any]] = []
    for r in rows:
        key = fiscal_year(r["period"].date()) if group == "fy" else r["period"].strftime("%Y-%m")
        if periods and periods[-1]["period"] == key:
            for f in ("count", "base", "vat", "tax", "total"):
                periods[-1][f] += r[f]
        else:
            periods.append(
                {"period": key, **{f: r[f] for f in ("count", "base", "vat", "tax", "total")}}
            )
    by_fee = (
        live.values("invoice__lines__code")
        .annotate(vat=_sum("invoice__lines__vat_amount"))
        .order_by("invoice__lines__code")
    )
    return {
        "group": group,
        "from": date_from.isoformat() if date_from else None,
        "to": date_to.isoformat() if date_to else None,
        "documents": totals["count"],
        "base": f"{totals['base']:.2f}",
        "vat": f"{totals['vat']:.2f}",
        "tax": f"{totals['tax']:.2f}",
        "total": f"{totals['total']:.2f}",
        "refund_vat": f"{refund_vat:.2f}",
        "net_vat": f"{Decimal(totals['vat']) - refund_vat:.2f}",
        "cancelled_documents": cancelled["count"],
        "cancelled_vat": f"{cancelled['vat']:.2f}",
        "periods": [
            {k: (f"{v:.2f}" if isinstance(v, Decimal) else v) for k, v in p.items()}
            for p in periods
        ],
        "by_fee": [{"code": r["invoice__lines__code"], "vat": f"{r['vat']:.2f}"} for r in by_fee],
    }


# ------------------------------------------------------------------ exports

COLUMNS = (
    "serial", "issued_at", "status", "invoice_no", "payer", "zone", "fees", "base", "vat", "tax",
    "total", "cancel_reason",
)  # fmt: skip


def export_rows(qs: QuerySet[Mushak63]) -> list[list[str]]:
    out = []
    for m in qs:
        payer = m.invoice.payer_person
        out.append(
            [
                m.serial,
                timezone.localtime(m.issued_at).strftime("%Y-%m-%d %H:%M"),
                m.status,
                m.invoice.invoice_no,
                (payer.name_en or payer.name_bn) if payer else "",
                m.op_zone.code if m.op_zone else "",
                " ".join(line.code for line in m.invoice.lines.all()),
                f"{m.base_amount:.2f}",
                f"{m.vat_amount:.2f}",
                f"{m.tax_amount:.2f}",
                f"{m.total_amount:.2f}",
                m.cancel_reason,
            ]
        )
    return out


def _safe(cell: str) -> str:
    """Spreadsheet formula guard: a text cell starting with = + - @ is not evaluated."""
    return "'" + cell if cell[:1] in ("=", "+", "-", "@", "\t", "\r") else cell


def export_csv(qs: QuerySet[Mushak63]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(COLUMNS)
    for row in export_rows(qs):
        writer.writerow([_safe(c) for c in row])
    return "﻿" + buf.getvalue()  # a BOM so Excel reads the Bangla names as UTF-8


def export_xlsx(qs: QuerySet[Mushak63]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    wb = Workbook()
    ws = wb.active
    if ws is None:
        raise RuntimeError("no active sheet")
    ws.title = "mushak63"
    ws.append(list(COLUMNS))
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in export_rows(qs):
        ws.append([_safe(c) for c in row])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
