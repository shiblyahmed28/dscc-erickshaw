"""Reports builder datasets (W11.1).

Each dataset maps a column id to a (bn, en) label and exposes ``rows(user, definition)`` which
returns a list of dicts keyed by column id, already scoped to the caller's organisation/division
and narrowed by the definition's filters + period. Only whitelisted columns are ever emitted, so a
saved definition cannot leak a field the caller is not entitled to see.
"""

from collections.abc import Iterable, Mapping
from dataclasses import replace
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Count, F, Q, QuerySet, Sum
from django.utils import timezone

from apps.compliance.models import FitnessCertificate
from apps.core import modules, pii
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import user_has_permission
from apps.enforcement import selectors as enforcement_selectors
from apps.finance import selectors as finance_selectors
from apps.finance.enums import OPEN_INVOICE_STATUSES, InvoiceStatus, PaymentStatus
from apps.finance.models import Invoice, Payment
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import ChassisMaster, DriverAssignment, Manufacturer, Registration
from apps.geo.models import Ward
from apps.iam.enums import ScopeType
from apps.iam.models import User, organisation_kind_of
from apps.iam.scoping import scope_queryset
from apps.iam.selectors import effective_access, is_super_admin
from apps.person.models import DriverProfile, Person
from apps.police.models import InspectionBooking
from apps.workflow.models import Application

from . import filters as report_filters
from . import labels as report_labels
from . import report_modules
from . import selectors as report_selectors
from .filters import Filters
from .scope import DASHBOARD

ALL_DATES = "all"

# ------------------------------------------------------------------ column registry

# (id, label_bn, label_en)
_COLUMNS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "APPLICATIONS": (
        ("application_no", "আবেদন নম্বর", "Application no."),
        ("type", "প্রকার", "Type"),
        ("state", "অবস্থা", "State"),
        ("zone", "অঞ্চল", "Zone"),
        ("applicant_name_bn", "আবেদনকারী (বাংলা)", "Applicant name (bn)"),
        ("applicant_name_en", "আবেদনকারী (ইংরেজি)", "Applicant name (en)"),
        ("submitted_at", "জমা করা হয়েছে", "Submitted at"),
        ("sla_due_on", "এসএলএ শেষ", "SLA due on"),
    ),
    "PAYMENTS": (
        ("invoice_no", "চালান নম্বর", "Invoice no."),
        ("kind", "প্রকার", "Kind"),
        ("amount", "পরিমাণ", "Amount"),
        ("payee", "প্রাপক", "Payee"),
        ("channel", "চ্যানেল", "Channel"),
        ("paid_at", "পরিশোধিত হয়েছে", "Paid at"),
        ("registration_no", "নিবন্ধন নম্বর", "Registration no."),
    ),
    "INVOICES_DUES": (
        ("invoice_no", "চালান নম্বর", "Invoice no."),
        ("kind", "প্রকার", "Kind"),
        ("total", "মোট পরিমাণ", "Total"),
        ("paid_total", "পরিশোধিত", "Paid"),
        ("due", "বকেয়া", "Due"),
        ("overdue", "মেয়াদোত্তীর্ণ বকেয়া", "Overdue"),
        ("due_date", "পরিশোধের শেষ তারিখ", "Due date"),
        ("payee", "প্রাপক", "Payee"),
        ("status", "অবস্থা", "Status"),
        ("registration_no", "নিবন্ধন নম্বর", "Registration no."),
        ("zone", "অঞ্চল", "Zone"),
    ),
    "FITNESS": (
        ("cert_no", "সার্টিফিকেট নম্বর", "Certificate no."),
        ("vehicle_plate", "যানবাহনের প্লেট", "Vehicle plate"),
        ("status", "অবস্থা", "Status"),
        ("issued_on", "ইস্যু করা হয়েছে", "Issued on"),
        ("valid_until", "মেয়াদ শেষ", "Valid until"),
        ("zone", "অঞ্চল", "Zone"),
    ),
    "BOOKINGS": (
        ("booking_no", "আবেদন নম্বর", "Application no."),
        ("vehicle_plate", "যানবাহনের প্লেট", "Vehicle plate"),
        ("place", "স্থান", "Place"),
        ("scheduled_on", "নির্ধারিত তারিখ", "Scheduled on"),
        ("status", "অবস্থা", "Status"),
        ("division", "ভাগ", "Division"),
    ),
    "VEHICLES": (
        ("registration_no", "নিবন্ধন নম্বর", "Registration no."),
        ("plate_no", "প্লেট নম্বর", "Plate no."),
        ("zone", "অঞ্চল", "Zone"),
        ("ward", "ওয়ার্ড", "Ward"),
        ("capacity", "ক্ষমতা", "Capacity"),
        ("registration_status", "নিবন্ধনের অবস্থা", "Registration status"),
        ("legally_eligible", "আইনগতভাবে যোগ্য", "Legally eligible"),
        ("arrears", "বকেয়া", "Arrears"),
    ),
    "OWNERS": (
        ("name_bn", "নাম (বাংলা)", "Name (bn)"),
        ("name_en", "নাম (ইংরেজি)", "Name (en)"),
        ("nid", "এনআইডি", "NID"),
        ("vehicle_count", "যানবাহনের সংখ্যা", "Vehicle count"),
        ("zone", "অঞ্চল", "Zone"),
    ),
    "DRIVERS": (
        ("name_bn", "নাম (বাংলা)", "Name (bn)"),
        ("name_en", "নাম (ইংরেজি)", "Name (en)"),
        ("driver_no", "ড্রাইভার নম্বর", "Driver no."),
        ("licence_no", "লাইসেন্স নম্বর", "Licence no."),
        ("licence_status", "লাইসেন্সের অবস্থা", "Licence status"),
    ),
    "CHASSIS": (
        ("chassis_no", "চেসিস নম্বর", "Chassis no."),
        ("make", "প্রস্তুতকারক", "Make"),
        ("model", "মডেল", "Model"),
        ("status", "অবস্থা", "Status"),
        # X5.5: the production picture of a chassis (who made it, was it sold, is it registered)
        ("manufacturer_code", "প্রস্তুতকারকের কোড", "Manufacturer code"),
        ("model_name", "অনুমোদিত মডেল", "Approved model"),
        ("approval_status", "অনুমোদনের অবস্থা", "Approval status"),
        ("sale_date", "বিক্রয়ের তারিখ", "Sale date"),
        ("buyer_nid", "ক্রেতার এনআইডি", "Buyer NID"),
        ("registration_no", "নিবন্ধন নম্বর", "Registration no."),
        ("owner_name", "মালিকের নাম", "Owner name"),
        ("owner_nid", "মালিকের এনআইডি", "Owner NID"),
        ("zone", "অঞ্চল", "Zone"),
        ("ward", "ওয়ার্ড", "Ward"),
        ("frozen", "ফ্রিজ", "Frozen"),
    ),
    "MODEL_LICENCES": (
        ("manufacturer_code", "প্রস্তুতকারকের কোড", "Manufacturer code"),
        ("manufacturer_name_bn", "প্রস্তুতকারক (বাংলা)", "Manufacturer (bn)"),
        ("manufacturer_name_en", "প্রস্তুতকারক (ইংরেজি)", "Manufacturer (en)"),
        ("model_name", "মডেল", "Model"),
        ("model_status", "মডেলের অবস্থা", "Model status"),
        ("licence_no", "লাইসেন্স নম্বর", "Licence no."),
        ("licence_status", "লাইসেন্সের অবস্থা", "Licence status"),
        ("valid_until", "মেয়াদ শেষ", "Valid until"),
        ("quota_total", "মোট কোটা", "Quota total"),
        ("quota_used", "ব্যবহৃত কোটা", "Quota used"),
        ("quota_remaining", "অবশিষ্ট কোটা", "Quota remaining"),
        ("chassis_created", "তৈরি চেসিস", "Chassis created"),
        ("chassis_approved", "অনুমোদিত চেসিস", "Chassis approved"),
        ("chassis_sold", "বিক্রীত চেসিস", "Chassis sold"),
        ("chassis_registered", "নিবন্ধিত চেসিস", "Chassis registered"),
        ("chassis_frozen", "ফ্রিজ চেসিস", "Chassis frozen"),
    ),
    "CASES": (
        ("case_no", "মামলা নম্বর", "Case no."),
        ("offence_code", "অপরাধ কোড", "Offence code"),
        ("offence", "অপরাধ", "Offence"),
        ("subject_type", "বিষয়", "Subject type"),
        ("payer_name", "জরিমানা পরিশোধকারী", "Fine payer"),
        ("payer_type", "পরিশোধকারীর ধরন", "Payer type"),
        ("payment_status", "পরিশোধের অবস্থা", "Payment status"),
        ("ward", "ওয়ার্ড", "Ward"),
        ("zone", "অঞ্চল", "Zone"),
        ("status", "অবস্থা", "Status"),
        ("fine_amount", "জরিমানার পরিমাণ", "Fine amount"),
        ("filed_at", "দাখিল করা হয়েছে", "Filed at"),
    ),
    "ACCIDENTS": (
        ("accident_no", "দুর্ঘটনা নম্বর", "Accident no."),
        ("vehicle_plate", "যানবাহনের প্লেট", "Vehicle plate"),
        ("accident_date", "দুর্ঘটনার তারিখ", "Accident date"),
        ("location", "স্থান", "Location"),
        ("status", "অবস্থা", "Status"),
    ),
}

