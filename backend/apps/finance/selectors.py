"""Finance reads: what is owed (arrears, person dues) and which invoices a user may see."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, F, Q, QuerySet, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration
from apps.iam.models import ScopeType
from apps.iam.selectors import effective_access

from .enums import OPEN_INVOICE_STATUSES
from .models import Invoice

REVENUE_PAGE = "page.revenue"
_ZERO = Value(Decimal("0"), output_field=DecimalField(max_digits=14, decimal_places=2))


def invoice_queryset() -> QuerySet[Invoice]:
    return Invoice.objects.select_related(
        "payer_person", "registration", "registration__vehicle", "application", "mushak"
    ).prefetch_related("lines")


def open_balance(qs: QuerySet[Invoice]) -> Decimal:
    """Sum of (total - paid) over the unpaid and part-paid invoices in ``qs``."""
    row = qs.filter(status__in=OPEN_INVOICE_STATUSES).aggregate(
        owed=Coalesce(Sum(F("total") - F("paid_total")), _ZERO)
    )
    return Decimal(row["owed"])


def arrears(registration: Registration) -> Decimal:
    """What is owed on a registration: its open renewal, fitness and request invoices."""
    return open_balance(Invoice.objects.filter(registration=registration))


def person_dues(person: Any) -> dict[str, Any]:
    """Everything a person owes, across their vehicles and applications (payer = the person)."""
    today = timezone.localdate()
    open_qs = Invoice.objects.filter(payer_person=person, status__in=OPEN_INVOICE_STATUSES)
    return {
        "open_invoices": open_qs.count(),
        "arrears": f"{open_balance(open_qs):.2f}",
        "overdue": f"{open_balance(open_qs.filter(due_date__lt=today)):.2f}",
    }


def visible_invoices(user: Any) -> QuerySet[Invoice]:
    """Invoices a staff user may see through ``page.revenue``: those of vehicles in their scope
    (registration or application); a user with scope ALL also sees manual invoices without one."""
    qs = invoice_queryset()
    scopes = effective_access(user).scopes_for(REVENUE_PAGE)
    if not scopes:
        return qs.none()
    if any(s.type == ScopeType.ALL for s in scopes):
        return qs
    vehicles = fleet_selectors.scope_vehicles(user, permission=REVENUE_PAGE).values("pk")
    return qs.filter(Q(registration__vehicle__in=vehicles) | Q(application__vehicle__in=vehicles))


def own_invoices(user: Any) -> QuerySet[Invoice]:
    """A citizen's own invoices (they are the payer)."""
    person_id = getattr(user, "person_id", None)
    if person_id is None:
        return invoice_queryset().none()
    return invoice_queryset().filter(payer_person_id=person_id)


def due_summary(qs: QuerySet[Invoice], today: date | None = None) -> dict[str, Any]:
    day = today or timezone.localdate()
    open_qs = qs.filter(status__in=OPEN_INVOICE_STATUSES)
    overdue = open_qs.filter(due_date__lt=day)
    return {
        "open_count": open_qs.count(),
        "open_total": f"{open_balance(open_qs):.2f}",
        "overdue_count": overdue.count(),
        "overdue_total": f"{open_balance(overdue):.2f}",
    }
