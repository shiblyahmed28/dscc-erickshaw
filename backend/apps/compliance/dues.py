"""Dues and arrears per registration for the officer's Dues page (P4.1): who is overdue, who falls
due soon, who owes anything. Scoped to the vehicles the user sees through ``page.revenue``."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, Exists, F, OuterRef, Q, QuerySet, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core import rules
from apps.finance.enums import OPEN_INVOICE_STATUSES, InvoiceStatus
from apps.finance.models import Invoice
from apps.finance.selectors import REVENUE_PAGE
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration

from .enums import CycleStatus
from .models import AnnualCycle

TABS = ("overdue", "due_soon", "all")
_ZERO = Value(Decimal("0"), output_field=DecimalField(max_digits=14, decimal_places=2))


def dues_queryset(
    user: Any,
    *,
    tab: str = "overdue",
    due_in: int = 30,
    zone: str | None = None,
    ward: str | None = None,
    capacity: int | None = None,
    search: str | None = None,
    today: date | None = None,
) -> QuerySet[Registration]:
    """Live registrations, and ended ones that still owe, with what they owe, newest debt
    first. ``tab``: ``overdue`` (a cycle is OVERDUE), ``due_soon`` (an unpaid cycle falls due
    within ``due_in`` days), ``all`` (any open invoice)."""
    day = today or timezone.localdate()
    grace = rules.int_("RENEWAL_GRACE_DAYS", day)
    visible = fleet_selectors.scope_vehicles(user, permission=REVENUE_PAGE).values("pk")
    open_invoices = Invoice.objects.filter(
        registration=OuterRef("pk"), status__in=OPEN_INVOICE_STATUSES
    )
    arrears = (
        open_invoices.order_by()
        .values("registration")
        .annotate(owed=Sum(F("total") - F("paid_total")))
        .values("owed")
    )
    overdue_cycles = AnnualCycle.objects.filter(
        registration=OuterRef("pk"), status=CycleStatus.OVERDUE
    )
    due_cycles = AnnualCycle.objects.filter(
        registration=OuterRef("pk"),
        status=CycleStatus.OPEN,
        # a year in its grace period is still due, not yet overdue (X1.5)
        renewal_due_on__gte=day - timedelta(days=grace),
        renewal_due_on__lte=day + timedelta(days=due_in),
        invoice__status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL),
    )
    qs = (
        Registration.objects.filter(
            # a debt does not leave the list because the registration ended
            Q(status__in=LIVE_REGISTRATION_STATUSES) | Q(Exists(open_invoices)),
            vehicle__in=visible,
        )
        .select_related("op_zone", "vehicle", "owner_person")
        .annotate(
            arrears=Coalesce(
                Subquery(arrears, output_field=DecimalField(max_digits=14, decimal_places=2)),
                _ZERO,
            ),
            has_overdue=Exists(overdue_cycles),
            has_due_soon=Exists(due_cycles),
            has_open_invoice=Exists(open_invoices),
        )
    )
    if tab == "overdue":
        qs = qs.filter(has_overdue=True)
    elif tab == "due_soon":
        qs = qs.filter(has_due_soon=True)
    else:
        qs = qs.filter(has_open_invoice=True)
    if zone:
        qs = qs.filter(op_zone__code=zone)
    if ward:
        qs = qs.filter(
            vehicle__garage_links__is_primary=True,
            vehicle__garage_links__period__contains=day,
            vehicle__garage_links__garage__ward_id=ward,
        )
    if capacity in (2, 4):
        qs = qs.filter(vehicle__passenger_capacity=capacity)
    if search:
        qs = fleet_selectors.registration_search(qs, search)  # type: ignore[assignment]
    return qs.order_by("-arrears", "registration_no")


def summary(user: Any, today: date | None = None) -> dict[str, Any]:
    """The tiles of the Dues page, computed over everything the user may see."""
    day = today or timezone.localdate()
    out: dict[str, Any] = {}
    for tab in TABS:
        qs = dues_queryset(user, tab=tab, today=day)
        total = qs.aggregate(t=Coalesce(Sum("arrears"), _ZERO))["t"]
        out[tab] = {"count": qs.count(), "arrears": f"{Decimal(total):.2f}"}
    return out


def next_due(registration: Registration) -> date | None:
    cycle = (
        AnnualCycle.objects.filter(registration=registration, status=CycleStatus.OPEN)
        .order_by("renewal_due_on")
        .first()
    )
    return cycle.renewal_due_on if cycle else None


__all__ = ["TABS", "dues_queryset", "next_due", "summary"]
