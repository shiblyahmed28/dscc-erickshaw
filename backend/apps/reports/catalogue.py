"""The thirteen pre-built reports of X8.1.

The prompt asks for thirteen ready-made reports with filters and exports:

    1 Revenue by application or request · 2 Revenue by registration and ward ·
    3 Revenue summary (period, fee code, channel, payee) · 4 Licence fee revenue by module ·
    5 Dues and overdue renewals · 6 Registrations by zone and ward ·
    7 Pipeline and clock breaches · 8 Fitness inspections · 9 Driving licences ·
    10 Manufacturer licences and quota · 11 Chassis ↔ registration ·
    12 Garages and charging points · 13 Fines (filed, paid, unpaid, by offence and payer type).

Each report is a **fixed** one — its rows and its columns are decided by the system, not by a
caller's saved definition — so it has a stable key, a title in both languages, the permissions
that open it, the filters it accepts and a builder.

**Why a catalogue and not thirteen endpoints.** The report **builder** (W11.1) is for a user who
wants their own columns and their own saved definition; these thirteen are for an officer who
wants *the* report. One table holds both: the key, the title, the permission and the builder are
one row, and the endpoint is ``GET /reports/fixed/{key}/`` — so the list of reports, the
permission each needs and the run of each one cannot drift apart.

**The money is read the same way everywhere (ADR-X60).** Every revenue report reads the
**payments** and the **refunds paid out**, each on its own date, through
:mod:`apps.reports.revenue` — the same rows the revenue summary and the revenue trend read. A
report that counted the invoices' paid totals instead would differ from the summary by exactly
the refunds, and the prompt's consistency test ("totals match each other") would fail.

**Scope.** Every report is scoped to the caller: the revenue reports follow the **revenue**
permission (not the wider dashboard), the fleet reports follow their own page permission, and the
NID-bearing rows (the manufacturer and chassis reports) follow the audiences of ADR-X49.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Count, Q, QuerySet, Sum
from django.utils import timezone

from apps.compliance.enums import CertStatus, CycleStatus
from apps.compliance.models import AnnualCycle, FitnessCertificate
from apps.core import modules
from apps.core.permissions import user_has_permission
from apps.enforcement.enums import CaseStatus
from apps.finance.enums import OPEN_INVOICE_STATUSES, InvoiceStatus, PaymentStatus, RefundStatus
from apps.fleet.enums import ChassisStatus, RegistrationStatus
from apps.fleet.models import Registration, VehicleGarage
from apps.geo.enums import GarageStatus
from apps.geo.models import ChargingPoint, Garage, OpZone, Ward
from apps.licensing.enums import LicenceKind, LicenceStatus
from apps.tags import reports as tag_reports
from apps.workflow.enums import ApplicationState

from . import report_modules
from . import revenue as revenue_reads
from .datasets import _may_see_x55_columns, _scope_fitness, _scope_permission
from .filters import Filters

# ------------------------------------------------------------------ the shape of a report

#: the permission that opens the operational reports. A caller who has it but not the page the
#: rows come from (an auditor, a report viewer) reads the report with **its** scope: before B-128
#: such a caller opened the report and was told that there were no rows.
OPERATIONS = "report.operations"


@dataclass(frozen=True)
class ReportSpec:
    """One pre-built report: its key, its title, who may run it and what it accepts."""

    key: str
    number: int
    title_bn: str
    title_en: str
    description_bn: str
    description_en: str
    #: the permissions that open it — the caller needs **one** of them
    permissions: tuple[str, ...]
    #: the filters the report understands: the common ones, plus its own
    filters: tuple[str, ...]
    #: the builder: (user, filters) -> {"rows": [...], "totals": {...}}
    builder: Callable[[Any, Filters], dict[str, Any]]
    #: the columns, in order (the id of each); the export uses them
    columns: tuple[str, ...] = ()
    #: the export formats this report allows (all three unless said otherwise)
    export_formats: tuple[str, ...] = ("XLSX", "CSV", "PDF")
    #: the states this report's rows can be filtered by (X8.1's review: the status filter was a
    #: free-text box, so the officer had to guess the spelling; the catalogue now says which
    #: states exist and the filter bar offers them as a list)
    status_options: tuple[str, ...] = ()

    #: ADR-X49: only the DSCC and the manufacturers get rows, so nobody else is offered it
    makers_only: bool = False

    def may_run(self, user: Any) -> bool:
        return any(user_has_permission(user, code) for code in self.permissions)

    def offered_to(self, user: Any) -> bool:
        return self.may_run(user) and (not self.makers_only or _may_see_x55_columns(user))


# the common filters (the prompt: "date range, zone, ward, module, status; scoped by role")
COMMON_FILTERS: tuple[str, ...] = ("period", "from", "to", "op_zone", "ward", "module", "status")
#: the common filters **without** the ward: for a report whose rows are not placed in a ward (a
#: manufacturer's models are not), the filter bar must not offer a filter that cannot narrow
NO_WARD_FILTERS: tuple[str, ...] = tuple(f for f in COMMON_FILTERS if f != "ward")
#: for a report of how things stand **now** (dues, counts, places): a period would narrow nothing,
#: so it is not offered
NOW_FILTERS: tuple[str, ...] = tuple(f for f in COMMON_FILTERS if f not in ("period", "from", "to"))
NOW_NO_WARD_FILTERS: tuple[str, ...] = tuple(f for f in NOW_FILTERS if f != "ward")

# ------------------------------------------------------------------ the states a report filters by
#
# The status filter narrows the rows to one state. The states are **the domain's own** — the
# report does not invent them — so they are read from the enums, and the catalogue hands them to
# the filter bar, which shows them as a list instead of a free-text box (X8.1's review: the
# officer had to guess the spelling of a state, and a wrong guess silently showed everything).

#: the money row's own state — the revenue reports hold payments that went through and refunds
#: that were paid out, and filter by **that** state (X10.3 audit, block A5: the invoice's states
#: were offered, and every choice gave 0.00)
MONEY_STATES: tuple[str, ...] = (PaymentStatus.SUCCESS.value, RefundStatus.PAID_OUT.value)
#: the renewal cycle's states — the dues report filters by the cycle's state
CYCLE_STATES: tuple[str, ...] = tuple(s.value for s in CycleStatus)
#: the registration's states — the registrations report filters by the registration's state
REGISTRATION_STATES: tuple[str, ...] = tuple(s.value for s in RegistrationStatus)
#: the application's states — the pipeline report filters by the application's state
APPLICATION_STATES: tuple[str, ...] = tuple(s.value for s in ApplicationState)
#: the fitness certificate's states
FITNESS_STATES: tuple[str, ...] = tuple(s.value for s in CertStatus)
#: the licence's states
LICENCE_STATES: tuple[str, ...] = tuple(s.value for s in LicenceStatus)
#: the chassis's states
CHASSIS_STATES: tuple[str, ...] = tuple(s.value for s in ChassisStatus)
#: the place's states (a garage and a charging point)
PLACE_STATES: tuple[str, ...] = tuple(s.value for s in GarageStatus)
#: the case's states
CASE_STATES: tuple[str, ...] = tuple(s.value for s in CaseStatus)

# ------------------------------------------------------------------ helpers


def _zone_of_registration(registration: Any) -> str:
    zone = getattr(registration, "op_zone", None)
    return zone.code if zone else ""


def _ward_number(ward_id: Any, wards: dict[Any, int]) -> Any:
    return wards.get(ward_id)


def _ward_map(ids: Any) -> dict[Any, int]:
    return dict(Ward.objects.filter(pk__in=list(ids)).values_list("pk", "number"))


def _wards_of_registrations(registrations: QuerySet[Any]) -> dict[str, Any]:
    """The ward of each registration: the **primary garage's** ward (the same rule the
    registration status view uses — Q3), else empty.

    A registration has no ward of its own: the ward belongs to the place the vehicle stands,
    and the primary garage link is that place."""
    today = timezone.localdate()
    links = (
        VehicleGarage.objects.filter(
            vehicle_id__in=registrations.values_list("vehicle_id", flat=True),
            is_primary=True,
            period__contains=today,
        )
        .select_related("garage__ward")
        .values("vehicle_id", "garage__ward_id", "garage__ward__number")
    )
    by_vehicle = {row["vehicle_id"]: row for row in links}
    out: dict[str, Any] = {}
    for registration in registrations.values("registration_no", "vehicle_id"):
        link = by_vehicle.get(registration["vehicle_id"])
        if link is not None and link["garage__ward_id"] is not None:
            out[registration["registration_no"]] = link["garage__ward__number"]
    return out


def _sum_amounts(rows: list[dict[str, Any]], column: str) -> str:
    values = [row[column] for row in rows if row.get(column) not in (None, "")]
    return f"{sum((Decimal(str(v)) for v in values), Decimal('0')):.2f}"


def _uuid_ids(values: Any) -> list[UUID]:
    """The filter's ids as UUIDs — a bad id is a ``ValueError`` here, not a 500 later."""
    return [UUID(str(value)) for value in values]


