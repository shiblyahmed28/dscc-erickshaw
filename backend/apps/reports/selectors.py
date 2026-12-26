"""Reports: one definition for every number (P5.1). The dashboard, the map, the exports and the
assistant all call these functions, so a figure cannot differ between screens.

Stock numbers (registered, eligible, ...) are live from ``rpt_vehicle_status``; flow numbers
(applications, revenue, scans per day) come from ``rpt_kpi_daily`` for past days and are computed
live for today. Everything is scoped through ``page.dashboard`` and narrowed by ``Filters``.
"""

from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db.models import Count, DateField, OuterRef, Q, QuerySet, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core import rules
from apps.core.permissions import user_has_permission
from apps.enforcement.enums import CaseStatus
from apps.enforcement.models import EnfCase
from apps.finance.models import Invoice
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration, Vehicle
from apps.geo.models import OpZone, Ward
from apps.iam.enums import ScopeType
from apps.iam.selectors import effective_access
from apps.ops.enums import ScanResult
from apps.ops.models import FieldScan
from apps.person.models import Person
from apps.workflow.enums import (
    IN_REVIEW_STATES,
    ISSUED_STATES,
    LICENCE_IN_PROGRESS_STATES,
    OPEN_TASK_STATUSES,
    ApplicationState,
)
from apps.workflow.models import Application, ApprovalTask

from . import definitions, revenue
from .filters import Filters
from .models import KpiDaily, VehicleStatus
from .scope import DASHBOARD, zone_scope

# X8.1 (ADR-X61): the reports count the licence applications too (ADR-X32's debt), and the
# state words are the two vocabularies' — the registration's and the licence's. A bucket that
# only knew the registration's would call every licence application "not in review".
APPROVED_STATES = (
    ApplicationState.REGISTERED,
    *ISSUED_STATES,
    ApplicationState.ISSUED,  # the licence chain's end (X3.2)
)

NIL_ZONE = "00000000-0000-0000-0000-000000000000"
# W5.1: every stage status between submit and the decision — for the registration chain, and for
# the licence chain its own words (X8.1)
OPEN_FOR_SLA = (*IN_REVIEW_STATES, *LICENCE_IN_PROGRESS_STATES)


# ------------------------------------------------------------------ base querysets


def status_qs(
    user: Any,
    f: Filters,
    *,
    permission: str = DASHBOARD,
) -> QuerySet[VehicleStatus]:
    """Registered vehicles (view rows) the user may see, narrowed by the filters."""
    qs = VehicleStatus.objects.select_related("registration__op_zone")
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return qs.none()
    if not any(scope.type == ScopeType.ALL for scope in scopes):
        condition = Q(pk__in=[])
        for scope in scopes:
            ids = [UUID(str(value)) for value in scope.ids]
            if scope.type == ScopeType.OP_ZONE:
                condition |= Q(op_zone_id__in=ids)
            elif scope.type == ScopeType.WARD:
                condition |= Q(ward_id__in=ids)
            elif scope.type == ScopeType.POLICE_DIVISION:
                applications = Application.objects.filter(police_division_id__in=ids)
                registrations = Registration.objects.filter(
                    application_id__in=applications.values("pk")
                ).values("vehicle_id")
                condition |= Q(vehicle_id__in=registrations)
            elif scope.type == ScopeType.MANUFACTURER:
                vehicles = Vehicle.objects.filter(
                    model__manufacturer__organisation_id=user.organisation_id
                ).values("pk")
                condition |= Q(vehicle_id__in=vehicles)
        qs = qs.filter(condition)
    if f.op_zones:
        qs = qs.filter(op_zone_id__in=[UUID(value) for value in f.op_zones])
    if f.wards:
        qs = qs.filter(ward_id__in=[UUID(value) for value in f.wards])
    if f.capacity:
        qs = qs.filter(capacity=f.capacity)
    return qs