_DATASET_LABELS = {
    "APPLICATIONS": ("আবেদন", "Applications"),
    "PAYMENTS": ("পেমেন্ট", "Payments by payee/channel"),
    "INVOICES_DUES": ("চালান ও বকেয়া", "Invoices and dues"),
    "FITNESS": ("ফিটনেস", "Fitness"),
    "BOOKINGS": ("পরিদর্শন বুকিং", "Inspection bookings"),
    "VEHICLES": ("যানবাহন", "Vehicles"),
    "OWNERS": ("মালিক", "Owners"),
    "DRIVERS": ("চালক", "Drivers"),
    "CHASSIS": ("চেসিস", "Chassis"),
    "MODEL_LICENCES": ("মডেল লাইসেন্স ও কোটা", "Model licences and quota"),
    "CASES": ("মামলা", "Cases"),
    "ACCIDENTS": ("দুর্ঘটনা", "Accidents"),
}
_COLUMN_IDS: dict[str, tuple[str, ...]] = {
    dataset: tuple(cid for cid, _, _ in cols) for dataset, cols in _COLUMNS.items()
}


def column_labels(dataset: str) -> tuple[tuple[str, str, str], ...]:
    """All (id, label_bn, label_en) for a dataset, in order.

    The dataset's own label wins (the chassis sheet's ``model_name`` is the *approved model*,
    the model-licence sheet's is the *model*); where the dataset has none, the **one** registry
    (``apps.reports.labels``) supplies it — so a column added to a dataset without a label of its
    own still gets a real Bangla heading."""
    out: list[tuple[str, str, str]] = []
    for cid, bn, en in _COLUMNS[dataset]:
        registry_bn, registry_en = report_labels.label(cid)
        out.append((cid, bn or registry_bn, en or registry_en))
    return tuple(out)


def column_ids(dataset: str) -> tuple[str, ...]:
    """Column ids for a dataset, in order."""
    return _COLUMN_IDS[dataset]


def _scope_permission(user: User, *permissions: str) -> str:
    return next(
        (permission for permission in permissions if user_has_permission(user, permission)),
        permissions[0],
    )


def _uuid_ids(values: Iterable[object]) -> list[UUID]:
    return [UUID(str(value)) for value in values]


# ------------------------------------------------------------------ row builders


def _scope_zone_ids(user: User, permission: str) -> list[str] | None:
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return []
    if any(scope.type == ScopeType.ALL for scope in scopes):
        return None
    ids = {str(i) for scope in scopes if scope.type == ScopeType.OP_ZONE for i in scope.ids}
    for scope in scopes:
        if scope.type == ScopeType.WARD:
            ids.update(
                str(i)
                for i in Ward.objects.filter(pk__in=_uuid_ids(scope.ids)).values_list(
                    "op_zone_id", flat=True
                )
            )
        elif scope.type == ScopeType.POLICE_DIVISION:
            from apps.police.models import PoliceDivisionWard

            wards = PoliceDivisionWard.objects.filter(division_id__in=_uuid_ids(scope.ids)).values(
                "ward_id"
            )
            ids.update(
                str(i)
                for i in Ward.objects.filter(pk__in=wards).values_list("op_zone_id", flat=True)
            )
    return sorted(ids)