def _count(rows: list[dict[str, Any]]) -> int:
    return len(rows)


def _rows(rows: list[dict[str, Any]], **totals: Any) -> dict[str, Any]:
    return {"rows": rows, "totals": totals}


# ------------------------------------------------------------------ 1, 2, 3, 4: the revenue


def _registrations_by_application(applications: list[Any]) -> dict[Any, Registration]:
    """The registration each application is about: the one it produced, or the one a later
    application (a transfer, a duplicate, a renewal) was made for."""
    named = {a.registration_id for a in applications if a.registration_id}
    found = Registration.objects.select_related("op_zone").filter(
        Q(application_id__in={a.pk for a in applications}) | Q(pk__in=named)
    )
    by_id = {r.pk: r for r in found}
    made = {r.application_id: r for r in by_id.values() if r.application_id}
    out: dict[Any, Registration] = {}
    for application in applications:
        registration = by_id.get(application.registration_id) or made.get(application.pk)
        if registration is not None:
            out[application.pk] = registration
    return out


def _revenue_rows(user: Any, f: Filters) -> list[dict[str, Any]]:
    """The revenue of the period, one row per **payment** and one per **refund paid out**.

    X8.1 (ADR-X60): the rows are the payments and the refunds, each on its own date — the same
    rows the revenue summary and the revenue trend read. A payment is spread over its invoice's
    fee lines in proportion to their totals, so a part payment shows as that share of each fee.
    """
    permission = revenue_reads.revenue_permission(user)
    out: list[dict[str, Any]] = []
    related = ("invoice__lines", "invoice__payee", "invoice__registration", "invoice__application")
    payments = list(revenue_reads.payments_in(user, f, permission).prefetch_related(*related))
    refunds = list(revenue_reads.refunds_in(user, f, permission).prefetch_related(*related))
    moved: list[Any] = [*payments, *refunds]
    of_application = _registrations_by_application(
        [m.invoice.application for m in moved if m.invoice.application]
    )
    for payment in payments:
        invoice = payment.invoice
        fee_codes = sorted({line.code for line in invoice.lines.all()})
        registration = invoice.registration
        application = invoice.application
        out.append(
            {
                "row_kind": "PAYMENT",
                "reference_no": payment.payment_no or invoice.invoice_no,
                "invoice_no": invoice.invoice_no,
                "invoice_kind": invoice.kind,
                "application_no": application.application_no if application else "",
                "registration": registration
                or of_application.get(application.pk if application else None),
                "zone": _zone_of_registration(registration)
                or (application.op_zone.code if application and application.op_zone else ""),
                "payee": invoice.payee.code if invoice.payee else "",
                "channel": payment.channel,
                "fee_codes": ", ".join(fee_codes),
                "amount": f"{Decimal(payment.amount):.2f}",
                "occurred_on": timezone.localtime(payment.paid_at).date().isoformat(),
                "status": str(payment.status),
                "module": report_modules.module_of_invoice(invoice),
            }
        )
    for refund in refunds:
        invoice = refund.invoice
        fee_codes = sorted({line.code for line in invoice.lines.all()})
        registration = invoice.registration
        application = invoice.application
        out.append(
            {
                "row_kind": "REFUND",
                "reference_no": refund.refund_no,
                "invoice_no": invoice.invoice_no,
                "invoice_kind": invoice.kind,
                "application_no": application.application_no if application else "",
                "registration": registration
                or of_application.get(application.pk if application else None),
                "zone": _zone_of_registration(registration)
                or (application.op_zone.code if application and application.op_zone else ""),
                "payee": invoice.payee.code if invoice.payee else "",
                "channel": refund.payment.channel if refund.payment else "",
                "fee_codes": ", ".join(fee_codes),
                "amount": f"-{Decimal(refund.amount):.2f}",
                "occurred_on": timezone.localtime(refund.paid_out_at).date().isoformat(),
                "status": str(refund.status),
                "module": report_modules.module_of_invoice(invoice),
            }
        )
    out.sort(key=lambda row: (row["occurred_on"], row["reference_no"]), reverse=True)
    if f.module:
        # the money belongs to a module (what caused it), so the module filter narrows the
        # rows to that module's money
        out = [row for row in out if row["module"] == f.module]
    if f.status:
        # the status is the row's own state — the payment's for a payment, the refund's for a
        # refund — so the status filter narrows the rows to that state
        out = [row for row in out if row["status"] == f.status]
    return out


def report_revenue_by_application(user: Any, f: Filters) -> dict[str, Any]:
    """**1 — Revenue by application or request.** One row per payment and per refund, grouped by
    the application (or the request invoice) behind it."""
    rows = _revenue_rows(user, f)
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row["application_no"] or row["invoice_no"]
        entry = grouped.setdefault(
            key,
            {
                "application_no": row["application_no"],
                "invoice_no": row["invoice_no"],
                "invoice_kind": row["invoice_kind"],
                "zone": row["zone"],
                "payee": row["payee"],
                "module": row["module"],
                "gross": Decimal("0"),
                "refunded": Decimal("0"),
                "transactions": 0,
            },
        )
        amount = Decimal(row["amount"])
        if amount < 0:
            entry["refunded"] += -amount
        else:
            entry["gross"] += amount
        entry["transactions"] += 1
    out = []
    for entry in grouped.values():
        out.append(
            {
                "application_no": entry["application_no"],
                "invoice_no": entry["invoice_no"],
                "invoice_kind": entry["invoice_kind"],
                "zone": entry["zone"],
                "payee": entry["payee"],
                "module": entry["module"],
                "gross": f"{entry['gross']:.2f}",
                "refunded": f"{entry['refunded']:.2f}",
                "net": f"{entry['gross'] - entry['refunded']:.2f}",
                "transactions": entry["transactions"],
            }
        )
    out.sort(key=lambda row: (-Decimal(row["net"]), row["application_no"]))
    return _rows(
        out,
        gross=_sum_amounts(out, "gross"),
        refunded=_sum_amounts(out, "refunded"),
        net=_sum_amounts(out, "net"),
        row_count=_count(out),
    )


