"""The police dashboard and map (W6.3): what the police divisions have to do and where the fleet
stands on fitness, with the enforcement figures (X4.2). Everything is cut by the caller's
``POLICE_DIVISION`` scope on ``page.police_dashboard`` (an ``ALL`` scope sees every division; any
other scope type sees nothing here). Numbers only: no person data.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.contrib.gis.db.models import Union
from django.db.models import (
    Case,
    Count,
    F,
    OuterRef,
    QuerySet,
    Subquery,
    Sum,
    Value,
    When,
)
from django.utils import timezone

from apps.compliance import renewals
from apps.compliance.enums import CertStatus, InspectionResultCode
from apps.compliance.models import FitnessCertificate, Inspection
from apps.enforcement.enums import AccidentStatus, CaseStatus
from apps.enforcement.models import EnfAccident, EnfCase
from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import VehicleGarage
from apps.geo.models import Garage, Ward
from apps.iam.enums import ScopeType
from apps.iam.selectors import effective_access
from apps.workflow.enums import ApplicationType
from apps.workflow.models import Application

from .enums import OPEN_STATUSES, BookingStatus
from .models import InspectionBooking, InspectionPlace, PoliceDivision

PAGE = "page.police_dashboard"
STATES = renewals.STATES
SIMPLIFY = 0.0004  # about 40 m: enough for a division outline on a city map


def division_scope(user: Any) -> list[Any] | None:
    """The division ids the user may see (``None`` = every division, ``[]`` = none)."""
    scopes = effective_access(user).scopes_for(PAGE)
    if any(s.type == ScopeType.ALL for s in scopes):
        return None
    return sorted({i for s in scopes if s.type == ScopeType.POLICE_DIVISION for i in s.ids})


def divisions(user: Any) -> QuerySet[PoliceDivision]:
    ids = division_scope(user)
    qs = PoliceDivision.objects.filter(is_active=True)
    return qs if ids is None else qs.filter(pk__in=ids)


def _bookings(user: Any) -> QuerySet[InspectionBooking]:
    ids = division_scope(user)
    qs = InspectionBooking.objects.all()
    return qs if ids is None else qs.filter(division_id__in=ids)


def _applications(user: Any) -> QuerySet[Application]:
    ids = division_scope(user)
    qs = Application.objects.all()
    return qs if ids is None else qs.filter(police_division_id__in=ids)


def _inspections(user: Any) -> QuerySet[Inspection]:
    ids = division_scope(user)
    qs = Inspection.objects.all()
    if ids is None:
        return qs
    return qs.filter(application_id__in=_applications(user).values("pk"))


def _fitness_state(today: date) -> Case:
    window = renewals.window_days(today)
    return Case(
        When(fit_until__isnull=True, then=Value(renewals.NONE)),
        When(fit_until__lt=today, then=Value(renewals.EXPIRED)),
        When(fit_until__lte=today + timedelta(days=window), then=Value(renewals.EXPIRING)),
        default=Value(renewals.VALID),
    )


def fleet_links(user: Any, today: date) -> QuerySet[VehicleGarage]:
    """One row per live vehicle in the user's divisions (its primary garage today) with the
    ``fit_until`` date of its last countersigned certificate and its fitness ``state``."""
    ids = division_scope(user)
    latest = (
        FitnessCertificate.objects.filter(
            vehicle_id=OuterRef("vehicle_id"),
            status__in=(CertStatus.VALID, CertStatus.EXPIRED),
            valid_until__isnull=False,
        )
        .order_by("-valid_until")
        .values("valid_until")[:1]
    )
    qs = VehicleGarage.objects.filter(
        is_primary=True,
        period__contains=today,
        vehicle__registrations__status__in=LIVE_REGISTRATION_STATUSES,
    )
    if ids is not None:
        qs = qs.filter(garage__ward__police_division_link__division_id__in=ids)
    return qs.annotate(fit_until=Subquery(latest)).annotate(state=_fitness_state(today)).distinct()


def _fitness_counts(user: Any, today: date) -> dict[str, int]:
    counts = dict.fromkeys(STATES, 0)
    rows = (
        fleet_links(user, today)
        .order_by()
        .values("state")  # type: ignore[misc]  # an annotation the stubs cannot see
        .annotate(n=Count("vehicle_id", distinct=True))
    )
    for row in rows:
        counts[row["state"]] = row["n"]
    return counts


def dashboard(user: Any, today: date | None = None) -> dict[str, Any]:
    day = today or timezone.localdate()
    bookings = _bookings(user)
    inspections = _inspections(user)
    month_start = day - timedelta(days=30)
    confirmed = bookings.filter(status=BookingStatus.CONFIRMED)
    done = inspections.filter(completed_at__isnull=False, completed_at__date__gt=month_start)
    passed = done.filter(result=InspectionResultCode.PASS).count()
    failed = done.filter(result=InspectionResultCode.FAIL).count()
    queue = FitnessCertificate.objects.filter(status=CertStatus.PENDING_COUNTERSIGN)
    if division_scope(user) is not None:
        queue = queue.filter(inspection__in=inspections)
    oldest = queue.order_by("created_at").values_list("created_at", flat=True).first()
    renewal_apps = _applications(user).filter(type=ApplicationType.FITNESS_RENEWAL)
    open_renewals = renewal_apps.exclude(
        state__in=("COLLECTED", "CANCELLED", "WITHDRAWN", "REJECTED")
    )
    return {
        "date": day,
        "scope": {
            "all": division_scope(user) is None,
            "divisions": [
                {"id": str(d.pk), "code": d.code, "name_bn": d.name_bn, "name_en": d.name_en}
                for d in divisions(user)
            ],
        },
        "bookings": {
            "waiting": bookings.filter(status=BookingStatus.REQUESTED).count(),
            "unassigned": bookings.filter(
                status__in=OPEN_STATUSES, assigned_to__isnull=True
            ).count(),
            "today": confirmed.filter(scheduled_on=day).count(),
            "next_7_days": confirmed.filter(
                scheduled_on__gt=day, scheduled_on__lte=day + timedelta(days=7)
            ).count(),
            "no_show_30_days": bookings.filter(
                status=BookingStatus.NO_SHOW, scheduled_on__gt=month_start
            ).count(),
        },
        "inspections": {
            "open": inspections.filter(completed_at__isnull=True).count(),
            "today": inspections.filter(inspected_at__date=day).count(),
            "last_30_days": {
                "pass": passed,
                "fail": failed,
                "pass_rate": round(passed / (passed + failed), 4) if passed + failed else None,
            },
        },
        "countersign_queue": {"count": queue.count(), "oldest_since": oldest},
        "fitness": _fitness_counts(user, day) | {"window_days": renewals.window_days(day)},
        "renewals": {"open": open_renewals.count()},
        "by_division": _by_division(user, day),
        "cases": _cases(user, day),
        "accidents": _accidents(user),
        "accidents_this_month": _accident_rows(user)
        .filter(accident_date__gte=day.replace(day=1), accident_date__lte=day)
        .count(),
    }


TOP_OFFENCES = 5  # rows on the dashboard, a display limit


def _cases(user: Any, day: date) -> dict[str, Any]:
    """Cases filed today and this calendar month, the fines still unpaid and the month's most
    frequent offences, cut by the caller's division scope (X4.2). Numbers only."""
    qs = EnfCase.objects.all()
    ids = division_scope(user)
    if ids is not None:
        qs = qs.filter(police_division_id__in=ids)
    month = qs.filter(filed_at__date__gte=day.replace(day=1), filed_at__date__lte=day).exclude(
        status=CaseStatus.WITHDRAWN
    )
    unpaid = qs.filter(fine_invoice__status__in=OPEN_INVOICE_STATUSES).aggregate(
        t=Sum(F("fine_invoice__total") - F("fine_invoice__paid_total"))
    )["t"]
    top = (
        month.order_by()
        .values("offence_type__offence_code", "offence_type__title_bn", "offence_type__title_en")
        .annotate(n=Count("id"))
        .order_by("-n", "offence_type__offence_code")[:TOP_OFFENCES]
    )
    return {
        "today": month.filter(filed_at__date=day).count(),
        "this_month": month.count(),
        "unpaid_fines": f"{Decimal(unpaid or 0):.2f}",
        "top_offences": [
            {
                "offence_code": row["offence_type__offence_code"],
                "title_bn": row["offence_type__title_bn"],
                "title_en": row["offence_type__title_en"],
                "count": row["n"],
            }
            for row in top
        ],
    }