# which saved filters each dataset really applies; any other is refused, never ignored
SUPPORTED_FILTERS: dict[str, frozenset[str]] = {
    "APPLICATIONS": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    "PAYMENTS": frozenset({"op_zone", "ward", "capacity", "module"}),  # only successful payments
    "INVOICES_DUES": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    "FITNESS": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    "BOOKINGS": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    "VEHICLES": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    "OWNERS": frozenset({"op_zone", "ward", "capacity"}),
    "DRIVERS": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    "CHASSIS": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    # a production row is a model, not a place: it has a capacity and a status, but no zone
    # and no ward, so those filters are not offered (ADR-X46). The model's own status is a
    # separate thing from the licence's status, so it has its own filter.
    "MODEL_LICENCES": frozenset({"capacity", "status", "model_status", "module"}),
    "CASES": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
    "ACCIDENTS": frozenset({"op_zone", "ward", "capacity", "status", "module"}),
}
NARROWING_FILTERS = ("op_zone", "ward", "capacity", "status", "model_status", "module")

# technical limits (not regulated values): what one preview shows and one export file holds
RUN_MAX_ROWS = 1000
EXPORT_MAX_ROWS = 20_000


def unsupported_filters(dataset: str, saved: Mapping[str, Any]) -> list[str]:
    used = {key for key in NARROWING_FILTERS if saved.get(key) not in (None, "", [])}
    return sorted(used - SUPPORTED_FILTERS.get(dataset, frozenset()))


def _definition_filters(definition: Mapping[str, Any]) -> tuple[Filters, dict[str, Any]]:
    """Parse saved period and filter JSON with the same validation used by dashboard filters."""
    params = dict(definition.get("filters") or {})
    period = definition.get("period") or {}
    if isinstance(period, str):
        params["period"] = period
    elif isinstance(period, Mapping):
        params.update(period)
    if "start" in params and "from" not in params:
        params["from"] = params["start"]
    if "end" in params and "to" not in params:
        params["to"] = params["end"]
    # no period means all dates: "today" hid dues and stock, which are not events of a day
    params.setdefault("period", ALL_DATES)
    if params["period"] == ALL_DATES:
        parsed = replace(report_filters.parse({**params, "period": "today"}), period=ALL_DATES)
    else:
        parsed = report_filters.parse(params)
    _uuid_ids((*parsed.op_zones, *parsed.wards))  # a bad id is a ValueError here, not a 500 later
    return parsed, params


def _apply_period(
    qs: QuerySet[Any],
    field: str,
    f: Filters,
    *,
    datetime_field: bool = False,
) -> QuerySet[Any]:
    if f.period == ALL_DATES:
        return qs
    lower, upper = (f.start_dt, f.end_dt) if datetime_field else (f.start, f.end)
    return qs.filter(
        **{f"{field}__gte": lower, f"{field}__lt" if datetime_field else f"{field}__lte": upper}
    )


def _scope(
    qs: QuerySet[Any],
    user: User,
    *,
    zone: str | None = None,
    ward: str | None = None,
    division: str | None = None,
    manufacturer: str | None = None,
    permission: str = DASHBOARD,
) -> QuerySet[Any]:
    paths = {
        scope_type: path
        for scope_type, path in (
            (ScopeType.OP_ZONE.value, zone),
            (ScopeType.WARD.value, ward),
            (ScopeType.POLICE_DIVISION.value, division),
            (ScopeType.MANUFACTURER.value, manufacturer),
        )
        if path is not None
    }
    return scope_queryset(qs, user, permission, scope_paths=paths)


def _scope_fitness(qs: QuerySet[Any], user: User, permission: str) -> QuerySet[Any]:
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return qs.none()
    if any(scope.type == ScopeType.ALL for scope in scopes):
        return qs

    condition = Q(pk__in=[])
    for scope in scopes:
        ids = _uuid_ids(scope.ids)
        if scope.type == ScopeType.OP_ZONE:
            applications = Application.objects.filter(op_zone_id__in=ids).values("pk")
            condition |= Q(vehicle__op_zone_id__in=ids) | Q(
                inspection__application_id__in=applications
            )
        elif scope.type == ScopeType.WARD:
            applications = Application.objects.filter(registration_ward_id__in=ids).values("pk")
            condition |= Q(inspection__application_id__in=applications)
        elif scope.type == ScopeType.POLICE_DIVISION:
            applications = Application.objects.filter(police_division_id__in=ids).values("pk")
            condition |= Q(inspection__application_id__in=applications)
    return qs.filter(condition).distinct()


def _scoped_invoices(user: User, permission: str) -> QuerySet[Invoice]:
    scopes = effective_access(user).scopes_for(permission)
    qs = finance_selectors.payee_scope(user, Invoice.objects.all(), "payee__code")
    if not scopes:
        return qs.none()
    if any(scope.type == ScopeType.ALL for scope in scopes):
        return qs

    condition = Q(pk__in=[])
    today = timezone.localdate()
    for scope in scopes:
        ids = _uuid_ids(scope.ids)
        if scope.type == ScopeType.OP_ZONE:
            condition |= Q(registration__op_zone_id__in=ids) | Q(application__op_zone_id__in=ids)
        elif scope.type == ScopeType.WARD:
            condition |= Q(application__registration_ward_id__in=ids) | Q(
                registration__vehicle__garage_links__is_primary=True,
                registration__vehicle__garage_links__period__contains=today,
                registration__vehicle__garage_links__garage__ward_id__in=ids,
            )
        elif scope.type == ScopeType.POLICE_DIVISION:
            condition |= Q(application__police_division_id__in=ids)
    return qs.filter(condition).distinct()