def report_revenue_by_registration(user: Any, f: Filters) -> dict[str, Any]:
    """**2 — Revenue by registration and ward.** One row per registration,
    payee and module.

    B-127: the fees paid on the way to a registration (form, fitness, registration) carry the
    application, not the registration; they belong to the registration the application produced.
    The money of **no registration** is left out: the report is *by registration*, and a row
    with no registration would be a row about nothing (a manufacturer's licence fee, an
    application still under review). That money is still in the
    revenue **summary** and the revenue **trend**, which are not by registration — so this
    report's total is a part of the whole revenue and the consistency test says so."""
    rows = _revenue_rows(user, f)
    registrations = _registrations_of(user, f).select_related("op_zone")
    wards = _wards_of_registrations(registrations)
    by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in rows:
        registration = row["registration"]
        if registration is None:
            continue  # the money belongs to no registration
        key = (registration.registration_no, row["payee"], row["module"])
        entry = by_key.setdefault(
            key,
            {
                "registration_no": registration.registration_no,
                "zone": _zone_of_registration(registration) or row["zone"],
                "payee": row["payee"],
                "module": row["module"],
                "gross": Decimal("0"),
                "refunded": Decimal("0"),
            },
        )
        amount = Decimal(row["amount"])
        if amount < 0:
            entry["refunded"] += -amount
        else:
            entry["gross"] += amount
    out = []
    for entry in by_key.values():
        out.append(
            {
                "registration_no": entry["registration_no"],
                "ward": wards.get(entry["registration_no"], ""),
                "zone": entry["zone"],
                "payee": entry["payee"],
                "module": entry["module"],
                "gross": f"{entry['gross']:.2f}",
                "refunded": f"{entry['refunded']:.2f}",
                "net": f"{entry['gross'] - entry['refunded']:.2f}",
            }
        )
    out.sort(key=lambda row: (-Decimal(row["net"]), row["registration_no"]))
    return _rows(
        out,
        gross=_sum_amounts(out, "gross"),
        refunded=_sum_amounts(out, "refunded"),
        net=_sum_amounts(out, "net"),
        row_count=_count(out),
    )


def _registrations_of(user: Any, f: Filters) -> QuerySet[Any]:
    """The registrations the caller may see, narrowed by the filters.

    The **ward** filter reaches through the vehicle's primary garage link — the same rule Q3
    uses (the ward belongs to the place the vehicle stands)."""
    from .selectors import _zones

    qs = Registration.objects.select_related("op_zone")
    zones = _zones(user, f)
    if zones is not None:
        qs = qs.filter(op_zone_id__in=_uuid_ids(zones))
    if f.wards:
        today = timezone.localdate()
        qs = qs.filter(
            vehicle__garage_links__is_primary=True,
            vehicle__garage_links__period__contains=today,
            vehicle__garage_links__garage__ward_id__in=_uuid_ids(f.wards),
        ).distinct()
    if f.capacity:
        qs = qs.filter(vehicle__passenger_capacity=f.capacity)
    return qs


def _scoped_places(qs: QuerySet[Any], user: Any, permission: str, *fallbacks: str) -> QuerySet[Any]:
    """The garages / charging points the caller may see.

    A report without a scope is a security bug (AGENTS.md hard rule 3): the places are laid out
    by **ward**, so the ward's zone is the zone. ``scope_queryset`` fails closed — a caller with
    no scope for the permission sees nothing, and a scope it cannot map sees nothing either."""
    from apps.iam.scoping import scope_queryset

    code = next(
        (c for c in (permission, *fallbacks) if user_has_permission(user, c)),
        permission,
    )
    return scope_queryset(
        qs, user, code, scope_paths={"OP_ZONE": "ward__op_zone_id", "WARD": "ward_id"}
    )


def report_revenue_summary(user: Any, f: Filters) -> dict[str, Any]:
    """**3 — Revenue summary** for the period, by fee code, by channel and by payee.

    The net figure is the summary's own total (ADR-X60): the successful payments minus the
    refunds paid out, on their own dates.

    The **module** filter narrows the money as well as the rows, so the totals and the rows
    show the same money. The breakdowns that cannot say which module their money belongs to —
    the channel and the zone — are left out when a module is asked for: a channel holds the
    money of every module, and a row that claimed otherwise would be a lie."""
    summary = revenue_reads.summary(user, f)
    rows = []
    for fee_code, amount in sorted(summary["by_fee"].items()):
        rows.append(
            {
                "breakdown": "fee_code",
                "key": fee_code,
                "gross": "",
                "refunded": "",
                "net": amount,
                "module": report_modules.module_of_fee(fee_code),
            }
        )
    if not f.module:
        # the channel and the zone break the money down without saying which module caused it
        for channel, amount in sorted(summary["by_channel"].items()):
            rows.append(
                {
                    "breakdown": "channel",
                    "key": channel,
                    "gross": "",
                    "refunded": "",
                    "net": amount,
                    "module": modules.FINANCE,
                }
            )
        for zone, amount in sorted(summary["by_zone"].items()):
            rows.append(
                {
                    "breakdown": "zone",
                    "key": zone,
                    "gross": "",
                    "refunded": "",
                    "net": amount,
                    "module": modules.REGISTRATION,
                }
            )
    by_payee = revenue_reads.by_payee_channel(user, f)
    for entry in by_payee:
        rows.append(
            {
                "breakdown": "payee",
                "key": entry["payee"],
                "gross": entry["gross"],
                "refunded": entry["refunded"],
                "net": entry["net"],
                # the payee's money belongs to the module that caused it — a payee's rows can
                # span the modules, so the row says which one it holds
                "module": entry.get("module") or modules.FINANCE,
            }
        )
    totals = {
        "gross": summary["gross"],
        "refunded": summary["refunded"],
        "net": summary["total"],
        "row_count": _count(rows),
    }
    if f.module:
        # the module filter narrows the summary to that module's rows — and the money too, so
        # the totals and the rows show the same money
        rows = [row for row in rows if row["module"] == f.module]
        totals["row_count"] = _count(rows)
    return {"rows": rows, "totals": totals, "source": summary["source"]}


def report_licence_fee_revenue(user: Any, f: Filters) -> dict[str, Any]:
    """**4 — Licence fee revenue by module.** The licence money of the period, one row per
    (module, fee code).

    Only the **licence** fees count here: the licence fees carry their module in their prefix
    (``MFR_*``, ``MODEL_*``, ``DL_*``, ``GAR_*``, ``CHG_*``), so the registration chain's own
    money (the form, the registration, the renewal, the transfers), the fitness fee and the fine
    are not licence fees and are left out."""
    rows = _revenue_rows(user, f)
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        fee_codes = [code.strip() for code in row["fee_codes"].split(",") if code.strip()]
        licence_codes = [code for code in fee_codes if report_modules.is_licence_fee(code)]
        if not licence_codes:
            continue
        for code in licence_codes:
            module = report_modules.module_of_fee(code)
            if f.module and module != f.module:
                continue  # the module filter narrows the report to that module's fees
            key = (module, code)
            entry = grouped.setdefault(
                key,
                {
                    "module": module,
                    "fee_code": code,
                    "gross": Decimal("0"),
                    "refunded": Decimal("0"),
                    "transactions": 0,
                },
            )
            amount = Decimal(row["amount"])
            if amount < 0:
                entry["refunded"] += -amount
            else:
                entry["gross"] += amount
            entry["transactions"] += 1
    out = [
        {
            "module": entry["module"],
            "fee_code": entry["fee_code"],
            "gross": f"{entry['gross']:.2f}",
            "refunded": f"{entry['refunded']:.2f}",
            "net": f"{entry['gross'] - entry['refunded']:.2f}",
            "transactions": entry["transactions"],
        }
        for entry in grouped.values()
    ]
    out.sort(key=lambda row: (row["module"], row["fee_code"]))
    return _rows(
        out,
        gross=_sum_amounts(out, "gross"),
        refunded=_sum_amounts(out, "refunded"),
        net=_sum_amounts(out, "net"),
        row_count=_count(out),
    )