def _accident_rows(user: Any) -> QuerySet[EnfAccident]:
    qs = EnfAccident.objects.all()
    ids = division_scope(user)
    return qs if ids is None else qs.filter(police_division_id__in=ids)


def _accidents(user: Any) -> dict[str, int]:
    """Accident counts by status, cut by the caller's division scope (W10.2)."""
    qs = _accident_rows(user)
    counts: dict[str, int] = dict.fromkeys([s.value for s in AccidentStatus], 0)
    for row in qs.order_by().values("status").annotate(n=Count("id")):
        counts[row["status"]] = row["n"]
    return counts


def _by_division(user: Any, day: date) -> list[dict[str, Any]]:
    """Per division: waiting bookings, today's bookings, 30-day pass and fail, countersign queue,
    and the fitness counts of its vehicles."""
    month_start = day - timedelta(days=30)
    out = []
    fleet: defaultdict[str, dict[str, int]] = defaultdict(lambda: dict.fromkeys(STATES, 0))
    rows = (
        fleet_links(user, day)
        .order_by()
        .values("garage__ward__police_division_link__division_id", "state")  # type: ignore[misc]
        .annotate(n=Count("vehicle_id", distinct=True))
    )
    for row in rows:
        fleet[str(row["garage__ward__police_division_link__division_id"])][row["state"]] = row["n"]
    for division in divisions(user):
        key = str(division.pk)
        booked = InspectionBooking.objects.filter(division=division)
        apps_in = Application.objects.filter(police_division=division).values("pk")
        done = Inspection.objects.filter(
            application_id__in=apps_in, completed_at__date__gt=month_start
        )
        out.append(
            {
                "id": key,
                "code": division.code,
                "name_bn": division.name_bn,
                "name_en": division.name_en,
                "waiting": booked.filter(status=BookingStatus.REQUESTED).count(),
                "today": booked.filter(status=BookingStatus.CONFIRMED, scheduled_on=day).count(),
                "pass": done.filter(result=InspectionResultCode.PASS).count(),
                "fail": done.filter(result=InspectionResultCode.FAIL).count(),
                "queue": FitnessCertificate.objects.filter(
                    status=CertStatus.PENDING_COUNTERSIGN,
                    inspection__application_id__in=apps_in,
                ).count(),
                "fitness": dict(fleet.get(key, dict.fromkeys(STATES, 0))),
            }
        )
    return out


