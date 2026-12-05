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
from django.utils import timezone

from apps.core.permissions import user_has_permission
from apps.finance import selectors as finance_selectors
from apps.finance.enums import InvoiceStatus, PaymentStatus, RefundStatus
from apps.finance.models import Invoice, Payment, Refund
from apps.reports.filters import Filters

from . import report_modules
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
    """Zone, ward and payee scope on a queryset whose invoice is reached through ``prefix``."""
    reg, app = f"{prefix}registration__op_zone_id", f"{prefix}application__op_zone_id"
    if f.op_zones:
        qs = qs.filter(Q(**{f"{reg}__in": f.op_zones}) | Q(**{f"{app}__in": f.op_zones}))
    if f.wards:
        # a registration has no ward of its own: the ward belongs to the place the vehicle
        # stands, so the ward filter reaches through the primary garage link (the same rule
        # the registration report uses)
        today = timezone.localdate()
        qs = qs.filter(
            **{
                f"{prefix}registration__vehicle__garage_links__is_primary": True,
                f"{prefix}registration__vehicle__garage_links__period__contains": today,
                f"{prefix}registration__vehicle__garage_links__garage__ward_id__in": f.wards,
            }
        ).distinct()
    allowed = zone_scope(user, permission)
    if allowed is not None:
        qs = qs.filter(Q(**{f"{reg}__in": allowed}) | Q(**{f"{app}__in": allowed}))
    return finance_selectors.payee_scope(user, qs, f"{prefix}payee__code")


def revenue_permission(user: Any) -> str:
    """The permission that opens the revenue for this user: the first of ``report.revenue`` /
    ``page.revenue`` they hold.

    X8.1 (ADR-X60): the revenue's scope follows the right that opens it, **not** the (usually
    wider) dashboard. The summary, the trend and the fixed revenue report all ask for the same
    answer here, so the three cannot show two different sets of money.

    The fallback is the **dashboard**, not ``report.revenue``: a permission the user does **not**
    hold carries no scope at all (``zone_scope`` reads the scopes of the code it is given), so
    falling back to one they lack would scope the revenue to nothing — a dashboard-only reader
    would see no money and not know why. Falling back to a right they hold keeps the scope they
    actually have."""
    return next(
        (code for code in REVENUE_PERMISSIONS if user_has_permission(user, code)),
        DASHBOARD,
    )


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


def _in_module(rows: Any, module: str) -> list[Any]:
    """The rows whose **invoice** belongs to the module.

    X8.1: the module is what **caused** the money (the application behind the invoice, or the
    fee the invoice's lines carry), so the module filter narrows the money itself — the
    summary's totals and its rows must show the same money, or the screen's totals would
    contradict its rows."""
    if not module:
        return list(rows)
    return [row for row in rows if report_modules.module_of_invoice(row.invoice) == module]


def _in_status(rows: Any, status: str) -> list[Any]:
    """The rows whose own state is ``status``.

    X8.1: the status filter narrows the money as well as the rows — a tile that holds the
    period's money while the table holds one state's would contradict itself."""
    if not status:
        return list(rows)
    return [row for row in rows if str(row.status) == status]


