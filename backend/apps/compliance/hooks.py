"""Reactions of compliance to other apps' events, wired in ``ComplianceConfig.ready``."""

from typing import Any

from django.db.models import Q

from apps.core.exceptions import BusinessRuleError
from apps.finance import selectors
from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.finance.models import Invoice
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration

from . import cycles
from .enums import CycleStatus
from .models import AnnualCycle


def invoice_paid(invoice: Invoice) -> None:
    """A renewal invoice was paid: the cycle may now be COMPLIANT."""
    for cycle in AnnualCycle.objects.filter(invoice=invoice).select_related("registration"):
        cycles.recompute_registration(registration=cycle.registration)


def invoice_reversed(invoice: Invoice) -> None:
    """A renewal payment was reversed: the cycle is no longer compliant."""
    invoice_paid(invoice)


def vehicle_dues(vehicle: Any, user: Any) -> dict[str, Any]:
    """The ``dues`` block of the vehicle profile: arrears, open invoices, the 12 annual cycles."""
    reg = (
        Registration.objects.filter(vehicle=vehicle, status__in=LIVE_REGISTRATION_STATUSES).first()
        or Registration.objects.filter(vehicle=vehicle).order_by("-created_at").first()
    )
    if reg is None:
        return {"dues": None}
    visible = selectors.payee_scope(user, Invoice.objects.filter(registration=reg))
    open_invoices = visible.filter(status__in=OPEN_INVOICE_STATUSES).order_by("due_date")
    seen = set(visible.values_list("pk", flat=True))
    return {
        "dues": {
            "registration_id": str(reg.pk),
            "years": cycles.years_of(reg),
            "arrears": f"{selectors.open_balance(visible):.2f}",
            "invoices": [
                {
                    "id": str(i.pk),
                    "invoice_no": i.invoice_no,
                    "kind": i.kind,
                    "total": f"{i.total:.2f}",
                    "balance": f"{i.balance:.2f}",
                    "due_date": i.due_date.isoformat(),
                    "status": i.status,
                }
                for i in open_invoices
            ],
            "cycles": [
                {
                    "id": str(c.pk),
                    "cycle_no": c.cycle_no,
                    "request_no": c.request_no,
                    "status": c.status,
                    "period_start": c.period_start.isoformat(),
                    "period_end": c.period_end.isoformat(),
                    "due_on": c.renewal_due_on.isoformat() if c.renewal_due_on else None,
                    "invoice_no": c.invoice.invoice_no
                    if c.invoice and c.invoice.pk in seen
                    else None,
                    "invoice_status": (
                        c.invoice.status if c.invoice and c.invoice.pk in seen else None
                    ),
                }
                for c in reg.cycles.select_related("invoice").order_by("cycle_no")
            ],
        }
    }


def guard_renewal_invoice(invoice: Invoice) -> None:
    """The invoice of a renewal year that is still running is the year's only way to be paid:
    cancelled by hand it would leave the year overdue for good. A waiver cancels it."""
    if (
        AnnualCycle.objects.filter(invoice_id=invoice.pk)
        .exclude(status=CycleStatus.WAIVED)
        .exists()
    ):
        raise BusinessRuleError.from_code("INVOICE_OF_RENEWAL_YEAR")


def person_renewals(person: Any, user: Any) -> list[dict[str, Any]]:
    """The renewal requests (``REN-…``) of a person, newest year first, for the owner profile:
    the years billed to them (and, where no invoice was raised, those of registrations they
    hold), only for vehicles the viewer may see. Numbers and states, no money: what is owed is
    in the dues, which are narrowed by who may see which payee's money."""
    mine = Q(invoice__payer_person=person) | Q(
        invoice__isnull=True, registration__owner_person=person
    )
    rows = (
        AnnualCycle.objects.filter(
            mine, registration__vehicle__in=fleet_selectors.scope_vehicles(user).values("pk")
        )
        .exclude(request_no="")
        .select_related("registration")
        .order_by("-period_start", "request_no")
    )
    return [
        {
            "request_no": c.request_no,
            "registration_no": c.registration.registration_no,
            "vehicle_id": str(c.registration.vehicle_id),
            "status": c.status,
            "period_start": c.period_start,
            "period_end": c.period_end,
        }
        for c in rows[:50]
    ]