# ------------------------------------------------------------------ map


def _geojson(geometry: Any) -> dict[str, Any] | None:
    import json

    return json.loads(geometry.json) if geometry is not None else None


def division_shapes(user: Any) -> list[dict[str, Any]]:
    """Each division's outline: the union of its wards' boundaries, simplified."""
    out = []
    for division in divisions(user):
        merged = Ward.objects.filter(
            police_division_link__division=division, boundary__isnull=False
        ).aggregate(shape=Union("boundary"))["shape"]
        if merged is not None:
            merged = merged.simplify(SIMPLIFY, preserve_topology=True)
        out.append(
            {
                "id": str(division.pk),
                "code": division.code,
                "name_bn": division.name_bn,
                "name_en": division.name_en,
                "boundary": _geojson(merged),
            }
        )
    return out


def place_points(user: Any) -> list[dict[str, Any]]:
    ids = division_scope(user)
    qs = InspectionPlace.objects.filter(is_active=True, latitude__isnull=False)
    if ids is not None:
        qs = qs.filter(division_id__in=ids)
    return [
        {
            "id": str(p.pk),
            "division": str(p.division_id),
            "name_bn": p.name_bn,
            "name_en": p.name_en,
            "address_bn": p.address_bn,
            "address_en": p.address_en,
            "lat": float(p.latitude),  # type: ignore[arg-type]
            "lon": float(p.longitude),  # type: ignore[arg-type]
        }
        for p in qs
    ]


def fleet_points(
    user: Any, today: date, *, states: list[str] | None = None
) -> list[dict[str, Any]]:
    """Garages with the live vehicles parked there counted by fitness state (a marker per garage:
    a vehicle has no position of its own). ``states`` keeps only the vehicles in those states."""
    links = fleet_links(user, today).order_by()
    if states:
        links = links.filter(state__in=states)  # type: ignore[misc]  # an annotation
    per_garage: dict[Any, dict[str, int]] = defaultdict(lambda: dict.fromkeys(STATES, 0))
    rows = links.values("garage_id", "state").annotate(  # type: ignore[misc]
        n=Count("vehicle_id", distinct=True)
    )
    for row in rows:
        per_garage[row["garage_id"]][row["state"]] = row["n"]
    out = []
    for garage in Garage.objects.filter(pk__in=list(per_garage)):
        counts = per_garage[garage.pk]
        worst = next(
            (s for s in (renewals.EXPIRED, renewals.EXPIRING, renewals.NONE) if counts[s]),
            renewals.VALID,
        )
        out.append(
            {
                "id": str(garage.pk),
                "name_bn": garage.name_bn,
                "name_en": garage.name_en,
                "lat": garage.location.y,
                "lon": garage.location.x,
                "counts": counts,
                "total": sum(counts.values()),
                "worst": worst,
            }
        )
    return out


def fleet_map(
    user: Any, today: date | None = None, *, states: list[str] | None = None
) -> dict[str, Any]:
    day = today or timezone.localdate()
    return {
        "date": day,
        "window_days": renewals.window_days(day),
        "divisions": division_shapes(user),
        "places": place_points(user),
        "garages": fleet_points(user, day, states=states),
    }