def _zones(user: Any, f: Filters) -> list[UUID] | None:
    """Zones for the flow numbers: the user's scope intersected with the zone filter.

    The zone ids are **UUID objects**, not strings: the querysets are filtered with
    ``op_zone_id__in``, and django-stubs types that lookup as a list of model instances or
    UUIDs (a plain string is not accepted).
    """
    allowed = zone_scope(user)
    if allowed is None:
        return [UUID(value) for value in f.op_zones] or None
    if f.op_zones:
        return [UUID(z) for z in f.op_zones if z in allowed]
    return [UUID(z) for z in allowed]


def application_qs(user: Any, f: Filters) -> QuerySet[Application]:
    """The applications the reports count: the registration chain's **and** the licence chain's.

    X8.1 (ADR-X61): the licence applications count too — ADR-X32's debt, paid here. Their states
    are the licence chain's own words, and the buckets above know them."""
    qs = Application.objects.select_related("op_zone", "applicant_person")
    zones = _zones(user, f)
    if zones is not None:
        qs = qs.filter(op_zone_id__in=zones)
    if f.wards:
        # the application's **registration ward** — the ward the vehicle is registered in
        qs = qs.filter(registration_ward_id__in=[UUID(value) for value in f.wards])
    return qs


def open_applications_qs(user: Any, f: Filters) -> QuerySet[Any]:
    """The applications on their way — for **both** chains — each with its **effective deadline**.

    X8.1 (ADR-X61): the deadline the report shows is the one the chain really keeps:
    ``Application.legal_due_on`` (the 30-working-day decision clock, Rule 4(3)) for the registration
    chain, ``Application.sla_due_on`` while that clock has not started, and the open task's
    ``due_on`` for the licence chain, which sets neither column. The task's cached ``sla_state`` is
    not read: it is
    refreshed by the nightly job, so it can be a day behind the day the report shows.

    The registration's own deadline wins when it has one — it is the whole application's clock,
    while a task's is the current stage's."""
    apps = application_qs(user, f).filter(state__in=OPEN_FOR_SLA)
    task_due = (
        ApprovalTask.objects.filter(application_id=OuterRef("pk"), status__in=OPEN_TASK_STATUSES)
        .exclude(due_on=None)
        .order_by("due_on")
        .values("due_on")[:1]
    )
    return apps.annotate(
        effective_due=Coalesce(
            "legal_due_on",
            "sla_due_on",
            Subquery(task_due),
            output_field=DateField(),
        )
    )


def clock_breached_qs(user: Any, f: Filters) -> QuerySet[Any]:
    """The applications whose clock has run out — for **both** chains.

    X8.1 (ADR-X61): the deadline is the **effective** one (see :func:`open_applications_qs`), so a
    licence application whose open task is past its due date is a breach, even though the
    licence chain writes no ``Application.sla_due_on``."""
    today = timezone.localdate()
    return open_applications_qs(user, f).filter(effective_due__lt=today)


def scan_qs(user: Any, f: Filters) -> QuerySet[FieldScan]:
    """Scans of the registrations the user may see, narrowed by the filters. Zone and capacity
    filters read the registration itself (cheap); only a ward filter needs the status view.
    Scans of unknown tokens are visible only with scope ALL and no filters."""
    everything = zone_scope(user) is None
    if everything and not (f.op_zones or f.wards or f.capacity):
        return FieldScan.objects.all()
    regs = Registration.objects.all()
    if not everything:
        visible = fleet_selectors.scope_vehicles(user, permission=DASHBOARD).values("pk")
        regs = regs.filter(vehicle__in=visible)
    if f.op_zones:
        regs = regs.filter(op_zone_id__in=f.op_zones)  # type: ignore[misc]
    if f.capacity:
        regs = regs.filter(vehicle__passenger_capacity=f.capacity)
    if f.wards:
        regs = regs.filter(pk__in=status_qs(user, f).values("registration_id"))
    return FieldScan.objects.filter(registration_id__in=regs.values("pk"))