# ------------------------------------------------------------------ 5: dues and overdue renewals


def report_dues_and_overdue(user: Any, f: Filters) -> dict[str, Any]:
    """**5 — Dues and overdue renewals.** One row per open renewal cycle: what is owed, by how
    much, and by when."""
    cycles = (
        AnnualCycle.objects.filter(status="OPEN")
        .select_related("registration__op_zone", "invoice")
        .order_by("renewal_due_on")
    )
    registrations = _registrations_of(user, f)
    allowed = list(registrations.values_list("pk", flat=True))
    # the filter is applied **unconditionally**: a caller with no visible registration has no
    # cycle to see, and skipping the filter would hand them the whole city's renewals
    cycles = cycles.filter(registration_id__in=allowed)
    if f.status:
        cycles = cycles.filter(status=f.status)
    if f.module and f.module != modules.REGISTRATION:
        return _rows([], row_count=0)
    today = timezone.localdate()
    wards = _wards_of_registrations(
        registrations.filter(pk__in={c.registration_id for c in cycles if c.registration_id})
    )
    out = []
    for cycle in cycles:
        invoice = cycle.invoice
        balance = Decimal("0")
        if invoice is not None:
            balance = max(Decimal(invoice.total) - Decimal(invoice.paid_total), Decimal("0"))
        due_on = cycle.renewal_due_on or cycle.period_end
        overdue = balance > 0 and due_on < today
        registration = cycle.registration
        out.append(
            {
                "registration_no": registration.registration_no,
                "zone": _zone_of_registration(registration),
                "ward": wards.get(registration.registration_no, ""),
                "cycle_no": cycle.cycle_no,
                "period_start": cycle.period_start.isoformat(),
                "period_end": cycle.period_end.isoformat(),
                "renewal_due_on": due_on.isoformat() if due_on else "",
                "invoice_no": invoice.invoice_no if invoice else "",
                "due": f"{balance:.2f}",
                "overdue": f"{balance:.2f}" if overdue else "0.00",
                "status": cycle.status,
                "module": modules.REGISTRATION,
            }
        )
    return _rows(
        out,
        due=_sum_amounts(out, "due"),
        overdue=_sum_amounts(out, "overdue"),
        row_count=_count(out),
    )


# ------------------------------------------------------------------ 6: registrations by zone


def report_registrations_by_zone_ward(user: Any, f: Filters) -> dict[str, Any]:
    """**6 — Registrations by zone and ward.** One row per (zone, ward): how many registrations
    there are, how many are eligible and how much is owed."""
    from .selectors import status_qs

    if f.module and f.module != modules.REGISTRATION:
        return _rows([], row_count=0)  # the registrations are the registration module's
    qs = status_qs(user, f, permission=_scope_permission(user, "page.vehicles", OPERATIONS))
    if f.status:
        qs = qs.filter(registration_status=f.status)
    rows_qs = qs.values("op_zone_id", "ward_id").annotate(
        registered=Count("registration_id"),
        eligible=Count("registration_id", filter=Q(legally_eligible=True)),
        overdue=Count("registration_id", filter=Q(overdue_cycles__gt=0)),
        arrears=Sum("arrears"),
    )
    zone_names = {str(z.pk): z.code for z in OpZone.objects.all()}
    wards = _ward_map({r["ward_id"] for r in rows_qs if r["ward_id"]})
    out = []
    for row in rows_qs:
        out.append(
            {
                "zone": zone_names.get(str(row["op_zone_id"]), ""),
                "ward": _ward_number(row["ward_id"], wards) or "",
                "registered": row["registered"],
                "eligible": row["eligible"],
                "overdue": row["overdue"],
                "arrears": f"{Decimal(row['arrears'] or 0):.2f}",
                "module": modules.REGISTRATION,
            }
        )
    out.sort(key=lambda row: (row["zone"], str(row["ward"])))
    return _rows(
        out,
        registered=sum(row["registered"] for row in out),
        eligible=sum(row["eligible"] for row in out),
        overdue=sum(row["overdue"] for row in out),
        arrears=_sum_amounts(out, "arrears"),
        row_count=_count(out),
    )


# ------------------------------------------------------------------ 7: pipeline and clock breaches


def report_pipeline_and_breaches(user: Any, f: Filters) -> dict[str, Any]:
    """**7 — Pipeline and clock breaches.** The applications on their way, each with its
    **effective deadline** and whether that deadline has passed.

    X8.1 (ADR-X61): the deadline is the one the chain really keeps — the registration chain's
    ``Application.sla_due_on`` and the licence chain's open task's ``due_on``."""
    from .selectors import OPEN_FOR_SLA, clock_breached_qs, open_applications_qs

    apps = open_applications_qs(user, f).order_by("effective_due")
    breached_ids = set(clock_breached_qs(user, f).values_list("pk", flat=True))
    out = []
    for application in apps:
        due = getattr(application, "effective_due", None)
        module = report_modules.module_of_application(str(application.type))
        if f.module and module != f.module:
            continue  # the module filter narrows the rows to that module's applications
        if f.status and str(application.state) != f.status:
            continue  # the status is the application's own state
        out.append(
            {
                "application_no": application.application_no,
                "type": application.type,
                "state": application.state,
                "zone": application.op_zone.code if application.op_zone else "",
                "applicant_name_bn": application.applicant_person.name_bn
                if application.applicant_person
                else "",
                "applicant_name_en": application.applicant_person.name_en
                if application.applicant_person
                else "",
                "submitted_at": application.submitted_at.isoformat()
                if application.submitted_at
                else "",
                "sla_due_on": due.isoformat() if due else "",
                "breached": application.pk in breached_ids,
                "module": module,
            }
        )
    by_state: dict[str, int] = {}
    for row in out:
        by_state[row["state"]] = by_state.get(row["state"], 0) + 1
    return _rows(
        out,
        in_review=len(out),
        # the breach count is counted from the **rows**: the tile and the table must show the
        # same applications, so a module filter narrows the breach count as well
        breached=sum(1 for row in out if row["breached"]),
        row_count=_count(out),
        by_state=by_state,
        open_states=list(OPEN_FOR_SLA),
    )


# ------------------------------------------------------------------ 18: chassis not in the system


def report_chassis_not_in_system(user: Any, f: Filters) -> dict[str, Any]:
    """**18 — Applications with a chassis not in the system** (X16). The applications whose chassis
    number the applicant typed because the master did not have it (``CHASSIS_ALLOW_UNKNOWN``), with
    what they typed, in the zones the caller may see. The flag stays after DSCC adds the chassis to
    the master, so the list is also the record of how each one was decided."""
    from .selectors import application_qs

    qs = (
        application_qs(user, f)
        .filter(flags__contains=["CHASSIS_NOT_IN_MASTER"])
        .filter(created_at__date__gte=f.start, created_at__date__lte=f.end)
        .select_related("vehicle", "vehicle__chassis_master")
        .order_by("-created_at")
    )
    if f.status:
        qs = qs.filter(state=f.status)
    if f.maker:
        qs = qs.filter(
            Q(vehicle__manufacturer_name_text__icontains=f.maker)
            | Q(vehicle__chassis_master__manufacturer__name_bn__icontains=f.maker)
            | Q(vehicle__chassis_master__manufacturer__name_en__icontains=f.maker)
        )
    out = []
    for application in qs:
        vehicle = application.vehicle
        out.append(
            {
                "application_no": application.application_no,
                "state": application.state,
                "zone": application.op_zone.code if application.op_zone else "",
                "applicant_name_bn": application.applicant_person.name_bn
                if application.applicant_person
                else "",
                "applicant_name_en": application.applicant_person.name_en
                if application.applicant_person
                else "",
                "chassis_no": (vehicle.chassis_no_raw or vehicle.chassis_no) if vehicle else "",
                "motor_no": (vehicle.motor_no_raw or vehicle.motor_no) if vehicle else "",
                "manufacturer_text": vehicle.manufacturer_name_text if vehicle else "",
                "model_name": (
                    (vehicle.model.model_name if vehicle.model else vehicle.model_name_text)
                    if vehicle
                    else ""
                ),
                "decision": application.chassis_decision,
                "in_master_now": bool(vehicle and vehicle.chassis_master_id),
                "submitted_at": application.submitted_at.isoformat()
                if application.submitted_at
                else "",
            }
        )
    return _rows(
        out,
        row_count=_count(out),
        undecided=sum(1 for row in out if not row["decision"]),
        added_to_master=sum(1 for row in out if row["in_master_now"]),
    )