def summary(user: Any, f: Filters) -> dict[str, Any]:
    """The revenue of the period: the payments minus the refunds paid out, split three ways.

    X8.1 (ADR-X60): the scope follows the **revenue** permission, the same as the trend
    (:func:`daily_totals`) and the fixed revenue report — so the summary and the trend show the
    same money. The **module** filter narrows the money as well as the rows, so the totals and
    the rows agree."""
    permission = revenue_permission(user)
    by_channel: dict[str, Decimal] = {}
    by_fee: dict[str, Decimal] = {}
    by_zone: dict[str, Decimal] = {}
    total = Decimal("0")
    payments = _in_status(
        _in_module(payments_in(user, f, permission).prefetch_related("invoice__lines"), f.module),
        f.status,
    )
    for p in payments:
        amount = Decimal(p.amount)
        total += amount
        _add(by_channel, p.channel, amount)
        _add(by_zone, _zone(p.invoice), amount)
        for code, part in _split_by_fee(p.invoice, amount).items():
            _add(by_fee, code, part)
    refunded = Decimal("0")
    refunds = _in_status(
        _in_module(refunds_in(user, f, permission).prefetch_related("invoice__lines"), f.module),
        f.status,
    )
    for r in refunds:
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
    """Fixed revenue report: gross payments, paid-out refunds and net by payee/channel.

    X8.1: the module filter narrows the money here too, and each row carries the module of the
    money it holds — a payee's money can belong to more than one module, so the row is per
    (payee, channel, module)."""
    # scoped by the permission that opens the revenue, not by the (often wider) dashboard
    permission = revenue_permission(user)
    grouped: dict[tuple[str, str, str], dict[str, Decimal]] = {}
    payments = (
        payments_in(user, f, permission)
        .select_related("invoice__payee", "invoice__application")
        .prefetch_related("invoice__lines")
    )
    for payment in payments:
        module = report_modules.module_of_invoice(payment.invoice)
        if f.module and module != f.module:
            continue
        if f.status and str(payment.status) != f.status:
            continue
        key = (payment.invoice.payee.code, payment.channel, module)
        row = grouped.setdefault(key, {"gross": Decimal("0"), "refunded": Decimal("0")})
        row["gross"] += Decimal(payment.amount)
    refunds = (
        refunds_in(user, f, permission)
        .select_related("invoice__payee", "payment", "invoice__application")
        .prefetch_related("invoice__lines")
    )
    for refund in refunds:
        module = report_modules.module_of_invoice(refund.invoice)
        if f.module and module != f.module:
            continue
        if f.status and str(refund.status) != f.status:
            continue
        key = (refund.invoice.payee.code, refund.payment.channel, module)
        row = grouped.setdefault(key, {"gross": Decimal("0"), "refunded": Decimal("0")})
        row["refunded"] += Decimal(refund.amount)
    return [
        {
            "payee": payee,
            "channel": channel,
            "module": module,
            "gross": f"{amounts['gross']:.2f}",
            "refunded": f"{amounts['refunded']:.2f}",
            "net": f"{amounts['gross'] - amounts['refunded']:.2f}",
        }
        for (payee, channel, module), amounts in sorted(grouped.items())
    ]


def day_total(user: Any, day: date) -> Decimal:
    """The net revenue of one day — the counter day's closing figure (W3.2)."""
    f = Filters(period="custom", start=day, end=day)
    permission = revenue_permission(user)
    paid = payments_in(user, f, permission).aggregate(t=Coalesce(Sum("amount"), _ZERO))["t"]
    back = refunds_in(user, f, permission).aggregate(t=Coalesce(Sum("amount"), _ZERO))["t"]
    return Decimal(paid) - Decimal(back)


def daily_totals(user: Any, f: Filters, permission: str = DASHBOARD) -> dict[date, Decimal | int]:
    """The net revenue of every day of the period: the successful payments of that day minus the
    refunds paid out on it.

    X8.1: this is **the same source** the summary reads (``finance_payment`` and
    ``finance_refund``, each on its own date), so the revenue **trend** and the revenue
    **summary** cannot disagree: the trend is the sum of this and the summary is the sum of the
    same rows. The old trend read the ``rpt_kpi_daily`` view, which adds up the **invoices**'
    paid totals and never took the refunds off — the two numbers were different by exactly the
    refunds, and by the part payments (the view counts an invoice's whole line, the summary
    counts the part that was paid)."""
    out: dict[date, Decimal | int] = {}
    for payment in payments_in(user, f, permission).prefetch_related("invoice__lines"):
        day = timezone.localtime(payment.paid_at).date()
        out[day] = out.get(day, Decimal("0")) + Decimal(payment.amount)
    for refund in refunds_in(user, f, permission).prefetch_related("invoice__lines"):
        day = timezone.localtime(refund.paid_out_at).date()
        out[day] = out.get(day, Decimal("0")) - Decimal(refund.amount)
    return out


def paid_invoices(user: Any, f: Filters) -> QuerySet[Invoice]:
    """Invoices that took a payment in the period: the rows behind a revenue figure (drill-down)."""
    ids = payments_in(user, f, revenue_permission(user)).values("invoice_id")
    return (
        Invoice.objects.filter(pk__in=ids)
        .select_related("registration", "application")
        .order_by("-paid_at")
    )