def observed_registrations(user: Any, f: Filters, now: Any = None) -> QuerySet[Any]:
    since = (now or timezone.now()) - timedelta(hours=rules.int_("OBSERVED_WINDOW_HOURS"))
    return (
        scan_qs(user, f)
        .filter(scanned_at__gte=since, registration__isnull=False)
        .values("registration_id")
        .distinct()
    )


def active_registrations(user: Any, f: Filters, now: Any = None) -> QuerySet[Any]:
    since = (now or timezone.now()) - timedelta(days=rules.int_("ACTIVE_WINDOW_DAYS"))
    return (
        scan_qs(user, f)
        .filter(scanned_at__gte=since, registration__isnull=False)
        .values("registration_id")
        .distinct()
    )


def out_of_zone_scans(user: Any, f: Filters) -> QuerySet[FieldScan]:
    return scan_qs(user, f).filter(
        Q(result=ScanResult.OUT_OF_ZONE) | Q(on_restricted_road=True),
        scanned_at__gte=f.start_dt,
        scanned_at__lt=f.end_dt,
    )


def owners_over_limit(user: Any, f: Filters) -> QuerySet[Any]:
    limit = rules.nid_limit().limit
    return (
        status_qs(user, f)
        .filter(owner_vehicle_count__gt=limit, owner_person_id__isnull=False)
        .values("owner_person_id")
        .annotate(vehicles=Count("registration_id"))
        .order_by("-vehicles", "owner_person_id")
    )


# ------------------------------------------------------------------ KPIs


def can_see_revenue(user: Any) -> bool:
    """Revenue needs ``page.revenue`` or ``report.revenue``; a dashboard user without them gets
    no revenue figure anywhere (kpis, Q11, trends)."""
    return user_has_permission(user, "page.revenue") or user_has_permission(user, "report.revenue")


def stock(user: Any, f: Filters) -> dict[str, Any]:
    """Every stock number in one pass over the status view."""
    limit = rules.nid_limit().limit
    return status_qs(user, f).aggregate(
        registered=Count("registration_id"),
        eligible=Count("registration_id", filter=Q(legally_eligible=True)),
        overdue=Count("registration_id", filter=Q(overdue_cycles__gt=0)),
        fitness_expired=Count("registration_id", filter=Q(fitness_ok=False)),
        suspended=Count("registration_id", filter=Q(registration_status="SUSPENDED")),
        arrears=Sum("arrears"),
        owners_over_limit=Count(
            "owner_person_id", distinct=True, filter=Q(owner_vehicle_count__gt=limit)
        ),
        with_owner=Count("registration_id", filter=Q(owner_person_id__isnull=False)),
        assignments=Sum("current_driver_count"),
        without_driver=Count("registration_id", filter=Q(current_driver_count=0)),
    )


def penalised(user: Any, f: Filters) -> int:
    """Registrations with a case filed in the period (Q10); a withdrawn case penalises nobody."""
    return (
        EnfCase.objects.filter(
            registration_id__in=status_qs(user, f).values("registration_id"),
            filed_at__gte=f.start_dt,
            filed_at__lt=f.end_dt,
        )
        .exclude(status=CaseStatus.WITHDRAWN)
        .values("registration_id")
        .distinct()
        .count()
    )