# ------------------------------------------------------------------ 8: fitness inspections


def report_fitness_inspections(user: Any, f: Filters) -> dict[str, Any]:
    """**8 — Fitness inspections.** One row per fitness certificate: when it was issued, when it
    ends and whether the vehicle is still eligible."""

    certificates = FitnessCertificate.objects.select_related("vehicle__op_zone", "inspection")
    # the certificates are the caller's scope: a zone officer sees their own zones' vehicles
    certificates = _scope_fitness(
        certificates, user, _scope_permission(user, "page.fitness", OPERATIONS)
    )
    if f.op_zones:
        certificates = certificates.filter(vehicle__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        certificates = certificates.filter(
            inspection__application__registration_ward_id__in=_uuid_ids(f.wards)
        )
    if f.capacity:
        certificates = certificates.filter(vehicle__passenger_capacity=f.capacity)
    if f.status:
        certificates = certificates.filter(status=f.status)
    if f.module and f.module != modules.POLICE_FITNESS:
        return _rows([], row_count=0)
    if f.period != "all":
        certificates = certificates.filter(issued_on__gte=f.start, issued_on__lte=f.end)
    plates = {
        str(v["vehicle_id"]): v["plate_no_en"]
        for v in Registration.objects.filter(
            vehicle_id__in={c.vehicle_id for c in certificates}
        ).values("vehicle_id", "plate_no_en")
    }
    out = []
    for certificate in certificates:
        out.append(
            {
                "cert_no": certificate.cert_no,
                "vehicle_plate": plates.get(str(certificate.vehicle_id), ""),
                "status": certificate.status,
                "issued_on": certificate.issued_on.isoformat() if certificate.issued_on else "",
                "valid_until": certificate.valid_until.isoformat()
                if certificate.valid_until
                else "",
                "zone": certificate.vehicle.op_zone.code
                if certificate.vehicle and certificate.vehicle.op_zone
                else "",
                "module": modules.POLICE_FITNESS,
            }
        )
    out.sort(key=lambda row: row["issued_on"], reverse=True)
    return _rows(out, row_count=_count(out))


# ------------------------------------------------------------------ 9: driving licences


def report_driving_licences(user: Any, f: Filters) -> dict[str, Any]:
    """**9 — Driving licences.** One row per driving licence (and learner permit): its holder,
    its number, its validity and its status."""
    from apps.licensing import selectors as licensing_selectors

    licences = licensing_selectors.readable_licences(user)
    if not user_has_permission(user, licensing_selectors.PAGE) and not licences.exists():
        licences = licensing_selectors.staff_licences(user, OPERATIONS)
    licences = licences.filter(kind__in=(LicenceKind.DRIVING, LicenceKind.LEARNER))
    if f.op_zones:
        licences = licences.filter(ward__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        licences = licences.filter(ward_id__in=_uuid_ids(f.wards))
    if f.status:
        licences = licences.filter(status=f.status)
    if f.module and f.module != modules.DRIVING:
        return _rows([], row_count=0)
    if f.period != "all":
        licences = licences.filter(issued_at__gte=f.start_dt, issued_at__lt=f.end_dt)
    out = []
    for licence in licences:
        holder = licence.holder_person
        out.append(
            {
                "licence_no": licence.licence_no,
                "licence_kind": licence.kind,
                "holder_name_bn": holder.name_bn if holder else "",
                "holder_name_en": holder.name_en if holder else "",
                "status": licence.status,
                "issued_at": licence.issued_at.isoformat() if licence.issued_at else "",
                "valid_from": licence.valid_from.isoformat() if licence.valid_from else "",
                "valid_until": licence.valid_until.isoformat() if licence.valid_until else "",
                "zone": licence.ward.op_zone.code if licence.ward and licence.ward.op_zone else "",
                "ward": licence.ward.number if licence.ward else "",
                "module": report_modules.module_of_licence(str(licence.kind)),
            }
        )
    out.sort(key=lambda row: row["issued_at"], reverse=True)
    return _rows(out, row_count=_count(out))


# ------------------------------------------------------------------ 10: manufacturer licences


def report_manufacturer_licences(user: Any, f: Filters) -> dict[str, Any]:
    """**10 — Manufacturer licences and quota.** One row per (manufacturer, model): the model's
    licence and how much of its quota is used."""
    from apps.manufacturing import selectors as manufacturing

    from .datasets import _makers_of

    makers = _makers_of(user, {})
    if not makers.exists():
        return _rows([], row_count=0)
    rows = manufacturing.model_production(makers)
    out = []
    for row in rows:
        if f.status and row["licence_status"] != f.status:
            continue
        if f.module and f.module != modules.MANUFACTURER:
            continue
        out.append(
            {
                "manufacturer_code": row["manufacturer_code"],
                "manufacturer_name_bn": row["manufacturer_name_bn"],
                "manufacturer_name_en": row["manufacturer_name_en"],
                "model_name": row["model_name"],
                "model_status": row["model_status"],
                "licence_no": row["licence_no"],
                "licence_status": row["licence_status"],
                "valid_until": row["valid_until"] or "",
                "quota_total": row["quota_total"] if row["quota_total"] is not None else "",
                "quota_used": row["quota_used"],
                "quota_remaining": row["quota_remaining"]
                if row["quota_remaining"] is not None
                else "",
                "module": modules.MANUFACTURER,
            }
        )
    return _rows(
        out,
        quota_total=sum(int(r["quota_total"] or 0) for r in out),
        quota_used=sum(int(r["quota_used"] or 0) for r in out),
        row_count=_count(out),
    )


# ------------------------------------------------------------------ 11: chassis ↔ registration


def report_chassis_registrations(user: Any, f: Filters) -> dict[str, Any]:
    """**11 — Chassis ↔ registration.** One row per chassis: who made it, who bought it and which
    registration it ended up on.

    The audience is the DSCC and the manufacturers (ADR-X49) — the rows carry the owner's and the
    buyer's NID in full."""
    from apps.manufacturing import selectors as manufacturing

    from .datasets import _makers_of

    makers = _makers_of(user, {})
    if not makers.exists():
        return _rows([], row_count=0)
    rows = manufacturing.chassis_registrations(makers)
    out = []
    for row in rows:
        if f.module and f.module != modules.MANUFACTURER:
            continue
        if f.status and str(row.get("status") or "") != f.status:
            continue  # the status is the chassis's own state
        if f.op_zones and str(row.get("zone_id") or "") not in f.op_zones:
            continue  # the zone the chassis's vehicle stands in
        if f.wards and str(row.get("ward_id") or "") not in f.wards:
            continue  # the ward the chassis's vehicle stands in
        out.append(
            {
                "chassis_no": row["chassis_no"],
                "manufacturer": row["manufacturer"],
                "model_name": row["model_name"],
                "approval_status": row["approval_status"],
                "status": row["status"],
                "sale_date": row["sale_date"] or "",
                "buyer_nid": row["buyer_nid"],
                "registration_no": row["registration_no"],
                "owner_name": row["owner_name"],
                "owner_nid": row["owner_nid"],
                "zone": row["zone"],
                "ward": row["ward"],
                "module": modules.MANUFACTURER,
            }
        )
    return _rows(out, row_count=_count(out))


# ------------------------------------------------------------------ 12: garages and charging points


def report_garages_and_charging(user: Any, f: Filters) -> dict[str, Any]:
    """**12 — Garages and charging points.** One row per place: its licence, its validity, how
    full it is and whether it has charging."""
    out = []
    garages = Garage.objects.select_related("ward__op_zone", "owner_person")
    # the places are the caller's scope: a zone officer sees their own zones' places
    garages = _scoped_places(garages, user, "page.garages", "garage.manage", OPERATIONS)
    if f.wards:
        garages = garages.filter(ward_id__in=_uuid_ids(f.wards))
    if f.op_zones:
        garages = garages.filter(ward__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.status:
        garages = garages.filter(status=f.status)
    if f.module and f.module != modules.GARAGE:
        garages = Garage.objects.none()
    today = timezone.localdate()
    for garage in garages:
        occupied = garage.vehicle_links.filter(is_primary=True, period__contains=today).count()
        out.append(
            {
                "place_kind": "GARAGE",
                "place_no": garage.garage_no,
                "name_bn": garage.name_bn,
                "name_en": garage.name_en,
                "ward": garage.ward.number if garage.ward else "",
                "zone": garage.ward.op_zone.code if garage.ward and garage.ward.op_zone else "",
                "capacity": garage.capacity,
                "occupied": occupied,
                "has_charging": garage.has_charging,
                "licence_no": garage.licence_no,
                "licence_valid_to": garage.licence_valid_to.isoformat()
                if garage.licence_valid_to
                else "",
                "status": garage.status,
                "module": modules.GARAGE,
            }
        )
    points = ChargingPoint.objects.select_related("ward__op_zone", "owner_person")
    # the places are the caller's scope: a zone officer sees their own zones' places
    points = _scoped_places(points, user, "page.garages", "garage.manage", OPERATIONS)
    if f.wards:
        points = points.filter(ward_id__in=_uuid_ids(f.wards))
    if f.op_zones:
        points = points.filter(ward__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.status:
        points = points.filter(status=f.status)
    if f.module and f.module != modules.GARAGE:
        points = ChargingPoint.objects.none()
    for point in points:
        out.append(
            {
                "place_kind": "CHARGING",
                "place_no": "",
                "name_bn": point.name_bn,
                "name_en": point.name_en,
                "ward": point.ward.number if point.ward else "",
                "zone": point.ward.op_zone.code if point.ward and point.ward.op_zone else "",
                "capacity": point.capacity,
                "occupied": 0,
                "has_charging": True,
                "licence_no": point.licence_no,
                "licence_valid_to": point.licence_valid_to.isoformat()
                if point.licence_valid_to
                else "",
                "status": point.status,
                "module": modules.GARAGE,
            }
        )
    out.sort(key=lambda row: (row["place_kind"], row["name_en"]))
    return _rows(
        out,
        garages=sum(1 for r in out if r["place_kind"] == "GARAGE"),
        charging_points=sum(1 for r in out if r["place_kind"] == "CHARGING"),
        row_count=_count(out),
    )


# ------------------------------------------------------------------ 13: fines


def report_fines(user: Any, f: Filters) -> dict[str, Any]:
    """**13 — Fines**: filed, paid and unpaid, by offence and by payer type.

    One row per case: the offence, the fine, who pays it and whether it is paid. The **paid**
    figure is the case's fine invoice's paid total — the same money the revenue reports count —
    so the fines and the revenue cannot disagree about what was collected."""
    from apps.enforcement import selectors as enforcement_selectors

    cases = enforcement_selectors.readable_cases(user)
    if not any(user_has_permission(user, code) for code in enforcement_selectors.READ_CASES):
        # B-128: who may run the report but has no case page (auditor, report viewer) reads it
        # with the scope of the report's own permission, not an empty table
        cases = enforcement_selectors.scoped_cases(user, OPERATIONS)
    if f.op_zones:
        ids = _uuid_ids(f.op_zones)
        cases = cases.filter(
            Q(registration__op_zone_id__in=ids) | Q(application__op_zone_id__in=ids)
        )
    if f.wards:
        ids = _uuid_ids(f.wards)
        cases = cases.filter(
            Q(ward_id__in=ids)
            | Q(
                ward__isnull=True,
                registration__vehicle__applications__registration_ward_id__in=ids,
            )
        )
    if f.capacity:
        cases = cases.filter(registration__vehicle__passenger_capacity=f.capacity)
    if f.status:
        cases = cases.filter(status=f.status)
    if f.module and f.module != modules.ENFORCEMENT:
        return _rows([], row_count=0)
    if f.period != "all":
        cases = cases.filter(filed_at__gte=f.start_dt, filed_at__lt=f.end_dt)
    rows = (
        enforcement_selectors.case_queryset()
        .select_related("registration__op_zone", "application__op_zone", "offence_type")
        .filter(pk__in=cases.values("pk"))
    )
    out = []
    for case in rows.order_by("-filed_at"):
        invoice = case.fine_invoice
        paid = Decimal(invoice.paid_total) if invoice is not None else Decimal("0")
        owed = max(Decimal(case.fine_amount) - paid, Decimal("0"))
        if invoice is not None:
            if invoice.status == InvoiceStatus.REFUNDED:
                paid, owed = Decimal("0"), Decimal("0")  # given back, and not billed again
            elif invoice.status in OPEN_INVOICE_STATUSES:
                owed = max(invoice.total - paid, Decimal("0"))  # the VAT is owed too
        place = case.registration or case.application
        zone = place.op_zone if place else None
        payer = case.owner_person
        out.append(
            {
                "case_no": case.case_no,
                "offence_code": case.offence_type.offence_code,
                "offence": case.offence_type.title_en,
                "subject_type": case.subject_type,
                "payer_name": (payer.name_en or payer.name_bn) if payer else "",
                "payer_type": case.payer_role,
                "payment_status": invoice.status if invoice else "",
                "ward": case.ward.number if case.ward else "",
                "zone": zone.code if zone else "",
                "status": case.status,
                "fine_amount": f"{Decimal(case.fine_amount):.2f}",
                "paid": f"{paid:.2f}",
                "unpaid": f"{owed:.2f}",
                "filed_at": case.filed_at.isoformat() if case.filed_at else "",
                "module": modules.ENFORCEMENT,
            }
        )
    return _rows(
        out,
        filed=_count(out),
        fine_amount=_sum_amounts(out, "fine_amount"),
        paid=_sum_amounts(out, "paid"),
        unpaid=_sum_amounts(out, "unpaid"),
        row_count=_count(out),
    )


# ------------------------------------------------------------------ the catalogue

REPORTS: tuple[ReportSpec, ...] = (
    ReportSpec(
        key="revenue-by-application",
        number=1,
        title_bn="আবেদন বা অনুরোধ অনুযায়ী রাজস্ব",
        title_en="Revenue by application or request",
        description_bn="প্রতিটি আবেদন বা অনুরোধের রাজস্ব, ফেরত বাদ দিয়ে।",
        description_en="The revenue of each application or request, refunds netted off.",
        permissions=("report.revenue", "page.revenue"),
        filters=COMMON_FILTERS,
        builder=report_revenue_by_application,
        status_options=MONEY_STATES,
        columns=(
            "application_no",
            "invoice_no",
            "invoice_kind",
            "zone",
            "payee",
            "module",
            "gross",
            "refunded",
            "net",
            "transactions",
        ),
    ),
    ReportSpec(
        key="revenue-by-registration",
        number=2,
        title_bn="নিবন্ধন ও ওয়ার্ড অনুযায়ী রাজস্ব",
        title_en="Revenue by registration and ward",
        description_bn="প্রতিটি নিবন্ধনের রাজস্ব, ওয়ার্ডসহ।",
        description_en="The revenue of each registration, with its ward.",
        permissions=("report.revenue", "page.revenue"),
        filters=COMMON_FILTERS,
        builder=report_revenue_by_registration,
        status_options=MONEY_STATES,
        columns=(
            "registration_no",
            "ward",
            "zone",
            "payee",
            "module",
            "gross",
            "refunded",
            "net",
        ),
    ),
    ReportSpec(
        key="revenue-summary",
        number=3,
        title_bn="রাজস্ব সারসংক্ষেপ",
        title_en="Revenue summary",
        description_bn="ফি কোড, চ্যানেল ও প্রাপক অনুযায়ী রাজস্বের সারসংক্ষেপ।",
        description_en="The revenue of the period, by fee code, channel and payee.",
        permissions=("report.revenue", "page.revenue"),
        filters=COMMON_FILTERS,
        builder=report_revenue_summary,
        status_options=MONEY_STATES,
        columns=("breakdown", "key", "gross", "refunded", "net", "module"),
    ),
    ReportSpec(
        key="licence-fee-revenue",
        number=4,
        title_bn="মডিউল অনুযায়ী লাইসেন্স ফির রাজস্ব",
        title_en="Licence fee revenue by module",
        description_bn="লাইসেন্স ফির রাজস্ব, মডিউল ও ফি কোড অনুযায়ী।",
        description_en="The licence fee revenue, by module and fee code.",
        permissions=("report.revenue", "page.revenue"),
        filters=COMMON_FILTERS,
        builder=report_licence_fee_revenue,
        status_options=MONEY_STATES,
        columns=("module", "fee_code", "gross", "refunded", "net", "transactions"),
    ),
    ReportSpec(
        key="dues-and-overdue-renewals",
        number=5,
        title_bn="বকেয়া ও মেয়াদোত্তীর্ণ নবায়ন",
        title_en="Dues and overdue renewals",
        description_bn="খোলা নবায়ন চক্রের বকেয়া, মেয়াদ ও মেয়াদোত্তীর্ণের তালিকা।",
        description_en="The open renewal cycles: what is owed, by when, and what is overdue.",
        permissions=("report.operations", "page.vehicles"),
        filters=NOW_FILTERS,
        builder=report_dues_and_overdue,
        status_options=CYCLE_STATES,
        columns=(
            "registration_no",
            "zone",
            "ward",
            "cycle_no",
            "renewal_due_on",
            "invoice_no",
            "due",
            "overdue",
            "status",
        ),
    ),
    ReportSpec(
        key="registrations-by-zone-ward",
        number=6,
        title_bn="অঞ্চল ও ওয়ার্ড অনুযায়ী নিবন্ধন",
        title_en="Registrations by zone and ward",
        description_bn="অঞ্চল ও ওয়ার্ড অনুযায়ী নিবন্ধনের সংখ্যা, যোগ্যতা ও বকেয়া।",
        description_en="Registrations by zone and ward: the counts, the eligibility and the dues.",
        permissions=("report.operations", "page.vehicles"),
        filters=NOW_FILTERS,
        builder=report_registrations_by_zone_ward,
        status_options=REGISTRATION_STATES,
        columns=("zone", "ward", "registered", "eligible", "overdue", "arrears"),
    ),
    ReportSpec(
        key="pipeline-and-clock-breaches",
        number=7,
        title_bn="পাইপলাইন ও সময়সীমা অতিক্রান্ত",
        title_en="Pipeline and clock breaches",
        description_bn="চলমান আবেদনগুলোর ধাপ, মেয়াদ ও মেয়াদ অতিক্রম।",
        description_en=(
            "The applications on their way: their stage, their deadline and the breaches."
        ),
        permissions=("report.operations", "page.applications"),
        filters=NOW_FILTERS,
        builder=report_pipeline_and_breaches,
        status_options=APPLICATION_STATES,
        columns=(
            "application_no",
            "type",
            "state",
            "zone",
            "applicant_name_bn",
            "applicant_name_en",
            "submitted_at",
            "sla_due_on",
            "breached",
            "module",
        ),
    ),
    ReportSpec(
        key="fitness-inspections",
        number=8,
        title_bn="ফিটনেস পরিদর্শন",
        title_en="Fitness inspections",
        description_bn="ফিটনেস সনদের তালিকা, ইস্যু ও মেয়াদ সহ।",
        description_en="The fitness certificates, with their issue and validity dates.",
        permissions=("report.operations", "page.fitness"),
        filters=COMMON_FILTERS,
        builder=report_fitness_inspections,
        status_options=FITNESS_STATES,
        columns=(
            "cert_no",
            "vehicle_plate",
            "status",
            "issued_on",
            "valid_until",
            "zone",
        ),
    ),
    ReportSpec(
        key="driving-licences",
        number=9,
        title_bn="ড্রাইভিং লাইসেন্স",
        title_en="Driving licences",
        description_bn="ড্রাইভিং লাইসেন্স ও লার্নার পারমিটের তালিকা।",
        description_en="The driving licences and learner permits, with their validity.",
        permissions=("report.operations", "page.licences"),
        filters=COMMON_FILTERS,
        builder=report_driving_licences,
        status_options=LICENCE_STATES,
        columns=(
            "licence_no",
            "licence_kind",
            "holder_name_bn",
            "holder_name_en",
            "status",
            "issued_at",
            "valid_from",
            "valid_until",
            "zone",
            "ward",
        ),
    ),
    ReportSpec(
        key="manufacturer-licences-and-quota",
        makers_only=True,
        number=10,
        title_bn="প্রস্তুতকারকের লাইসেন্স ও কোটা",
        title_en="Manufacturer licences and quota",
        description_bn="প্রতিটি মডেলের লাইসেন্স, কোটা ও কোটার ব্যবহার।",
        description_en="Each model's licence, its quota and the quota used.",
        permissions=("report.operations", "page.manufacturer"),
        # a manufacturer's models are not placed in a ward, so the ward filter cannot narrow
        # this report and the filter bar does not offer it
        filters=("module", "status"),
        builder=report_manufacturer_licences,
        status_options=LICENCE_STATES,
        columns=(
            "manufacturer_code",
            "manufacturer_name_bn",
            "manufacturer_name_en",
            "model_name",
            "model_status",
            "licence_no",
            "licence_status",
            "valid_until",
            "quota_total",
            "quota_used",
            "quota_remaining",
        ),
    ),
    ReportSpec(
        key="chassis-registrations",
        makers_only=True,
        number=11,
        title_bn="চেসিস ও নিবন্ধনের সম্পর্ক",
        title_en="Chassis and registration",
        description_bn="কোন চেসিস কোন নিবন্ধনে গেছে, ক্রেতা ও মালিকসহ।",
        description_en="Which chassis went to which registration, with the buyer and the owner.",
        permissions=("report.operations", "page.manufacturer"),
        filters=NOW_FILTERS,
        builder=report_chassis_registrations,
        status_options=CHASSIS_STATES,
        columns=(
            "chassis_no",
            "manufacturer",
            "model_name",
            "approval_status",
            "status",
            "sale_date",
            "buyer_nid",
            "registration_no",
            "owner_name",
            "owner_nid",
            "zone",
            "ward",
        ),
    ),
    ReportSpec(
        key="garages-and-charging-points",
        number=12,
        title_bn="গ্যারেজ ও চার্জিং পয়েন্ট",
        title_en="Garages and charging points",
        description_bn="গ্যারেজ ও চার্জিং পয়েন্টের লাইসেন্স, ধারণক্ষমতা ও ভরাটি অবস্থা।",
        description_en="The garages and charging points: their licences, capacity and occupancy.",
        permissions=("report.operations", "page.garages"),
        filters=NOW_FILTERS,
        builder=report_garages_and_charging,
        status_options=PLACE_STATES,
        columns=(
            "place_kind",
            "place_no",
            "name_bn",
            "name_en",
            "ward",
            "zone",
            "capacity",
            "occupied",
            "has_charging",
            "licence_no",
            "licence_valid_to",
            "status",
        ),
    ),
    ReportSpec(
        key="fines",
        number=13,
        title_bn="জরিমানা",
        title_en="Fines",
        description_bn="দাখিল করা জরিমানা, পরিশোধিত ও অপরিশোধিত, অপরাধ ও পরিশোধকারীর ধরনে।",
        description_en="The fines filed, paid and unpaid, by offence and payer type.",
        permissions=("report.operations", "case.view"),
        filters=COMMON_FILTERS,
        builder=report_fines,
        status_options=CASE_STATES,
        columns=(
            "case_no",
            "offence_code",
            "offence",
            "subject_type",
            "payer_name",
            "payer_type",
            "payment_status",
            "ward",
            "zone",
            "status",
            "fine_amount",
            "paid",
            "unpaid",
            "filed_at",
        ),
    ),
)

# ------------------------------------------------------------ 14-17: plates and chips (X13.5)


def _tag_report(
    read: Callable[[Any, Filters], tuple[list[dict[str, Any]], dict[str, Any]]],
) -> Callable[[Any, Filters], dict[str, Any]]:
    def build(user: Any, f: Filters) -> dict[str, Any]:
        rows, totals = read(user, f)
        return _rows(rows, **totals)

    return build


REPORTS = (
    *REPORTS,
    ReportSpec(
        key="tag-chips",
        makers_only=True,
        number=14,
        title_bn="চেসিস চিপ: প্রস্তুতকারক ও মডেল অনুযায়ী",
        title_en="Chassis chips by manufacturer and model",
        description_bn="কত চিপ বরাদ্দ, হস্তান্তর, বসানো ও যাচাই হয়েছে, মডেলের কোটার বিপরীতে।",
        description_en="How many chips were allocated, handed over, installed and verified, "
        "against the model's quota.",
        permissions=("report.operations", "tags.view", "page.manufacturer"),
        filters=(),
        builder=_tag_report(tag_reports.chips_by_model),
        columns=(
            "manufacturer_code",
            "manufacturer_name_bn",
            "manufacturer_name_en",
            "model_name",
            "quota_total",
            "chips_allocated",
            "chips_handed_over",
            "chips_installed",
            "chips_verified",
            "chips_waiting",
        ),
    ),
    ReportSpec(
        key="tag-plates",
        number=15,
        title_bn="স্মার্ট প্লেট ও পুরোনো প্লেট",
        title_en="Smart plates and old plates",
        description_bn="অঞ্চল অনুযায়ী কত প্লেট অর্ডার, বাঁধা ও লাগানো হয়েছে এবং কত পুরোনো প্লেট বাকি।",
        description_en="Per zone: plates ordered, bound and fitted, and the old plates left.",
        permissions=("report.operations", "tags.view"),
        filters=("op_zone",),
        builder=_tag_report(tag_reports.plates_by_zone),
        columns=(
            "zone",
            "registrations",
            "plates_ordered",
            "plates_bound",
            "plates_fitted",
            "old_plates",
            "old_plates_due",
        ),
    ),
    ReportSpec(
        key="tag-alarms",
        number=16,
        title_bn="অমিল ও আটকানো ট্যাগ: সময় ও অঞ্চল অনুযায়ী",
        title_en="Mismatches and blocked tags over time, by zone",
        description_bn="প্রতিদিন ও অঞ্চল ধরে প্লেট ও চিপ অমিল, নকলের সন্দেহ, টেম্পার ও আটকানো ট্যাগ।",
        description_en="Per day and zone: plate and chip mismatches, cloned tags, tamper and "
        "blocked tags.",
        permissions=("report.operations", "tags.view"),
        filters=("period", "from", "to"),
        builder=_tag_report(tag_reports.alarms_by_zone),
        columns=(
            "day",
            "zone",
            "plate_mismatches",
            "chip_mismatches",
            "clone_suspected",
            "tamper_open",
            "tags_blocked",
        ),
    ),
    ReportSpec(
        key="tag-readers",
        number=17,
        title_bn="রিডারের কাজ ও নজরদারির ঘটনা",
        title_en="Reader activity and watch events",
        description_bn="প্রতিটি রিডার কত পড়েছে এবং তা থেকে নজরদারির তালিকায় কী উঠেছে।",
        description_en="What each reader read and what it raised on the watch list.",
        permissions=("tags.manage_readers", "page.watch"),
        filters=("period", "from", "to"),
        builder=_tag_report(tag_reports.readers_activity),
        columns=(
            "reader_code",
            "reader_name",
            "reader_kind",
            "reader_status",
            "last_seen_at",
            "reads",
            "proven_reads",
            "watch_events",
            "watch_open",
            "watch_cases",
            "watch_dismissed",
        ),
    ),
    ReportSpec(
        key="chassis-not-in-system",
        number=18,
        title_bn="চেসিস সিস্টেমে নেই এমন আবেদন",
        title_en="Applications with a chassis not in the system",
        description_bn=(
            "আবেদনকারী নিজে চেসিস নম্বর লিখেছেন এবং তালিকায় ছিল না: তাঁর লেখা তথ্য ও অনুমোদনকারীর সিদ্ধান্ত।"
        ),
        description_en=(
            "Applications whose chassis the applicant typed because the master lacked it: "
            "what they typed and the approver's decision."
        ),
        permissions=("report.operations", "page.applications"),
        filters=(*COMMON_FILTERS, "maker"),
        builder=report_chassis_not_in_system,
        status_options=APPLICATION_STATES,
        columns=(
            "application_no",
            "state",
            "zone",
            "applicant_name_bn",
            "applicant_name_en",
            "chassis_no",
            "motor_no",
            "manufacturer_text",
            "model_name",
            "decision",
            "submitted_at",
        ),
    ),
)

BY_KEY: dict[str, ReportSpec] = {spec.key: spec for spec in REPORTS}


def catalogue(user: Any) -> list[dict[str, Any]]:
    """The reports the caller may run, in the prompt's order."""
    return [
        {
            "key": spec.key,
            "number": spec.number,
            "title_bn": spec.title_bn,
            "title_en": spec.title_en,
            "description_bn": spec.description_bn,
            "description_en": spec.description_en,
            "permissions": list(spec.permissions),
            "filters": list(spec.filters),
            "columns": list(spec.columns),
            "export_formats": list(spec.export_formats),
            # the states the status filter may narrow to — so the filter bar offers a list
            # instead of a free-text box (X8.1's review)
            "status_options": list(spec.status_options),
        }
        for spec in REPORTS
        if spec.offered_to(user)
    ]


def get_report(key: str) -> ReportSpec | None:
    return BY_KEY.get(key)


def run(key: str, user: Any, f: Filters) -> dict[str, Any]:
    """Run one report. Raises ``KeyError`` for an unknown key; the caller checks the permission."""
    spec = BY_KEY[key]
    result = spec.builder(user, f)
    result.setdefault("rows", [])
    result.setdefault("totals", {})
    result["key"] = spec.key
    result["columns"] = list(spec.columns)
    return result
