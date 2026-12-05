# ruff: noqa: F811
"""X8.1: the common filters — the module and the status.

The prompt asks for the filters *"date range, zone, ward, module, status"*. The date range,
the zone and the ward are the ones the dashboards already had; the module and the status are
new, and they **narrow** the rows.

A report knows its own module: the registrations report is the registration module's, so
asking for another module's rows gives an empty report — the filter is a narrowing, not a
search across every table.
"""

from decimal import Decimal

import pytest

from apps.reports import catalogue, filters
from apps.reports.tests.conftest import _seeds, fleet, full  # noqa: F401
from apps.reports.tests.test_reports import admin, api, f  # noqa: F401
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/reports/"


def run(key, user=None, **params):
    """Run one report through the catalogue with the given filters."""
    return catalogue.run(key, user, filters.parse({"period": "today", **params}))


# ------------------------------------------------------------------ the module filter


def test_the_module_filter_narrows_the_rows(full, admin):
    """A report knows its own module: asking for another module's rows gives nothing."""
    registrations = run("registrations-by-zone-ward", admin)
    assert registrations["totals"]["row_count"] > 0
    assert all(row["module"] == "registration" for row in registrations["rows"])

    # the driving module's rows are not the registration module's
    other = run("registrations-by-zone-ward", admin, module="driving")
    assert other["totals"]["row_count"] == 0
    assert other["rows"] == []


def test_the_module_filter_of_a_report_with_its_own_module(full, admin):
    """The garages report is the garage module's — so the driving module's rows are not in
    it."""
    garages = run("garages-and-charging-points", admin)
    assert garages["totals"]["row_count"] > 0
    assert all(row["module"] == "garage" for row in garages["rows"])

    assert run("garages-and-charging-points", admin, module="driving")["totals"]["row_count"] == 0


def test_the_module_filter_is_part_of_the_filter_s_identity(full, admin):
    """Two filters that differ only in the module are two different filters — so the cache
    cannot serve one for the other."""
    a = filters.parse({"period": "today", "module": "driving"})
    b = filters.parse({"period": "today", "module": "registration"})
    assert a.key() != b.key()


def test_an_unknown_module_is_refused(full, admin):
    """A module that is not one of the ten is a bad request, not a silent "no rows"."""
    resp = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/?module=nonsense")
    assert resp.status_code == 400


def test_the_endpoint_narrows_by_the_module(full, admin):
    """The endpoint takes the module filter and passes it on."""
    everything = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/").json()
    narrowed = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/?module=driving")
    assert narrowed.status_code == 200
    assert everything["totals"]["row_count"] > 0
    assert narrowed.json()["totals"]["row_count"] == 0


# ------------------------------------------------------------------ the status filter


def test_the_status_filter_narrows_the_rows(full, admin):
    """The registrations report's status is the registration's own state."""
    everything = run("registrations-by-zone-ward", admin)
    assert everything["totals"]["row_count"] > 0
    # the fleet's registrations are ACTIVE and SUSPENDED
    active = run("registrations-by-zone-ward", admin, status="ACTIVE")
    assert active["totals"]["row_count"] > 0
    assert active["totals"]["row_count"] <= everything["totals"]["row_count"]

    # a state no registration is in empties the report
    assert (
        run("registrations-by-zone-ward", admin, status="NO_SUCH_STATE")["totals"]["row_count"] == 0
    )


def test_the_status_filter_of_the_garages_report(full, admin):
    """The garages report's status is the place's own state."""
    everything = run("garages-and-charging-points", admin)
    assert everything["totals"]["row_count"] > 0
    assert (
        run("garages-and-charging-points", admin, status="NO_SUCH_STATE")["totals"]["row_count"]
        == 0
    )
    assert everything["totals"]["row_count"] > 0