def kpis(user: Any, f: Filters, _stock: dict[str, Any] | None = None) -> dict[str, Any]:
    """The headline numbers for the filters (stock numbers are live, flows are for the period)."""
    apps = application_qs(user, f)
    in_period = apps.filter(submitted_at__gte=f.start_dt, submitted_at__lt=f.end_dt)
    decided = apps.filter(decided_at__gte=f.start_dt, decided_at__lt=f.end_dt)
    rev = revenue.summary(user, f) if can_see_revenue(user) else None
    st = _stock if _stock is not None else stock(user, f)
    return {
        "asof": timezone.now().isoformat(),
        "filters": f.as_dict(),
        "registered": st["registered"],
        "eligible": st["eligible"],
        "not_eligible": st["registered"] - st["eligible"],
        "overdue": st["overdue"],
        "fitness_expired": st["fitness_expired"],
        "suspended": st["suspended"],
        "penalised": penalised(user, f),
        "owners_over_limit": st["owners_over_limit"],
        "arrears": f"{(st['arrears'] or Decimal('0')):.2f}",
        "windows": {
            "observed_hours": rules.int_("OBSERVED_WINDOW_HOURS"),
            "active_days": rules.int_("ACTIVE_WINDOW_DAYS"),
        },
        "observed": observed_registrations(user, f).count(),
        "active": active_registrations(user, f).count(),
        "tracked": None,
        "out_of_zone": out_of_zone_scans(user, f).count(),
        "applications": {
            "submitted": in_period.count(),
            "approved": decided.filter(state__in=APPROVED_STATES).count(),
            "rejected": decided.filter(state__in=("REJECTED", "APPEALED")).count(),
            "in_review": apps.filter(state__in=OPEN_FOR_SLA).count(),
            "sla_breached": clock_breached_qs(user, f).count(),
        },
        "revenue": rev,
    }


# ------------------------------------------------------------------ the 13 questions


