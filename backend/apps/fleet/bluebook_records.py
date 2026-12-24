"""The live sections of a Blue Book (X2.4): fitness, renewals and dues, the services history, cases
and fines, accidents. They change after the Blue Book was issued, so they are rebuilt from the
records at every event (``documents.refresh_blue_book``) while the identity sections (owner,
vehicle, garage, drivers) stay as they were printed. Plain JSON: dates are ISO strings, money is a
two-decimal string (``Decimal`` never goes through float), status values are the enum codes; the
Bangla words and digits are applied at print time (``bluebook_view.bangla_view``).

Other apps are imported inside the functions: ``fleet`` is imported by all of them."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from django.db.models import Q
from django.utils import timezone

from .bluebook_labels import SERVICE_TYPE
from .models import Registration

# a service application is done once its effect was applied (nothing is printed or it is waiting
# for hand-over); an application still in review is not a record yet
DONE_STATES = ("ISSUED", "READY_FOR_COLLECTION", "COLLECTED")


def _money(value: Any) -> str:
    return f"{Decimal(value):.2f}"


def _day(value: date | datetime | None) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return timezone.localtime(value).date().isoformat()
    return value.isoformat()


def build_records(registration: Registration, on: date) -> dict[str, Any]:
    """Every live section for ``registration`` as of ``on``."""
    cycles, dues = _renewals_and_dues(registration)
    return {
        "as_of": on.isoformat(),
        "fitness": _fitness(registration),
        "cycles": cycles,
        "dues": dues,
        "dues_total": _money(sum((Decimal(d["balance"]) for d in dues), Decimal("0"))),
        "services": _services(registration),
        "cases": _cases(registration),
        "accidents": _accidents(registration),
    }


def _fitness(registration: Registration) -> dict[str, Any] | None:
    from apps.compliance import selectors as compliance_selectors
    from apps.compliance.models import FitnessCertificate

    vehicle_id = registration.vehicle_id
    cert = (
        compliance_selectors.valid_certificate(vehicle_id)
        or FitnessCertificate.objects.filter(vehicle_id=vehicle_id).order_by("-created_at").first()
    )
    if cert is None:
        return None
    return {
        "cert_no": cert.cert_no,
        "status": cert.status,
        "issued_on": _day(cert.issued_on),
        "valid_until": _day(cert.valid_until),
    }


def _renewals_and_dues(
    registration: Registration,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    from apps.finance.enums import OPEN_INVOICE_STATUSES
    from apps.finance.models import Invoice

    cycles = [
        {
            "cycle_no": c.cycle_no,
            "period_start": _day(c.period_start),
            "period_end": _day(c.period_end),
            "status": c.status,
            "invoice_no": c.invoice.invoice_no if c.invoice else "",
            "invoice_status": c.invoice.status if c.invoice else "",
            "total": _money(c.invoice.total) if c.invoice else "",
        }
        for c in registration.cycles.select_related("invoice").order_by("cycle_no")
    ]
    dues = [
        {
            "invoice_no": i.invoice_no,
            "kind": i.kind,
            "due_date": _day(i.due_date),
            "total": _money(i.total),
            "balance": _money(Decimal(i.total) - Decimal(i.paid_total)),
        }
        for i in Invoice.objects.filter(
            registration=registration, status__in=OPEN_INVOICE_STATUSES
        ).order_by("due_date", "created_at")
    ]
    return cycles, dues


def _services(registration: Registration) -> list[dict[str, Any]]:
    """Services after registration, status changes (suspension, reinstatement, cancellation) and
    plate-number changes, oldest first."""
    from apps.workflow.models import Application

    rows: list[dict[str, Any]] = []
    for app in Application.objects.filter(
        vehicle_id=registration.vehicle_id, type__in=tuple(SERVICE_TYPE), state__in=DONE_STATES
    ):
        rows.append(
            {
                "kind": "SERVICE",
                "on": _day(app.decided_at or app.updated_at),
                "ref": app.application_no,
                "type": app.type,
            }
        )
    for h in registration.status_history.exclude(from_status=""):
        rows.append({"kind": "STATUS", "on": _day(h.at), "to": h.to_status, "reason": h.reason})
    for n in registration.number_history.all():
        rows.append(
            {
                "kind": "PLATE",
                "on": _day(n.at),
                "old": n.old_plate_no_bn,
                "new": n.new_plate_no_bn,
                "reason": n.reason,
            }
        )
    return sorted(rows, key=lambda r: r["on"])


def _owed(case: Any) -> Any:
    """What is still to pay on a case: the invoice's balance (VAT in, part payments out)."""
    from apps.finance.enums import OPEN_INVOICE_STATUSES

    invoice = case.fine_invoice
    if case.status != "FILED":
        return Decimal("0")
    if invoice is None:
        return case.fine_amount
    return invoice.balance if invoice.status in OPEN_INVOICE_STATUSES else Decimal("0")


def _cases(registration: Registration) -> list[dict[str, Any]]:
    """Every case filed against this registration or this vehicle (whoever the subject)."""
    from apps.enforcement.models import EnfCase

    cases = (
        EnfCase.objects.filter(
            Q(registration=registration)
            | Q(subject_type="VEHICLE", subject_id=registration.vehicle_id)
        )
        .select_related("offence_type", "fine_invoice")
        .distinct()
        .order_by("filed_at", "case_no")
    )
    return [
        {
            "case_no": c.case_no,
            "on": _day(c.filed_at),
            "offence_bn": c.offence_type.title_bn,
            "amount": _money(c.fine_amount),
            "owed": _money(_owed(c)),
            "status": c.status,
        }
        for c in cases
    ]


def _accidents(registration: Registration) -> list[dict[str, Any]]:
    from apps.enforcement.models import EnfAccident

    return [
        {
            "accident_no": a.accident_no,
            "on": _day(a.accident_date),
            "location": a.location_bn,
            "status": a.status,
        }
        for a in EnfAccident.objects.filter(vehicles__vehicle_id=registration.vehicle_id)
        .distinct()
        .order_by("accident_date", "accident_no")
    ]