def _scoped_registrations(user: User, permission: str) -> QuerySet[Registration]:
    scopes = effective_access(user).scopes_for(permission)
    qs = Registration.objects.select_related("op_zone")
    if not scopes:
        return qs.none()
    if any(scope.type == ScopeType.ALL for scope in scopes):
        return qs

    condition = Q(pk__in=[])
    today = timezone.localdate()
    for scope in scopes:
        ids = _uuid_ids(scope.ids)
        if scope.type == ScopeType.OP_ZONE:
            condition |= Q(op_zone_id__in=ids)
        elif scope.type == ScopeType.WARD:
            condition |= Q(
                application_id__in=Application.objects.filter(registration_ward_id__in=ids).values(
                    "pk"
                )
            ) | Q(
                vehicle__garage_links__is_primary=True,
                vehicle__garage_links__period__contains=today,
                vehicle__garage_links__garage__ward_id__in=ids,
            )
        elif scope.type == ScopeType.POLICE_DIVISION:
            condition |= Q(
                application_id__in=Application.objects.filter(police_division_id__in=ids).values(
                    "pk"
                )
            )
    return qs.filter(condition).distinct()


def _plate_numbers(vehicle_ids: list[Any]) -> dict[Any, str]:
    registrations = Registration.objects.filter(
        vehicle_id__in=vehicle_ids,
        status__in=LIVE_REGISTRATION_STATUSES,
    ).order_by("vehicle_id", "-created_at")
    plates: dict[Any, str] = {}
    for registration in registrations:
        plates.setdefault(registration.vehicle_id, registration.plate_no_en)
    return plates


def _status_filter(qs: QuerySet[Any], filters: Filters, field: str = "status") -> QuerySet[Any]:
    """Narrow a queryset by the **status** filter (X8.1).

    The status is one of the parsed filters now, not a raw parameter, so the query string and
    the saved definition go through the same validation and the same value."""
    return qs.filter(**{field: filters.status}) if filters.status else qs


def _module_filter(rows: list[dict[str, Any]], module: str) -> list[dict[str, Any]]:
    """Keep only the rows of one **module** (X8.1).

    The module is **derived** from the row, because no domain model carries one: an
    application by its type, a licence by its kind, a fee by its code
    (``report_modules``). The filter runs on the rows rather than on the query, because the
    derivation is per row and not per queryset — and because one builder may hold several
    modules at once (the invoices hold the registration chain's, the fitness module's and the
    licence modules').

    The row's own ``module`` column wins, so a builder that knows its module says so."""
    if not module:
        return rows
    return [row for row in rows if report_modules.module_of_row(row) == module]


