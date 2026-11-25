"""Revenue for the reports (Q11). **Interim (P4.2 is not built yet):** there are no payment rows, so
revenue is read from paid invoices: the total is the sum of ``paid_total`` by ``paid_at`` day, by
channel the invoice's ``paid_channel``, by fee the lines of fully PAID invoices (the part-paid
remainder shows as ``UNALLOCATED``), by zone the zone of its registration or application. When
P4.2 adds ``finance_payment`` only this module changes (and the revenue columns of
``rpt_kpi_daily``)."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, F, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce

from apps.finance import selectors as finance_selectors
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Invoice, InvoiceLine
from apps.reports.filters import Filters

from .scope import zone_scope

SOURCE = {
    "bn": "চালানের পরিশোধিত অঙ্ক (অন্তর্বর্তী: পেমেন্ট চ্যানেল তৈরি হওয়া পর্যন্ত)",
    "en": "Paid amounts on invoices (interim until payment channels exist, P4.2)",
}
_ZERO = Value(Decimal("0"), output_field=DecimalField(max_digits=14, decimal_places=2))
PAID = (InvoiceStatus.PAID, InvoiceStatus.PARTIAL)


def paid_invoices(user: Any, f: Filters) -> QuerySet[Invoice]:
    """Invoices paid in the period inside the user's zones (and the filters' zones)."""
    qs = Invoice.objects.filter(
        status__in=PAID, paid_at__gte=f.start_dt, paid_at__lt=f.end_dt
    ).select_related("registration", "application")
    qs = finance_selectors.payee_scope(user, qs)  # police: the treasury's money only (W3.1)
    allowed = zone_scope(user)
    zone_q = Q(registration__op_zone_id__in=f.op_zones) | Q(application__op_zone_id__in=f.op_zones)
    if f.op_zones:
        qs = qs.filter(zone_q)
    if allowed is not None:
        qs = qs.filter(
            Q(registration__op_zone_id__in=allowed) | Q(application__op_zone_id__in=allowed)
        )
    return qs


def summary(user: Any, f: Filters) -> dict[str, Any]:
    qs = paid_invoices(user, f)
    total = qs.aggregate(t=Coalesce(Sum("paid_total"), _ZERO))["t"]
    by_channel = {
        (row["paid_channel"] or "UNKNOWN"): f"{row['t']:.2f}"
        for row in qs.values("paid_channel").annotate(t=Sum("paid_total"))
    }
    lines = (
        InvoiceLine.objects.filter(invoice__in=qs.filter(status=InvoiceStatus.PAID))
        .values("code")
        .annotate(t=Sum("line_total"))
    )
    by_fee = {row["code"]: f"{row['t']:.2f}" for row in lines}
    allocated = sum((Decimal(v) for v in by_fee.values()), Decimal("0"))
    rest = Decimal(total) - allocated
    if rest:
        by_fee["UNALLOCATED"] = f"{rest:.2f}"
    zone_rows = (
        qs.annotate(zone=Coalesce(F("registration__op_zone_id"), F("application__op_zone_id")))
        .values("zone")
        .annotate(t=Sum("paid_total"))
    )
    by_zone = {str(r["zone"]) if r["zone"] else "NONE": f"{r['t']:.2f}" for r in zone_rows}
    return {
        "total": f"{Decimal(total):.2f}",
        "by_channel": by_channel,
        "by_fee": by_fee,
        "by_zone": by_zone,
        "source": SOURCE,
        "interim": True,
    }


def day_total(user: Any, day: date) -> Decimal:
    f = Filters(period="custom", start=day, end=day)
    return Decimal(paid_invoices(user, f).aggregate(t=Coalesce(Sum("paid_total"), _ZERO))["t"])
