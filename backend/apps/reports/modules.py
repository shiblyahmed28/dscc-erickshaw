"""Key counts of a module's landing page (X3.5). One figure per row: each needs its own
permission and goes through the same scoped query as the list it links to, so a number never
shows more than that list would."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from apps.core import modules as m
from apps.core.permissions import user_has_permission


@dataclass(frozen=True)
class Count:
    module: str
    key: str  # label: nav:count.<key>
    path: str  # the officer-portal page it links to
    permissions: tuple[str, ...]  # any one is enough
    query: Callable[[Any], QuerySet[Any]]


def _applications(*types: str) -> Callable[[Any], QuerySet[Any]]:
    """Applications on their way: the registration ones, or the licence ones of ``types``."""

    def query(user: Any) -> QuerySet[Any]:
        from apps.workflow import selectors
        from apps.workflow.enums import IN_PROGRESS_STATES, LICENCE_OPEN_STATES, LICENCE_TYPES

        qs = selectors.scope_applications(user, "page.applications")
        if types:
            return qs.filter(type__in=types, state__in=LICENCE_OPEN_STATES)
        return qs.exclude(type__in=LICENCE_TYPES).filter(state__in=IN_PROGRESS_STATES)

    return query


def _tasks(user: Any) -> QuerySet[Any]:
    from apps.workflow import approval_selectors

    return approval_selectors.visible_tasks(user, "mine")


def _vehicles(user: Any) -> QuerySet[Any]:
    from apps.fleet import selectors
    from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
    from apps.fleet.models import Registration

    return Registration.objects.filter(
        status__in=LIVE_REGISTRATION_STATUSES,
        vehicle_id__in=selectors.scope_vehicles(user).values("pk"),
    )


def _bookings(user: Any) -> QuerySet[Any]:
    from apps.police import selectors
    from apps.police.enums import OPEN_STATUSES

    return selectors.scope_bookings(user).filter(status__in=OPEN_STATUSES)


def _cases(user: Any) -> QuerySet[Any]:
    from apps.enforcement import selectors
    from apps.enforcement.enums import CaseStatus

    return selectors.readable_cases(user).filter(status=CaseStatus.FILED)


def _chassis(user: Any) -> QuerySet[Any]:
    from apps.fleet.enums import ChassisApproval
    from apps.fleet.models import ChassisMaster

    waiting = (ChassisApproval.SUBMITTED, ChassisApproval.VERIFIED)
    return ChassisMaster.objects.filter(approval_status__in=waiting)


def _licences(*kinds: str) -> Callable[[Any], QuerySet[Any]]:
    def query(user: Any) -> QuerySet[Any]:
        from apps.licensing import selectors
        from apps.licensing.enums import LicenceStatus

        qs = selectors.staff_licences(user).filter(status=LicenceStatus.ACTIVE)
        return qs.filter(kind__in=kinds) if kinds else qs

    return query


def _garages(user: Any) -> QuerySet[Any]:
    from apps.geo.enums import GarageStatus
    from apps.geo.models import Garage
    from apps.iam.scoping import scope_queryset

    return scope_queryset(
        Garage.objects.filter(status=GarageStatus.APPROVED),
        user,
        "page.garages",
        scope_paths={"OP_ZONE": "ward__op_zone_id", "WARD": "ward_id"},
    )


def _appointments(user: Any) -> QuerySet[Any]:
    from apps.licensing import selectors
    from apps.licensing.enums import AppointmentStatus

    return selectors.staff_appointments(user).filter(
        status=AppointmentStatus.SCHEDULED, date__gte=timezone.localdate()
    )


def _rounds(user: Any) -> QuerySet[Any]:
    from apps.licensing import selectors
    from apps.licensing.enums import RoundStatus

    return selectors.committee_rounds(user).filter(status=RoundStatus.OPEN)


def _ride_places(user: Any) -> QuerySet[Any]:
    from apps.iam.scoping import scope_queryset
    from apps.ride.models import Place

    rows = Place.objects.filter(is_active=True)
    held = [
        scope_queryset(rows, user, code, scope_field="zone_id")
        for code in ("ride.view", "settings.dscc.ride")
    ]
    return held[0] | held[1]


def _invoices(user: Any) -> QuerySet[Any]:
    from apps.finance import selectors
    from apps.finance.enums import InvoiceStatus

    return selectors.visible_invoices(user).filter(
        status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL)
    )


def _saved_reports(user: Any) -> QuerySet[Any]:
    from .views import _definition_queryset

    return _definition_queryset(user)


def _users(user: Any) -> QuerySet[Any]:
    from apps.iam import scoping
    from apps.iam.models import User

    return scoping.administration_queryset(
        User.objects.filter(user_type="STAFF", is_active=True), user
    )


def _roles(user: Any) -> QuerySet[Any]:
    from apps.iam import selectors
    from apps.iam.models import Role

    qs = Role.objects.filter(is_active=True)
    if selectors.is_super_admin(user):
        return qs
    return qs.filter(organisation_kind__in=selectors.listed_role_kinds(user))


COUNTS: tuple[Count, ...] = (
    Count(m.REGISTRATION, "applicationsOpen", "/applications", ("page.applications",),
          _applications()),
    Count(m.REGISTRATION, "myApprovals", "/approvals", ("page.approvals",), _tasks),
    Count(m.REGISTRATION, "registrations", "/registrations", ("page.vehicles",), _vehicles),
    Count(m.POLICE_FITNESS, "bookingsOpen", "/police/bookings", ("page.police_bookings",),
          _bookings),
    Count(m.ENFORCEMENT, "casesOpen", "/enforcement", ("case.manage", "case.view"), _cases),
    Count(m.MANUFACTURER, "chassisWaiting", "/chassis-review", ("page.chassis_review",),
          _chassis),
    Count(m.MANUFACTURER, "makerLicences", "/licences", ("page.licences",),
          _licences("MANUFACTURER")),
    Count(m.DRIVING, "drivingApplications", "/applications", ("page.applications",),
          _applications("DRIVING_LICENCE")),
    Count(m.DRIVING, "drivingLicences", "/licences", ("page.licences",),
          _licences("DRIVING", "LEARNER")),
    Count(m.GARAGE, "garages", "/garages", ("page.garages",), _garages),
    Count(m.GARAGE, "garageApplications", "/applications", ("page.applications",),
          _applications("GARAGE_LICENCE")),
    Count(m.GARAGE, "garageLicences", "/licences", ("page.licences",),
          _licences("GARAGE", "CHARGING")),
    Count(m.LICENSING, "licences", "/licences", ("page.licences",), _licences()),
    Count(m.LICENSING, "appointments", "/appointments", ("page.appointments",), _appointments),
    Count(m.LICENSING, "committeeRounds", "/committee", ("page.committee",), _rounds),
    Count(m.RIDE, "ridePlaces", "/ride/places", ("ride.view", "settings.dscc.ride"), _ride_places),
    Count(m.FINANCE, "unpaidInvoices", "/revenue?tab=invoices", ("page.revenue",), _invoices),
    Count(m.REPORTS, "savedReports", "/reports", ("page.reports",), _saved_reports),
    Count(m.ADMINISTRATION, "users", "/users", ("page.users",), _users),
    Count(m.ADMINISTRATION, "roles", "/roles", ("page.roles",), _roles),
)  # fmt: skip


def summary(user: Any, module: str) -> list[dict[str, Any]]:
    """The counts of ``module`` the user may see (none is fine: the page still has its links)."""
    return [
        {"key": c.key, "path": c.path, "value": c.query(user).count()}
        for c in COUNTS
        if c.module == module and any(user_has_permission(user, p) for p in c.permissions)
    ]
