"""Revenue for the reports (Q11), from payments (W3.2): the SUCCESS payments of the period minus
the refunds paid out in it, by day (Dhaka), channel, fee and zone. A payment is split over the fees
of its invoice in proportion to the lines, so a part payment shows as that share of each fee. The
Police organisation sees the treasury's money only; zone scope follows the invoice's registration
or application."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db.models import DecimalField, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce

from apps.core.permissions import user_has_permission
from apps.finance import selectors as finance_selectors
from apps.finance.enums import InvoiceStatus, PaymentStatus, RefundStatus
from apps.finance.models import Invoice, Payment, Refund
from apps.reports.filters import Filters

from .scope import DASHBOARD, zone_scope

REVENUE_PERMISSIONS = ("report.revenue", "page.revenue")

SOURCE = {
    "bn": "সফল পেমেন্ট থেকে ফেরত বাদ দিয়ে (ফেরত দেওয়ার তারিখে)",
    "en": "Successful payments minus refunds paid out (by their own dates)",
}
CENT = Decimal("0.01")
_ZERO = Value(Decimal("0"), output_field=DecimalField(max_digits=14, decimal_places=2))
PAID = (InvoiceStatus.PAID, InvoiceStatus.PARTIAL)


def _in_scope(
    qs: QuerySet[Any], user: Any, f: Filters, prefix: str, permission: str = DASHBOARD
) -> QuerySet[Any]:
    """Zone and payee scope on a queryset whose invoice is reached through ``prefix``."""
    reg, app = f"{prefix}registration__op_zone_id", f"{prefix}application__op_zone_id"
    if f.op_zones:
        qs = qs.filter(Q(**{f"{reg}__in": f.op_zones}) | Q(**{f"{app}__in": f.op_zones}))
    allowed = zone_scope(user, permission)
    if allowed is not None:
        qs = qs.filter(Q(**{f"{reg}__in": allowed}) | Q(**{f"{app}__in": allowed}))
    return finance_selectors.payee_scope(user, qs, f"{prefix}payee__code")


def payments_in(user: Any, f: Filters, permission: str = DASHBOARD) -> QuerySet[Payment]:
    """SUCCESS payments made in the period inside the user's scope."""
    qs = Payment.objects.filter(
        status=PaymentStatus.SUCCESS, paid_at__gte=f.start_dt, paid_at__lt=f.end_dt
    ).select_related("invoice__registration", "invoice__application")
    return _in_scope(qs, user, f, "invoice__", permission)


def refunds_in(user: Any, f: Filters, permission: str = DASHBOARD) -> QuerySet[Refund]:
    """Refunds paid out in the period inside the user's scope."""
    qs = Refund.objects.filter(
        status=RefundStatus.PAID_OUT, paid_out_at__gte=f.start_dt, paid_out_at__lt=f.end_dt
    ).select_related("invoice__registration", "invoice__application", "payment")
    return _in_scope(qs, user, f, "invoice__", permission)


def _zone(invoice: Invoice) -> str:
    reg, app = invoice.registration, invoice.application
    zone = (reg.op_zone_id if reg else None) or (app.op_zone_id if app else None)
    return str(zone) if zone else "NONE"


def _add(bucket: dict[str, Decimal], key: str, value: Decimal) -> None:
    bucket[key] = bucket.get(key, Decimal("0")) + value


def _split_by_fee(invoice: Invoice, amount: Decimal) -> dict[str, Decimal]:
    """``amount`` of a payment over the invoice's fee lines in proportion to their totals; the last
    line takes the rounding rest. An invoice without lines books it as UNALLOCATED."""
    lines = list(invoice.lines.all())
    total = sum((Decimal(x.line_total) for x in lines), Decimal("0"))
    if not lines or total == 0:
        return {"UNALLOCATED": amount}
    out: dict[str, Decimal] = {}
    left = amount
    for i, line in enumerate(lines):
        part = (
            left
            if i == len(lines) - 1
            else (amount * Decimal(line.line_total) / total).quantize(CENT, rounding=ROUND_HALF_UP)
        )
        _add(out, line.code, part)
        left -= part
    return out


def summary(user: Any, f: Filters) -> dict[str, Any]:
    by_channel: dict[str, Decimal] = {}
    by_fee: dict[str, Decimal] = {}
    by_zone: dict[str, Decimal] = {}
    total = Decimal("0")
    payments = payments_in(user, f).prefetch_related("invoice__lines")
    for p in payments:
        amount = Decimal(p.amount)
        total += amount
        _add(by_channel, p.channel, amount)
        _add(by_zone, _zone(p.invoice), amount)
        for code, part in _split_by_fee(p.invoice, amount).items():
            _add(by_fee, code, part)
    refunded = Decimal("0")
    for r in refunds_in(user, f).prefetch_related("invoice__lines"):
        amount = Decimal(r.amount)
        refunded += amount
        _add(by_channel, r.payment.channel, -amount)
        _add(by_zone, _zone(r.invoice), -amount)
        for code, part in _split_by_fee(r.invoice, amount).items():
            _add(by_fee, code, -part)
    fmt = lambda d: {k: f"{v:.2f}" for k, v in d.items()}  # noqa: E731
    return {
        "total": f"{total - refunded:.2f}",
        "gross": f"{total:.2f}",
        "refunded": f"{refunded:.2f}",
        "by_channel": fmt(by_channel),
        "by_fee": fmt(by_fee),
        "by_zone": fmt(by_zone),
        "source": SOURCE,
    }


def by_payee_channel(user: Any, f: Filters) -> list[dict[str, str]]:
    """Fixed revenue report: gross payments, paid-out refunds and net by payee/channel."""
    # scoped by the permission that opens the revenue, not by the (often wider) dashboard
    permission = next(
        (code for code in REVENUE_PERMISSIONS if user_has_permission(user, code)),
        REVENUE_PERMISSIONS[0],
    )
    grouped: dict[tuple[str, str], dict[str, Decimal]] = {}
    for payment in payments_in(user, f, permission).select_related("invoice__payee"):
        key = (payment.invoice.payee.code, payment.channel)
        row = grouped.setdefault(key, {"gross": Decimal("0"), "refunded": Decimal("0")})
        row["gross"] += Decimal(payment.amount)
    for refund in refunds_in(user, f, permission).select_related("invoice__payee", "payment"):
        key = (refund.invoice.payee.code, refund.payment.channel)
        row = grouped.setdefault(key, {"gross": Decimal("0"), "refunded": Decimal("0")})
        row["refunded"] += Decimal(refund.amount)
    return [
        {
            "payee": payee,
            "channel": channel,
            "gross": f"{amounts['gross']:.2f}",
            "refunded": f"{amounts['refunded']:.2f}",
            "net": f"{amounts['gross'] - amounts['refunded']:.2f}",
        }
        for (payee, channel), amounts in sorted(grouped.items())
    ]


def day_total(user: Any, day: date) -> Decimal:
    f = Filters(period="custom", start=day, end=day)
    paid = payments_in(user, f).aggregate(t=Coalesce(Sum("amount"), _ZERO))["t"]
    back = refunds_in(user, f).aggregate(t=Coalesce(Sum("amount"), _ZERO))["t"]
    return Decimal(paid) - Decimal(back)


def paid_invoices(user: Any, f: Filters) -> QuerySet[Invoice]:
    """Invoices that took a payment in the period: the rows behind a revenue figure (drill-down)."""
    ids = payments_in(user, f).values("invoice_id")
    return (
        Invoice.objects.filter(pk__in=ids)
        .select_related("registration", "application")
        .order_by("-paid_at")
    )