def _report_totals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate only known numeric report columns; amounts remain exact decimal strings."""
    amount_columns = {
        "amount",
        "total",
        "paid_total",
        "due",
        "overdue",
        "arrears",
        "fine_amount",
    }
    count_columns = {"vehicle_count"}  # not "capacity": adding seat counts means nothing
    sums: dict[str, str | int] = {}
    for column in amount_columns:
        values = [row[column] for row in rows if row.get(column) not in (None, "")]
        if values:
            sums[column] = f"{sum((Decimal(str(value)) for value in values), Decimal('0')):.2f}"
    for column in count_columns:
        values = [row[column] for row in rows if isinstance(row.get(column), int)]
        if values:
            sums[column] = sum(values)
    return {"row_count": len(rows), "sums": sums}


def rows_applications(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    permission = _scope_permission(user, "application.view", "page.applications")
    # X8.1 (ADR-X61): the licence applications are counted too — ADR-X32's debt, paid here
    qs = Application.objects.select_related("applicant_person", "op_zone")
    qs = _scope(
        qs,
        user,
        zone="op_zone_id",
        ward="registration_ward_id",
        division="police_division_id",
        permission=permission,
    )
    if f.op_zones:
        qs = qs.filter(op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        qs = qs.filter(registration_ward_id__in=_uuid_ids(f.wards))
    if f.capacity:
        qs = qs.filter(vehicle__passenger_capacity=f.capacity)
    qs = _apply_period(qs, "submitted_at", f, datetime_field=True)
    qs = _status_filter(qs, f, "state")
    out = []
    for a in qs.order_by("-submitted_at"):
        out.append(
            {
                "application_no": a.application_no,
                "type": a.type,
                "state": a.state,
                "zone": a.op_zone.code if a.op_zone else "",
                "applicant_name_bn": a.applicant_person.name_bn if a.applicant_person else "",
                "applicant_name_en": a.applicant_person.name_en if a.applicant_person else "",
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
                "sla_due_on": a.sla_due_on.isoformat() if a.sla_due_on else None,
                # X8.1: the module of the application (the filter reads it, the column list does
                # not show it — a report's columns are the ones the definition asks for)
                "module": report_modules.module_of_application(str(a.type)),
            }
        )
    return out


def _narrow_invoices(qs: QuerySet[Invoice], f: Filters) -> QuerySet[Invoice]:
    """The zone, ward and capacity filters on invoices. The ward reaches through the garage links,
    so the result is made distinct: an invoice must be counted once."""
    if f.op_zones:
        ids = _uuid_ids(f.op_zones)
        qs = qs.filter(Q(registration__op_zone_id__in=ids) | Q(application__op_zone_id__in=ids))
    if f.wards:
        ids = _uuid_ids(f.wards)
        qs = qs.filter(
            Q(application__registration_ward_id__in=ids)
            | Q(
                registration__vehicle__garage_links__is_primary=True,
                registration__vehicle__garage_links__period__contains=timezone.localdate(),
                registration__vehicle__garage_links__garage__ward_id__in=ids,
            )
        )
    if f.capacity:
        qs = qs.filter(registration__vehicle__passenger_capacity=f.capacity)
    return qs.distinct()


def rows_payments(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    permission = _scope_permission(user, "report.revenue", "page.revenue")
    invoices = _scoped_invoices(user, permission)
    invoices = _narrow_invoices(invoices, f)
    qs = (
        Payment.objects.filter(invoice__in=invoices.values("pk"), status=PaymentStatus.SUCCESS)
        .select_related("invoice__registration", "invoice__application", "invoice__payee")
        .order_by("-paid_at")
    )
    qs = _apply_period(qs, "paid_at", f, datetime_field=True)
    out = []
    for p in qs:
        reg = p.invoice.registration if p.invoice else None
        out.append(
            {
                "invoice_no": p.invoice.invoice_no if p.invoice else "",
                "kind": p.invoice.kind if p.invoice else "",
                "amount": str(p.amount),
                "payee": p.invoice.payee.code if p.invoice and p.invoice.payee else "",
                "channel": p.channel,
                "paid_at": p.paid_at.isoformat() if p.paid_at else None,
                "registration_no": reg.registration_no if reg else "",
                # X8.1: the module of the money (the filter reads it, the column list does not
                # show it — a report's columns are the ones the definition asks for)
                "module": report_modules.module_of_invoice(p.invoice) if p.invoice else "",
            }
        )
    return out


def rows_invoices_dues(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    permission = _scope_permission(user, "report.revenue", "page.revenue")
    qs = (
        _scoped_invoices(user, permission)
        .exclude(status=InvoiceStatus.CANCELLED)
        .select_related("registration__op_zone", "application__op_zone", "payee")
    )
    qs = _narrow_invoices(qs, f)
    qs = _apply_period(qs, "issue_date", f)
    qs = _status_filter(qs, f)
    today = timezone.localdate()
    out = []
    for i in qs.order_by("-issue_date", "-invoice_no"):
        reg = i.registration
        # a refunded or settled invoice owes nothing, whatever its paid_total says (X1.5)
        balance = i.balance if i.status in OPEN_INVOICE_STATUSES else Decimal("0.00")
        overdue = balance if balance > 0 and i.due_date < today else Decimal("0.00")
        app = i.application
        out.append(
            {
                "invoice_no": i.invoice_no,
                "kind": i.kind,
                "total": str(i.total),
                "paid_total": str(i.paid_total),
                "due": str(balance),
                "overdue": str(overdue),
                "due_date": i.due_date.isoformat(),
                "payee": i.payee.code,
                "status": i.status,
                "registration_no": reg.registration_no if reg else "",
                "zone": (
                    reg.op_zone.code
                    if reg and reg.op_zone
                    else app.op_zone.code
                    if app and app.op_zone
                    else ""
                ),
                # X8.1: the module of the money (the filter reads it, the column list does not
                # show it — a report's columns are the ones the definition asks for)
                "module": report_modules.module_of_invoice(i),
            }
        )
    return out


def rows_fitness(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    permission = _scope_permission(user, "page.fitness", "inspection.record")
    qs = FitnessCertificate.objects.select_related("vehicle__op_zone", "inspection")
    qs = _scope_fitness(qs, user, permission)
    if f.op_zones:
        applications = Application.objects.filter(op_zone_id__in=_uuid_ids(f.op_zones)).values("pk")
        qs = qs.filter(
            Q(vehicle__op_zone_id__in=_uuid_ids(f.op_zones))
            | Q(inspection__application_id__in=applications)
        )
    if f.wards:
        applications = Application.objects.filter(
            registration_ward_id__in=_uuid_ids(f.wards)
        ).values("pk")
        qs = qs.filter(inspection__application_id__in=applications)
    if f.capacity:
        qs = qs.filter(vehicle__passenger_capacity=f.capacity)
    qs = _apply_period(qs, "issued_on", f)
    qs = _status_filter(qs, f)
    plates = _plate_numbers(list(qs.values_list("vehicle_id", flat=True)))
    out = []
    for c in qs.order_by("-issued_on"):
        v = c.vehicle
        out.append(
            {
                "cert_no": c.cert_no,
                "vehicle_plate": plates.get(v.pk, "") if v else "",
                "status": c.status,
                "issued_on": c.issued_on.isoformat() if c.issued_on else None,
                "valid_until": c.valid_until.isoformat() if c.valid_until else None,
                "zone": v.op_zone.code if v and v.op_zone else "",
                "module": modules.POLICE_FITNESS,  # X8.1: a fitness certificate is one module's
            }
        )
    return out


def rows_bookings(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    permission = _scope_permission(user, "page.police_bookings", "slot.manage")
    qs = InspectionBooking.objects.select_related(
        "application__vehicle__op_zone", "place", "division"
    )
    qs = _scope(
        qs,
        user,
        zone="application__op_zone_id",
        ward="application__registration_ward_id",
        division="division_id",
        permission=permission,
    )
    if f.op_zones:
        qs = qs.filter(application__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        qs = qs.filter(application__registration_ward_id__in=_uuid_ids(f.wards))
    if f.capacity:
        qs = qs.filter(application__vehicle__passenger_capacity=f.capacity)
    qs = _apply_period(qs, "scheduled_on", f)
    qs = _status_filter(qs, f)
    plates = _plate_numbers(list(qs.values_list("application__vehicle_id", flat=True)))
    out = []
    for b in qs.order_by("-scheduled_on"):
        v = b.application.vehicle
        out.append(
            {
                "booking_no": b.application.application_no,
                "vehicle_plate": plates.get(v.pk, "") if v else "",
                "place": b.place.name_en if b.place else "",
                "scheduled_on": b.scheduled_on.isoformat() if b.scheduled_on else None,
                "status": b.status,
                "division": b.division.code if b.division else "",
                "module": modules.POLICE_FITNESS,  # X8.1: an inspection booking is one module's
            }
        )
    return out


def _visible_arrears(user: User, registration_ids: list[Any]) -> dict[Any, Decimal]:
    """What is owed per registration, of the money this organisation may see: the Police see the
    treasury's invoices only, never DSCC's (ADR-W-018)."""
    owed = (
        finance_selectors.payee_scope(
            user,
            Invoice.objects.filter(
                registration_id__in=registration_ids, status__in=OPEN_INVOICE_STATUSES
            ),
        )
        .order_by()
        .values("registration_id")
        .annotate(owed=Sum(F("total") - F("paid_total")))
    )
    return {row["registration_id"]: row["owed"] for row in owed}


def rows_vehicles(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    qs = report_selectors.status_qs(user, f, permission="page.vehicles")
    qs = _status_filter(qs, f, "registration_status")
    qs = _apply_period(qs, "valid_from", f)
    rows = list(qs.order_by("registration_no")[: EXPORT_MAX_ROWS + 1])
    wards = dict(
        Ward.objects.filter(pk__in={r.ward_id for r in rows if r.ward_id}).values_list(
            "pk", "number"
        )
    )
    arrears = _visible_arrears(user, [r.pk for r in rows])
    out = []
    for r in rows:
        out.append(
            {
                "registration_no": r.registration_no,
                "plate_no": r.plate_no_en,
                "zone": r.registration.op_zone.code,
                "ward": wards.get(r.ward_id, "") if r.ward_id else "",
                "capacity": r.capacity,
                "registration_status": r.registration_status,
                "legally_eligible": r.legally_eligible,
                "arrears": f"{arrears.get(r.pk, Decimal('0')):.2f}",
                "module": modules.REGISTRATION,  # X8.1: a registration is one module's
            }
        )
    return out


def rows_owners(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    permission = _scope_permission(user, "page.owners")
    registrations = _scoped_registrations(user, permission)
    if f.op_zones:
        registrations = registrations.filter(op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        registrations = registrations.filter(
            Q(
                application_id__in=Application.objects.filter(
                    registration_ward_id__in=_uuid_ids(f.wards)
                ).values("pk")
            )
            | Q(
                vehicle__garage_links__is_primary=True,
                vehicle__garage_links__period__contains=timezone.localdate(),
                vehicle__garage_links__garage__ward_id__in=_uuid_ids(f.wards),
            )
        )
    if f.capacity:
        registrations = registrations.filter(vehicle__passenger_capacity=f.capacity)
    qs = Person.objects.filter(owner_profile__isnull=False)
    # only an unfiltered list for a user who sees everything includes owners without a vehicle
    everyone = _scope_zone_ids(user, permission) is None and not (
        f.op_zones or f.wards or f.capacity
    )
    if not everyone:
        # through a subquery: a join would repeat an owner once per registration
        qs = qs.filter(pk__in=Person.objects.filter(registrations__in=registrations).values("pk"))
    qs = _apply_period(qs, "created_at", f, datetime_field=True)
    out = []
    for p in qs.order_by("name_en"):
        by_zone = (
            registrations.filter(owner_person=p)
            .values("op_zone__code")
            .annotate(vehicle_count=Count("pk"))
            .order_by("op_zone__code")
        )
        zone_rows = list(by_zone)
        if not zone_rows and everyone:
            zone_rows = [{"op_zone__code": "", "vehicle_count": 0}]
        for zone_row in zone_rows:
            out.append(
                {
                    "name_bn": p.name_bn,
                    "name_en": p.name_en,
                    "nid": pii.plain_nid(p),
                    "vehicle_count": zone_row["vehicle_count"],
                    "zone": zone_row["op_zone__code"] or "",
                }
            )
    return out


def rows_drivers(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    permission = _scope_permission(user, "page.drivers")
    assignments = DriverAssignment.objects.filter(period__contains=timezone.localdate())
    assignments = _scope(
        assignments,
        user,
        zone="vehicle__op_zone_id",
        ward="vehicle__applications__registration_ward_id",
        division="vehicle__applications__police_division_id",
        permission=permission,
    )
    if f.op_zones:
        assignments = assignments.filter(vehicle__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        assignments = assignments.filter(
            vehicle__applications__registration_ward_id__in=_uuid_ids(f.wards)
        )
    if f.capacity:
        assignments = assignments.filter(vehicle__passenger_capacity=f.capacity)
    assignments = _apply_period(assignments, "created_at", f, datetime_field=True)
    qs = (
        DriverProfile.objects.filter(person__driver_assignments__in=assignments)
        .select_related("person")
        .prefetch_related("licences")
        .distinct()
    )
    qs = _status_filter(qs, f, "licences__status")
    out = []
    for d in qs.order_by("person__name_en"):
        p = d.person
        active = d.licences.filter(status="ACTIVE").order_by("-created_at").first()
        # X8.1: the module comes from the **licensing** licence (the driving licence of X6.3),
        # not from the legacy driver card — the card is the old W9.2 record and has no kind
        driving = (
            p.licences.filter(kind="DRIVING", status="ACTIVE").order_by("-created_at").first()
            if p
            else None
        )
        out.append(
            {
                "name_bn": p.name_bn if p else "",
                "name_en": p.name_en if p else "",
                "driver_no": d.driver_no,
                "licence_no": active.licence_no if active else "",
                "licence_status": active.status if active else "",
                # X8.1: the module of the driver's driving licence; a driver with no driving
                # licence belongs to no licence module, and the driver's own row is the
                # registration module's
                "module": (
                    report_modules.module_of_licence(str(driving.kind))
                    if driving is not None
                    else modules.REGISTRATION
                ),
            }
        )
    return out


def rows_chassis(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    qs = ChassisMaster.objects.select_related(
        "manufacturer",
        "approved_model",
        "used_by_vehicle__op_zone",
    ).prefetch_related("sales", "used_by_vehicle__registrations", "used_by_vehicle__garage_links")
    if organisation_kind_of(user) == "MANUFACTURER":
        if user.organisation_id is None:
            return []
        qs = qs.filter(manufacturer__organisation_id=user.organisation_id)
    else:
        qs = _scope(
            qs,
            user,
            zone="used_by_vehicle__op_zone_id",
            ward="used_by_vehicle__applications__registration_ward_id",
            division="used_by_vehicle__applications__police_division_id",
            # a MANUFACTURER scope holds organisation ids, not manufacturer ids (iam/apps.py)
            manufacturer="manufacturer__organisation_id",
            permission=_scope_permission(
                user, "chassis.view", "page.chassis_review", "page.manufacturer"
            ),
        )
    if f.op_zones:
        qs = qs.filter(used_by_vehicle__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        qs = qs.filter(used_by_vehicle__applications__registration_ward_id__in=_uuid_ids(f.wards))
    if f.capacity:
        qs = qs.filter(seat_capacity=f.capacity)
    qs = _apply_period(qs, "created_at", f, datetime_field=True)
    qs = _status_filter(qs, f)
    # The X5.5 columns carry the owner's and the buyer's NID in full. They are shown to the two
    # audiences of the X5.5 reports (the DSCC and the manufacturer); a caller outside them -
    # a Police user with `chassis.view`, say - keeps the four columns the dataset had before
    # X5.5 and gets the NID columns empty. The audience is a scope question, not a menu one.
    extended = _may_see_x55_columns(user)
    out = []
    for c in qs.distinct().order_by("chassis_no"):
        out.append(
            {
                "chassis_no": c.chassis_no,
                "make": c.manufacturer.name_en,
                "model": c.model,
                "status": c.status,
                "module": modules.MANUFACTURER,  # X8.1: a chassis is one module's
                **_chassis_extra(c, extended=extended),
            }
        )
    return out


def _may_see_x55_columns(user: User) -> bool:
    """True for the two audiences of the X5.5 reports: the DSCC (every manufacturer) and the
    manufacturer (its own rows). A caller outside them - a Police user holding `chassis.view`,
    for instance - does not read the NID-bearing X5.5 columns."""
    kind = organisation_kind_of(user)
    return kind in {"DSCC", "MANUFACTURER"} or is_super_admin(user)


def _chassis_extra(c: ChassisMaster, *, extended: bool = True) -> dict[str, Any]:
    """The X5.5 columns of one chassis: the model, the sale, the registration and its owner.

    The buyer's and the owner's NID are shown in full (Revision X §3: no masking) and never go
    into a URL, a cache key or a log line. ``extended=False`` leaves the NID columns empty for a
    caller outside the two audiences of the X5.5 reports."""
    vehicle = c.used_by_vehicle
    registration = None
    if vehicle is not None:
        registration = next(
            (r for r in vehicle.registrations.all() if r.status in LIVE_REGISTRATION_STATUSES),
            None,
        )
    owner = registration.owner_person if registration else None
    sale = next((s for s in c.sales.all() if s.is_current), None)
    ward: Any = ""
    if vehicle is not None:
        link = next((g for g in vehicle.garage_links.all() if g.is_primary), None)
        if link is not None and link.garage is not None and link.garage.ward is not None:
            ward = link.garage.ward.number
    return {
        "manufacturer_code": c.manufacturer.code,
        "model_name": c.approved_model.model_name if c.approved_model else c.model,
        "approval_status": c.approval_status,
        "sale_date": sale.sold_on.isoformat() if sale else None,
        "buyer_nid": pii.plain_nid(sale) if sale and extended else "",
        "registration_no": registration.registration_no if registration else "",
        "owner_name": owner.name_en if owner else "",
        "owner_nid": pii.plain_nid(owner) if owner and extended else "",
        "zone": vehicle.op_zone.code if vehicle and vehicle.op_zone else "",
        "ward": ward,
        "frozen": c.frozen_at is not None,
    }


def _makers_of(user: User, definition: Mapping[str, Any]) -> QuerySet[Manufacturer]:
    """The manufacturers a caller may see: their own company for a manufacturer user, the ones
    inside their scope for DSCC staff.

    A caller outside the DSCC and MANUFACTURER organisations gets no row at all.
    ``report.operations`` is a generic "run fleet and zone reports" permission that the Police
    roles also hold, so holding it is not enough: these rows carry the owner's and the buyer's
    NID in full, and the X5.5 prompt asks for the DSCC and the manufacturers only."""
    from apps.fleet.models import Manufacturer

    kind = organisation_kind_of(user)
    if kind == "MANUFACTURER":
        if user.organisation_id is None:
            return Manufacturer.objects.none()
        return Manufacturer.objects.filter(organisation_id=user.organisation_id)
    if kind != "DSCC" and not is_super_admin(user):
        return Manufacturer.objects.none()
    return _scope(
        Manufacturer.objects.all(),
        user,
        # a MANUFACTURER scope holds organisation ids, not manufacturer ids (iam/apps.py)
        manufacturer="organisation_id",
        permission=_scope_permission(user, "page.manufacturer", "report.operations"),
    )


def _narrow_model_licences(
    rows: list[dict[str, Any]], definition: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """Apply the saved filters to the production rows (ADR-X46).

    A production row is a model, not a place: it has a capacity and a status, but no zone and no
    ward. A filter on a field the row does not carry would silently widen the result, so such a
    filter is refused earlier (``unsupported_filters``) and this keeps the two in step.

    Two statuses live on a production row and they are not the same thing: the licence's own
    status and the approved model's status. A model may be withdrawn while its licence is still
    active, so each has its own filter."""
    f, params = _definition_filters(definition)
    if f.status:
        rows = [row for row in rows if row["licence_status"] == f.status]
    model_status = str(params.get("model_status") or "").strip()
    if model_status:
        rows = [row for row in rows if row["model_status"] == model_status]
    if f.capacity:
        rows = [row for row in rows if row["passenger_capacity"] == f.capacity]
    return rows


def rows_model_licences(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    """X5.5: production against quota, one row per (manufacturer, model)."""
    from apps.manufacturing import selectors as manufacturing

    makers = _makers_of(user, definition)
    if not makers.exists():
        return []
    rows = _narrow_model_licences(manufacturing.model_production(makers), definition)
    return [
        {
            "manufacturer_code": row["manufacturer_code"],
            "manufacturer_name_bn": row["manufacturer_name_bn"],
            "manufacturer_name_en": row["manufacturer_name_en"],
            "model_name": row["model_name"],
            "model_status": row["model_status"],
            "licence_no": row["licence_no"],
            "licence_status": row["licence_status"],
            "valid_until": row["valid_until"],
            "quota_total": row["quota_total"],
            "quota_used": row["quota_used"],
            "quota_remaining": row["quota_remaining"],
            "chassis_created": row["chassis_created"],
            "chassis_approved": row["chassis_approved"],
            "chassis_sold": row["chassis_sold"],
            "chassis_registered": row["chassis_registered"],
            "chassis_frozen": row["chassis_frozen"],
            "module": modules.MANUFACTURER,  # X8.1: a model's licence is one module's
        }
        for row in rows
    ]


def rows_cases(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    # exactly the cases the case list of the API shows (case.manage or case.view, X1.5)
    qs = enforcement_selectors.readable_cases(user)
    if f.op_zones:
        ids = _uuid_ids(f.op_zones)
        qs = qs.filter(Q(registration__op_zone_id__in=ids) | Q(application__op_zone_id__in=ids))
    if f.wards:  # where the offence happened, else (an older case) the registration's ward
        ids = _uuid_ids(f.wards)
        qs = qs.filter(
            Q(ward_id__in=ids)
            | Q(
                ward__isnull=True, registration__vehicle__applications__registration_ward_id__in=ids
            )
        )
    if f.capacity:
        qs = qs.filter(registration__vehicle__passenger_capacity=f.capacity)
    qs = _apply_period(qs, "filed_at", f, datetime_field=True)
    qs = _status_filter(qs, f)
    # filtered through ids: a join must never list (and add up) a case twice
    rows = (
        enforcement_selectors.case_queryset()
        .select_related("registration__op_zone", "application__op_zone")
        .filter(pk__in=qs.values("pk"))
    )
    out = []
    for c in rows.order_by("-filed_at"):
        payer = c.owner_person
        place = c.registration or c.application  # the zone of the vehicle, as the filter
        zone = place.op_zone if place else None
        out.append(
            {
                "case_no": c.case_no,
                "offence_code": c.offence_type.offence_code,
                "offence": c.offence_type.title_en,
                "subject_type": c.subject_type,
                "payer_name": (payer.name_en or payer.name_bn) if payer else "",
                "payer_type": c.payer_role,
                "payment_status": c.fine_invoice.status if c.fine_invoice else "",
                "ward": c.ward.number if c.ward else None,
                "zone": zone.code if zone else "",
                "status": c.status,
                "fine_amount": str(c.fine_amount),
                "filed_at": c.filed_at.isoformat() if c.filed_at else None,
                "module": modules.ENFORCEMENT,  # X8.1: a case is one module's
            }
        )
    return out


def rows_accidents(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f, _params = _definition_filters(definition)
    qs = enforcement_selectors.readable_accidents(user)  # exactly what the list shows (X4.2)
    if f.op_zones:
        qs = qs.filter(vehicles__vehicle__op_zone_id__in=_uuid_ids(f.op_zones))
    if f.wards:
        ids = _uuid_ids(f.wards)
        qs = qs.filter(
            Q(ward_id__in=ids)
            | Q(ward__isnull=True, vehicles__vehicle__applications__registration_ward_id__in=ids)
        )
    if f.capacity:
        qs = qs.filter(vehicles__vehicle__passenger_capacity=f.capacity)
    qs = _apply_period(qs, "accident_date", f)
    qs = _status_filter(qs, f)
    # filtered through ids: a join must never list an accident twice
    rows = list(
        enforcement_selectors.accident_queryset()
        .filter(pk__in=qs.values("pk"))
        .order_by("-reported_at")
    )
    plates = _plate_numbers([r.vehicle_id for a in rows for r in a.vehicles.all() if r.vehicle_id])
    out = []
    for a in rows:
        names = [
            plates.get(r.vehicle_id) or (r.vehicle.chassis_no if r.vehicle else r.description)
            for r in a.vehicles.all()
        ]
        out.append(
            {
                "accident_no": a.accident_no,
                "vehicle_plate": ", ".join(n for n in names if n),
                "accident_date": a.accident_date.isoformat(),
                "location": a.location_en,
                "status": a.status,
                "module": modules.ENFORCEMENT,  # X8.1: an accident is one module's
            }
        )
    return out


_BUILDERS: dict[str, Any] = {
    "APPLICATIONS": rows_applications,
    "PAYMENTS": rows_payments,
    "INVOICES_DUES": rows_invoices_dues,
    "FITNESS": rows_fitness,
    "BOOKINGS": rows_bookings,
    "VEHICLES": rows_vehicles,
    "OWNERS": rows_owners,
    "DRIVERS": rows_drivers,
    "CHASSIS": rows_chassis,
    "MODEL_LICENCES": rows_model_licences,
    "CASES": rows_cases,
    "ACCIDENTS": rows_accidents,
}


def run_definition(definition: Mapping[str, Any], user: User) -> list[dict[str, Any]]:
    """Run a saved report definition: return rows keyed by column id, scoped to ``user``."""
    dataset = definition["dataset"]
    builder = _BUILDERS.get(dataset)
    if builder is None:
        raise ValueError(f"unknown dataset {dataset}")
    allowed_ids = set(_COLUMN_IDS[dataset])
    columns = [cid for cid in definition.get("columns", []) if cid in allowed_ids]
    if not columns:
        columns = list(_COLUMN_IDS[dataset])
    ignored = unsupported_filters(dataset, definition.get("filters") or {})
    if ignored:
        raise BusinessRuleError.from_code("REPORT_FILTER_UNSUPPORTED", filters=", ".join(ignored))
    try:
        parsed, _params = _definition_filters(definition)
    except (TypeError, ValueError) as exc:
        raise BusinessRuleError.from_code("REPORT_FILTER_INVALID") from exc
    rows = builder(user, definition)
    # X8.1: the module filter runs on the rows, because the module is derived per row (the
    # row's own application type, licence kind or fee code) and not per queryset
    rows = _module_filter(rows, parsed.module)
    return [{cid: row.get(cid) for cid in columns} for row in rows]


def dataset_registry() -> list[dict[str, Any]]:
    """Public builder metadata; only whitelisted datasets and columns are exposed."""
    return [
        {
            "id": dataset,
            "label_bn": _DATASET_LABELS[dataset][0],
            "label_en": _DATASET_LABELS[dataset][1],
            "columns": [{"id": cid, "label_bn": bn, "label_en": en} for cid, bn, en in labels],
        }
        for dataset, labels in _COLUMNS.items()
    ]


def can_access_dataset(user: User, dataset: str) -> bool:
    if dataset in {"PAYMENTS", "INVOICES_DUES"}:
        return report_selectors.can_see_revenue(user)
    permissions = {
        "APPLICATIONS": ("page.applications", "application.view"),
        "FITNESS": ("page.fitness", "inspection.record"),
        "BOOKINGS": ("page.police_bookings", "slot.manage"),
        "VEHICLES": ("page.vehicles",),
        "OWNERS": ("page.owners",),
        "DRIVERS": ("page.drivers",),
        "CHASSIS": ("chassis.view", "page.chassis_review", "page.manufacturer"),
        # X5.5: the model's licence and its quota - a manufacturer's own data and DSCC's
        "MODEL_LICENCES": ("page.manufacturer", "report.operations"),
        "CASES": enforcement_selectors.READ_CASES,
        "ACCIDENTS": enforcement_selectors.READ_ACCIDENTS,
    }
    return any(user_has_permission(user, permission) for permission in permissions.get(dataset, ()))


def accessible_registry(user: User) -> list[dict[str, Any]]:
    return [entry for entry in dataset_registry() if can_access_dataset(user, entry["id"])]


def totals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return _report_totals(rows)