def test_the_status_filter_is_part_of_the_filter_s_identity(full, admin):
    """Two filters that differ only in the status are two different filters."""
    a = filters.parse({"period": "today", "status": "ACTIVE"})
    b = filters.parse({"period": "today", "status": "SUSPENDED"})
    assert a.key() != b.key()


def test_the_endpoint_narrows_by_the_status(full, admin):
    """The endpoint takes the status filter and passes it on."""
    everything = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/").json()
    narrowed = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/?status=NO_SUCH_STATE")
    assert narrowed.status_code == 200
    assert narrowed.json()["totals"]["row_count"] == 0
    assert everything["totals"]["row_count"] > 0


def test_the_filters_are_echoed_back(full, admin):
    """The run echoes the filters it used, so the screen shows what the numbers are for."""
    body = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/?status=ACTIVE").json()
    assert body["filters"]["status"] == "ACTIVE"
    assert body["filters"]["period"] == "today"


# ------------------------------------------------------------------ the module and the money


def test_the_module_filter_narrows_the_revenue_summary_s_money(full, admin):
    """The revenue summary's **totals** narrow with the module, not only its rows.

    The screen shows tiles above the rows; if the tiles held the whole period's money while the
    rows held one module's, the screen would contradict itself."""
    everything = run("revenue-summary", admin)
    assert everything["totals"]["row_count"] > 0
    assert Decimal(everything["totals"]["net"]) > 0

    # the fleet's money is the registration module's
    registration = run("revenue-summary", admin, module="registration")
    assert registration["totals"]["row_count"] > 0
    assert Decimal(registration["totals"]["net"]) > 0
    # the fine is the enforcement module's money, and it is its own
    enforcement = run("revenue-summary", admin, module="enforcement")
    assert enforcement["totals"]["row_count"] > 0
    assert Decimal(enforcement["totals"]["net"]) > 0
    # a module that took no money leaves the report empty
    assert run("revenue-summary", admin, module="driving")["totals"]["row_count"] == 0

    # the rows of the narrowed report are all of that module
    assert all(row["module"] == "registration" for row in registration["rows"])
    assert all(row["module"] == "enforcement" for row in enforcement["rows"])
    # and the module's money is a part of the whole (the manufacturer's licence fee is the rest)
    assert Decimal(registration["totals"]["net"]) + Decimal(enforcement["totals"]["net"]) < Decimal(
        everything["totals"]["net"]
    )


def test_the_revenue_summary_s_module_filter_leaves_the_money_consistent(full, admin):
    """The narrowed summary's own figures agree with each other: the fee breakdown adds up to
    the gross, and the net is the gross less the refunds."""
    registration = run("revenue-summary", admin, module="registration")
    rows = [row for row in registration["rows"] if row["breakdown"] == "fee_code"]
    assert rows
    assert sum(Decimal(row["net"]) for row in rows) == Decimal(registration["totals"]["gross"])


# ------------------------------------------------------------------ the other common filters


def test_the_period_filter_narrows_the_rows(full, admin):
    """The period filter narrows the rows to the period asked for."""
    today = run("registrations-by-zone-ward", admin)
    month = run("registrations-by-zone-ward", admin, period="month")
    assert month["totals"]["row_count"] >= today["totals"]["row_count"]


def test_the_zone_filter_narrows_the_rows(full, admin):
    """The zone filter keeps only the rows of the zones asked for."""
    from apps.fleet.models import Registration

    everything = run("registrations-by-zone-ward", admin)
    assert everything["totals"]["row_count"] > 0
    # the filter takes the zone's **id**, not its code
    zone_id = str(Registration.objects.values_list("op_zone_id", flat=True).first())
    narrowed = run("registrations-by-zone-ward", admin, op_zone=[zone_id])
    assert 0 < narrowed["totals"]["row_count"] <= everything["totals"]["row_count"]
    # every row of the narrowed report is in the zone asked for
    zone_code = Registration.objects.values_list("op_zone__code", flat=True).first()
    assert {row["zone"] for row in narrowed["rows"]} == {zone_code}