def _q(code: str, value: Any, unit: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
    d = definitions.QUESTIONS[code]
    return {
        "value": value,
        "unit": unit,
        "detail": detail or {},
        "definition_bn": d["bn"],
        "definition_en": d["en"],
        "source": d["source"],
    }


def _zone_names() -> dict[str, dict[str, Any]]:
    return {
        str(z.pk): {
            "code": z.code,
            "name_bn": z.name_bn,
            "name_en": z.name_en,
            "colour_hex": z.colour_hex,
        }
        for z in OpZone.objects.all()
    }


def _ward_names() -> dict[str, dict[str, Any]]:
    return {
        str(w.pk): {"number": w.number, "name_bn": w.name_bn, "name_en": w.name_en}
        for w in Ward.objects.all()
    }


def _grouped(qs: QuerySet[VehicleStatus], field: str) -> dict[str, dict[str, int]]:
    rows = qs.values(field).annotate(
        registered=Count("registration_id"),
        eligible=Count("registration_id", filter=Q(legally_eligible=True)),
    )
    return {
        str(r[field]) if r[field] else "NONE": {
            "registered": r["registered"],
            "eligible": r["eligible"],
        }
        for r in rows
    }


def answer_questions(user: Any, f: Filters) -> dict[str, Any]:
    """Q1 to Q13 for the filters, each with its unit, details, definition and source."""
    qs = status_qs(user, f)
    st = stock(user, f)
    k = kpis(user, f, st)
    zone_names, ward_names = _zone_names(), _ward_names()
    by_zone = _grouped(qs, "op_zone_id")
    by_ward = _grouped(qs, "ward_id")
    per_owner = Counter(
        r["n"]
        for r in qs.filter(owner_person_id__isnull=False)
        .values("owner_person_id")
        .annotate(n=Count("registration_id"))
    )
    limit = rules.nid_limit()
    assignments = int(st["assignments"] or 0)
    scans_period = scan_qs(user, f).filter(scanned_at__gte=f.start_dt, scanned_at__lt=f.end_dt)
    oz = out_of_zone_scans(user, f)
    scans_by_zone = {
        str(r["registration__op_zone_id"]) if r["registration__op_zone_id"] else "NONE": r["n"]
        for r in scans_period.values("registration__op_zone_id").annotate(n=Count("id"))
    }
    top = lambda rows: sorted(rows.items(), key=lambda kv: -kv[1]["registered"])[:5]  # noqa: E731
    rev = k["revenue"]
    answers = {
        "Q1": _q("Q1", k["registered"], "vehicles"),
        "Q2": _q("Q2", k["eligible"], "vehicles", {"not_eligible": k["not_eligible"]}),
        "Q3": _q(
            "Q3",
            k["registered"],
            "vehicles",
            {
                "zones": [
                    {"op_zone_id": z, **zone_names.get(z, {}), **v} for z, v in by_zone.items()
                ],
                "wards": [{"ward_id": w, **ward_names.get(w, {}), **v} for w, v in by_ward.items()],
            },
        ),
        "Q4": _q(
            "Q4",
            qs.filter(owner_person_id__isnull=False).count(),
            "vehicles with a current owner",
            {"drilldown": "registered"},
        ),
        "Q5": _q(
            "Q5",
            k["owners_over_limit"],
            "owners over the limit",
            {
                "limit": limit.limit,
                "mode": limit.mode,
                "distribution": {str(n): c for n, c in sorted(per_owner.items())},
            },
        ),
        "Q6": _q(
            "Q6",
            assignments,
            "open driver assignments",
            {"vehicles_without_driver": st["without_driver"]},
        ),
        "Q7": _q(
            "Q7",
            k["overdue"],
            "vehicles with an overdue renewal",
            {"arrears": k["arrears"], "unit_amount": "BDT"},
        ),
        "Q8": _q("Q8", k["fitness_expired"], "vehicles"),
        "Q9": _q(
            "Q9",
            oz.count(),
            "scans",
            {
                "vehicles": oz.exclude(registration__isnull=True)
                .values("registration_id")
                .distinct()
                .count(),
                "on_restricted_road": oz.filter(on_restricted_road=True).count(),
                "period": {"from": f.start.isoformat(), "to": f.end.isoformat()},
            },
        ),
        "Q10": _q(
            "Q10",
            k["suspended"],
            "suspended registrations",
            {
                "penalised": k["penalised"],
                "period": {"from": f.start.isoformat(), "to": f.end.isoformat()},
            },
        ),
        "Q11": _q(
            "Q11",
            rev["total"] if rev else None,
            "BDT",
            {
                "by_fee": rev["by_fee"],
                "by_channel": rev["by_channel"],
                "by_zone": rev["by_zone"],
                "source": rev["source"],
                "gross": rev["gross"],
                "refunded": rev["refunded"],
                "period": {"from": f.start.isoformat(), "to": f.end.isoformat()},
            }
            if rev
            else {"hidden": True},
        ),
        "Q12": _q(
            "Q12",
            None,
            "vehicles",
            {
                "top_zones": [
                    {"op_zone_id": z, **zone_names.get(z, {}), **v} for z, v in top(by_zone)
                ],
                "top_wards": [
                    {"ward_id": w, **ward_names.get(w, {}), **v} for w, v in top(by_ward)
                ],
                "scans_by_zone": scans_by_zone,
            },
        ),
        "Q13": _q(
            "Q13",
            None,
            "vehicles",
            {
                "observed": {
                    "value": k["observed"],
                    "label_en": "Observed: scanned recently",
                    "label_bn": "পর্যবেক্ষিত: সাম্প্রতিক স্ক্যান",
                    "window_hours": rules.int_("OBSERVED_WINDOW_HOURS"),
                },
                "active": {
                    "value": k["active"],
                    "label_en": "Active: scanned in the longer window",
                    "label_bn": "সক্রিয়: দীর্ঘ জানালায় স্ক্যান",
                    "window_days": rules.int_("ACTIVE_WINDOW_DAYS"),
                },
                "tracked": {
                    "value": None,
                    "label_en": "GPS not enabled",
                    "label_bn": "জিপিএস চালু নেই",
                },
            },
        ),
    }
    return {"asof": k["asof"], "filters": f.as_dict(), "answers": answers}


# ------------------------------------------------------------------ map summary


def map_summary(user: Any, f: Filters) -> dict[str, Any]:
    qs = status_qs(user, f)
    zones = _grouped(qs, "op_zone_id")
    wards = _grouped(qs, "ward_id")
    observed = {
        str(r["registration__op_zone_id"]): r["n"]
        for r in scan_qs(user, f)
        .filter(registration_id__in=observed_registrations(user, f))
        .values("registration__op_zone_id")
        .annotate(n=Count("registration_id", distinct=True))
    }
    active = {
        str(r["registration__op_zone_id"]): r["n"]
        for r in scan_qs(user, f)
        .filter(registration_id__in=active_registrations(user, f))
        .values("registration__op_zone_id")
        .annotate(n=Count("registration_id", distinct=True))
    }
    allowed = zone_scope(user)
    zone_rows = []
    for z in OpZone.objects.filter(is_active=True).order_by("code"):
        if allowed is not None and str(z.pk) not in allowed:
            continue
        if f.op_zones and str(z.pk) not in f.op_zones:
            continue
        v = zones.get(str(z.pk), {"registered": 0, "eligible": 0})
        zone_rows.append(
            {
                "op_zone_id": str(z.pk),
                "code": z.code,
                "colour_hex": z.colour_hex,
                "name_bn": z.name_bn,
                "name_en": z.name_en,
                **v,
                "observed": observed.get(str(z.pk), 0),
                "active": active.get(str(z.pk), 0),
                "quota": z.quota,
                "label_point": (
                    {
                        "lat": round(z.boundary.point_on_surface.y, 6),
                        "lon": round(z.boundary.point_on_surface.x, 6),
                    }
                    if z.boundary
                    else None
                ),
            }
        )
    observed_by_ward = {
        str(r["ward_id"]): r["n"]
        for r in status_qs(user, f)
        .filter(registration_id__in=observed_registrations(user, f))
        .exclude(ward_id__isnull=True)
        .values("ward_id")
        .annotate(n=Count("registration_id"))
    }
    ward_rows = [
        {"ward_id": w, **_ward_names().get(w, {}), **v, "observed": observed_by_ward.get(w, 0)}
        for w, v in wards.items()
        if w != "NONE"
    ]
    return {
        "asof": timezone.now().isoformat(),
        "filters": f.as_dict(),
        "windows": {
            "observed_hours": rules.int_("OBSERVED_WINDOW_HOURS"),
            "active_days": rules.int_("ACTIVE_WINDOW_DAYS"),
        },
        "zones": zone_rows,
        "wards": ward_rows,
    }


# ------------------------------------------------------------------ trends

METRICS = ("revenue", "registrations", "applications", "scans")


def _flow_by_day(user: Any, f: Filters, column: str) -> dict[date, Decimal | int]:
    """A flow column per day: ``rpt_kpi_daily`` for days before today, live for today.

    X8.1: the **revenue** column is the exception — it does not read the view. The view adds up
    the invoices' paid totals and never takes the refunds off, so the trend and the summary
    (which reads the payments and the refunds) disagreed by exactly the refunds. The revenue
    trend now reads the **same rows** the summary reads, so the two cannot differ (ADR-X60)."""
    today = timezone.localdate()
    out: dict[date, Decimal | int] = {}
    if column == "revenue_total":
        return revenue.daily_totals(user, f, revenue.revenue_permission(user))
    zones = _zones(user, f)
    if f.start < today:
        rows = KpiDaily.objects.filter(
            day__gte=f.start, day__lte=min(f.end, today - timedelta(days=1))
        )
        if zones is not None:
            rows = rows.filter(op_zone_id__in=zones)
        for r in rows.values("day").annotate(v=Sum(column)):
            out[r["day"]] = r["v"]
    if f.start <= today <= f.end:
        day_f = Filters(
            op_zones=f.op_zones,
            wards=f.wards,
            capacity=f.capacity,
            period="custom",
            start=today,
            end=today,
        )
        if column == "apps_submitted":
            out[today] = (
                application_qs(user, day_f)
                .filter(submitted_at__gte=day_f.start_dt, submitted_at__lt=day_f.end_dt)
                .count()
            )
        elif column == "scans":
            out[today] = (
                scan_qs(user, day_f)
                .filter(scanned_at__gte=day_f.start_dt, scanned_at__lt=day_f.end_dt)
                .count()
            )
    return out


def trends(user: Any, metric: str, f: Filters, group: str = "day") -> dict[str, Any]:
    if metric not in METRICS or group not in ("day", "month"):
        raise ValueError("metric")
    if metric == "revenue" and not can_see_revenue(user):
        raise PermissionError("revenue")
    values: dict[date, Decimal | int]
    if metric == "registrations":
        visible = fleet_selectors.scope_vehicles(user, permission=DASHBOARD).values("pk")
        regs = Registration.objects.filter(
            vehicle__in=visible, created_at__gte=f.start_dt, created_at__lt=f.end_dt
        )
        if f.op_zones:
            regs = regs.filter(op_zone_id__in=f.op_zones)  # type: ignore[misc]
        counter: Counter[date] = Counter(
            timezone.localtime(c).date() for c in regs.values_list("created_at", flat=True)
        )
        values = dict(counter)
    else:
        column = {"revenue": "revenue_total", "applications": "apps_submitted", "scans": "scans"}[
            metric
        ]
        values = _flow_by_day(user, f, column)
    buckets: dict[str, Decimal | int] = {}
    for day in sorted(values):
        key = day.isoformat() if group == "day" else f"{day.year}-{day.month:02d}"
        buckets[key] = buckets.get(key, 0) + values[day]
    return {
        "metric": metric,
        "group": group,
        "filters": f.as_dict(),
        "points": [
            {"bucket": b, "value": f"{v:.2f}" if metric == "revenue" else int(v)}
            for b, v in buckets.items()
        ],
    }


# ------------------------------------------------------------------ drill-downs

DRILLDOWNS = (
    "registered",
    "eligible",
    "not_eligible",
    "observed",
    "overdue",
    "fitness_expired",
    "suspended",
    "owners_over_limit",
    "out_of_zone",
    "in_review",
    "sla_breached",
    "revenue",
)
# the page permission of the list each drill-down opens (docs/RBAC.md)
DRILLDOWN_PERMISSION = {
    "registered": "page.vehicles",
    "eligible": "page.vehicles",
    "not_eligible": "page.vehicles",
    "observed": "page.vehicles",
    "overdue": "page.vehicles",
    "fitness_expired": "page.vehicles",
    "suspended": "page.vehicles",
    "owners_over_limit": "page.owners",
    "out_of_zone": "page.vehicles",
    "in_review": "page.applications",
    "sla_breached": "page.applications",
    "revenue": "page.revenue",
}
NOT_ELIGIBLE_REASONS = {
    "registration": Q(registration_ok=False),
    "fitness": Q(fitness_ok=False),
    "dues": Q(dues_ok=False),
    "status": ~Q(registration_status="ACTIVE"),
}


def drilldown(
    user: Any, kpi: str, f: Filters, params: dict[str, Any] | None = None
) -> QuerySet[Any]:
    """The rows behind a KPI as an ordered queryset (same filters, same count as ``kpis``)."""
    p = params or {}
    qs = status_qs(user, f)
    if kpi == "registered":
        return qs.order_by("registration_no")
    if kpi == "eligible":
        return qs.filter(legally_eligible=True).order_by("registration_no")
    if kpi == "not_eligible":
        qs = qs.filter(legally_eligible=False)
        reason = NOT_ELIGIBLE_REASONS.get(str(p.get("reason", "")))
        return (qs.filter(reason) if reason is not None else qs).order_by("registration_no")
    if kpi == "observed":
        return qs.filter(registration_id__in=observed_registrations(user, f)).order_by(
            "registration_no"
        )
    if kpi == "overdue":
        return qs.filter(overdue_cycles__gt=0).order_by("-arrears", "registration_no")
    if kpi == "fitness_expired":
        return qs.filter(fitness_ok=False).order_by("registration_no")
    if kpi == "suspended":
        return qs.filter(registration_status="SUSPENDED").order_by("registration_no")
    if kpi == "owners_over_limit":
        return owners_over_limit(user, f)
    if kpi == "out_of_zone":
        return out_of_zone_scans(user, f).select_related("registration").order_by("-scanned_at")
    if kpi == "in_review":
        return open_applications_qs(user, f).order_by("effective_due")
    if kpi == "sla_breached":
        return clock_breached_qs(user, f).order_by("effective_due")
    if kpi == "revenue":
        return revenue.paid_invoices(user, f).order_by("-paid_at")
    raise ValueError("kpi")


def rows(kpi: str, objs: list[Any]) -> list[dict[str, Any]]:
    """Columns a list page needs, for one page of ``drilldown`` rows (bulk lookups, no N+1)."""
    if kpi in ("in_review", "sla_breached"):
        return [
            {
                "application_id": str(a.pk),
                "application_no": a.application_no,
                "type": a.type,
                "state": a.state,
                "zone": a.op_zone.code if a.op_zone else None,
                "applicant_name_bn": a.applicant_person.name_bn if a.applicant_person else "",
                "applicant_name_en": a.applicant_person.name_en if a.applicant_person else "",
                "submitted_at": a.submitted_at,
                # X8.1 (ADR-X61): the deadline the chain really keeps — the application's own for
                # the registration chain, the open task's for the licence chain
                "sla_due_on": getattr(a, "effective_due", None) or a.sla_due_on,
            }
            for a in objs
        ]
    if kpi == "revenue":
        return [
            {
                "invoice_id": str(i.pk),
                "invoice_no": i.invoice_no,
                "kind": i.kind,
                "paid_total": f"{i.paid_total:.2f}",
                "paid_channel": i.paid_channel,
                "paid_at": i.paid_at,
                "registration_no": i.registration.registration_no if i.registration else None,
                "application_no": i.application.application_no if i.application else None,
            }
            for i in objs
        ]
    if kpi == "out_of_zone":
        return [
            {
                "scan_id": s.pk,
                "scanned_at": s.scanned_at,
                "result": s.result,
                "on_restricted_road": s.on_restricted_road,
                "registration_no": s.registration.registration_no if s.registration else None,
                "flags": s.flags,
            }
            for s in objs
        ]
    people = {
        str(p.pk): p
        for p in Person.objects.filter(
            pk__in=[
                o["owner_person_id"] if isinstance(o, dict) else o.owner_person_id for o in objs
            ]
        )
    }
    if kpi == "owners_over_limit":
        return [
            {
                "person_id": str(o["owner_person_id"]),
                "name_bn": people[str(o["owner_person_id"])].name_bn,
                "name_en": people[str(o["owner_person_id"])].name_en,
                "vehicles": o["vehicles"],
            }
            for o in objs
        ]
    zones = _zone_names()
    wards = _ward_names()
    out = []
    for v in objs:
        owner = people.get(str(v.owner_person_id)) if v.owner_person_id else None
        out.append(
            {
                "registration_id": str(v.registration_id),
                "vehicle_id": str(v.vehicle_id),
                "registration_no": v.registration_no,
                "plate_no_bn": v.plate_no_bn,
                "plate_no_en": v.plate_no_en,
                "zone": zones.get(str(v.op_zone_id), {}).get("code"),
                "ward_number": wards.get(str(v.ward_id), {}).get("number") if v.ward_id else None,
                "capacity": v.capacity,
                "owner_name_bn": owner.name_bn if owner else "",
                "owner_name_en": owner.name_en if owner else "",
                "status": v.registration_status,
                "legally_eligible": v.legally_eligible,
                "fitness_ok": v.fitness_ok,
                "fitness_valid_until": v.fitness_valid_until,
                "dues_ok": v.dues_ok,
                "arrears": f"{v.arrears:.2f}",
                "last_seen_at": v.last_seen_at,
                "last_seen_result": v.last_seen_result,
            }
        )
    return out


__all__ = [
    "DRILLDOWNS",
    "DRILLDOWN_PERMISSION",
    "METRICS",
    "Invoice",
    "answer_questions",
    "drilldown",
    "kpis",
    "map_summary",
    "rows",
    "status_qs",
    "trends",
]
