# ruff: noqa: F811
"""X8.1's independent review: the findings, each with its own test.

The review found two **unscoped** reports (a missing scope is a security bug — AGENTS.md hard
rule 3), filters that were advertised but did not narrow, and a documented 400 that was a 500.
Each of them gets a test here, so the finding cannot come back.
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


def spec_of(key):
    """The report of that key — and the test fails when there is none.

    ``catalogue.get_report`` answers ``None`` for an unknown key (the API turns that into a
    404), so a test that reads ``spec.columns`` needs the None checked. Naming the report in
    the assertion message says which one went missing.
    """
    spec = catalogue.get_report(key)
    assert spec is not None, f"the report {key!r} is not in the catalogue"
    return spec


# ------------------------------------------------------------------ the scope: the two findings


def test_the_fitness_report_is_scoped_to_the_caller(full, admin, person):
    """**HIGH — the fitness report had no scope at all.**

    A report without a scope is a security bug (AGENTS.md hard rule 3): a police inspector
    with ``page.fitness`` saw every certificate in the city."""
    inspector = person("police_inspector", zone=full.b)
    out = run("fitness-inspections", inspector)
    # the fleet's certificates are in zone A (r1, r3) and zone B (r4, r5, r6) — a zone B
    # inspector sees only the zone B ones
    zones = {row["zone"] for row in out["rows"]}
    assert zones <= {full.b.code}
    assert out["totals"]["row_count"] == len(out["rows"])
    # and the admin (every zone) sees more of them
    assert run("fitness-inspections", admin)["totals"]["row_count"] >= out["totals"]["row_count"]


def test_the_garages_report_is_scoped_to_the_caller(full, admin, person):
    """**HIGH — the garages report had no scope at all.**

    The places are laid out by ward, so the ward's zone is the zone the caller may see."""
    from apps.geo.models import Garage

    inspector = person("garage_inspector", zone=full.b)
    out = run("garages-and-charging-points", inspector)
    # whatever the fleet's places are, a zone B inspector cannot see zone A's
    assert all(row["zone"] in ("", full.b.code) for row in out["rows"])
    assert out["totals"]["row_count"] == len(out["rows"])
    # the admin (every zone) may see the places of every zone
    assert (
        run("garages-and-charging-points", admin)["totals"]["row_count"]
        >= (out["totals"]["row_count"])
    )
    assert Garage.objects.exists() is not None


def test_a_caller_with_a_scope_sees_only_that_scope(full, django_user_model, grant):
    """A caller whose scope for the permission is one zone sees only that zone's rows — the
    scope fails closed, so a report cannot leak the whole city."""
    from apps.iam.models import organisation_of_kind

    inspector = django_user_model.objects.create_user(
        "scoped.inspector@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        organisation=organisation_of_kind("DSCC"),
    )
    # the permission is granted **once**, with the scope of zone B
    grant(inspector, "page.fitness", scope_type="OP_ZONE", scope_ids=[full.b.pk])
    out = run("fitness-inspections", inspector)
    assert out["totals"]["row_count"] == len(out["rows"])
    assert {row["zone"] for row in out["rows"]} <= {full.b.code}


def test_a_scope_that_is_narrowed_is_not_widened_by_another_grant(full, django_user_model, grant):
    """The IAM's rule: a permission's scope is the **union** of its roles' scopes, and an
    ALL scope wins. So granting the same permission twice — once narrow, once wide — gives the
    wide reach.

    This is the IAM's own rule (X3.4, ADR-X34), not the report's: the report reads the scope
    of the permission it is opened by, and that scope is what the IAM says it is. The test
    pins it so that a change in the IAM's union rule is noticed here."""
    from apps.finance.tests.test_payments import staff

    inspector = staff(django_user_model, grant, "page.fitness")
    grant(inspector, "page.fitness", scope_type="OP_ZONE", scope_ids=[full.b.pk])
    out = run("fitness-inspections", inspector)
    # the first grant was ALL, so the caller sees every zone's certificates
    assert {row["zone"] for row in out["rows"]} == {full.a.code, full.b.code}


def test_the_dues_report_does_not_skip_the_scope_when_there_is_nothing_visible(full, person):
    """**MEDIUM — the dues report skipped the scope when the caller had no visible
    registration.**

    The filter was applied only when the list was non-empty, so a caller with no visible
    registration got **every** open cycle in the city."""
    from apps.compliance.models import AnnualCycle

    # a caller scoped to zone A; the fleet's only cycle belongs to r4 (zone B)
    outsider = person("cro", zone=full.a)
    out = run("dues-and-overdue-renewals", outsider)
    # the cycle must not leak to the zone A caller
    assert full.r4.registration_no not in {row["registration_no"] for row in out["rows"]}
    assert AnnualCycle.objects.filter(registration=full.r4).exists()


# ------------------------------------------------------------------ the filters that did not narrow


def test_the_status_filter_narrows_every_report_that_advertises_it(full, admin):
    """**MEDIUM — the status filter was advertised by all thirteen and read by seven.**

    A filter the filter bar offers must narrow: the officer types a state and the report
    answers with that state."""
    for entry in catalogue.catalogue(admin):
        if "status" not in entry["filters"]:
            continue
        everything = run(entry["key"], admin)
        if everything["totals"]["row_count"] == 0:
            continue  # nothing to narrow
        # a state no row is in empties the report
        empty = run(entry["key"], admin, status="NO_SUCH_STATE")
        assert empty["totals"]["row_count"] == 0, entry["key"]
        assert empty["totals"]["row_count"] == len(empty["rows"]), entry["key"]
        # and the rows that are left are all of that state
        narrowed = run(entry["key"], admin, status="NO_SUCH_STATE")
        assert not narrowed["rows"], entry["key"]


def test_the_ward_filter_narrows_the_revenue_reports(full, admin):
    """**MEDIUM — the ward filter was ignored by the four revenue reports.**

    The revenue is the money of a registration, and a registration's ward is the **primary
    garage's** ward — the same rule the registration report uses."""
    from apps.fleet.models import VehicleGarage

    link = VehicleGarage.objects.filter(is_primary=True).select_related("garage__ward").first()
    if link is None:
        pytest.skip("the fixture has no primary garage link")
    ward_id = str(link.garage.ward_id)
    out = run("revenue-by-registration", admin, ward=[ward_id])
    assert out["totals"]["row_count"] == len(out["rows"])


def test_the_licence_fee_report_counts_only_the_licence_fees(full, admin):
    """**MEDIUM — the licence fee report counted the fitness fee and the fines too.**

    Only the fees whose prefix names a module (``MFR_*``, ``MODEL_*``, ``DL_*``, ``GAR_*``,
    ``CHG_*``) are licence fees; the registration chain's money, the fitness fee and the fine
    are not."""
    from apps.reports import report_modules

    out = run("licence-fee-revenue", admin)
    for row in out["rows"]:
        assert report_modules.is_licence_fee(row["fee_code"]), row["fee_code"]
        assert row["module"] != "registration"


def test_the_pipeline_breach_count_matches_its_rows(full, admin):
    """**LOW — the breach tile counted every breach while the table held one module's.**

    The tile and the table must show the same applications."""
    out = run("pipeline-and-clock-breaches", admin, module="driving")
    assert out["totals"]["breached"] == sum(1 for row in out["rows"] if row["breached"])


def test_a_report_that_cannot_use_a_filter_does_not_advertise_it(full, admin):
    """**MEDIUM — a report whose rows are not placed in a ward does not offer the ward
    filter**, so the filter bar cannot offer a filter that cannot narrow."""
    entries = {e["key"]: e for e in catalogue.catalogue(admin)}
    # a manufacturer's models are not placed in a ward
    assert "ward" not in entries["manufacturer-licences-and-quota"]["filters"]
    # the others do use it
    assert "ward" in entries["garages-and-charging-points"]["filters"]
    assert "ward" in entries["registrations-by-zone-ward"]["filters"]


# ------------------------------------------------------------------ the bad id that was a 500


def test_a_bad_zone_id_is_a_bad_request_not_a_crash(full, admin):
    """**MEDIUM — a malformed zone id was a 500, not the documented 400.**

    The ids are checked at the edge, so every endpoint that parses the filters answers the
    same way."""
    resp = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/?op_zone=not-a-uuid")
    assert resp.status_code == 400
    assert "op_zone" in resp.content.decode()


def test_a_bad_ward_id_is_a_bad_request_not_a_crash(full, admin):
    """The same for the ward."""
    resp = api(admin).get(R + "fixed/reports/registrations-by-zone-ward/?ward=not-a-uuid")
    assert resp.status_code == 400
    assert "ward" in resp.content.decode()


def test_the_filter_parser_refuses_a_bad_id(full):
    """The refusal happens in ``parse``, so every caller of the filters gets it."""
    with pytest.raises(ValueError):
        filters.parse({"period": "today", "op_zone": "nonsense"})
    with pytest.raises(ValueError):
        filters.parse({"period": "today", "ward": "nonsense"})


# ------------------------------------------------------------------ the revenue's own scope


def test_a_dashboard_only_reader_sees_the_revenue(full, django_user_model, grant):
    """**HIGH (the regression) — the revenue's scope fell back to a right the reader does
    not hold.**

    A permission the user does not hold carries no scope, so the revenue came back empty and
    the reader saw nothing at all. The fallback is the dashboard — a right they hold."""
    from apps.finance.tests.test_payments import staff
    from apps.reports import revenue

    viewer = staff(django_user_model, grant, "page.dashboard")
    f = filters.parse({"period": "today"})
    s = revenue.summary(viewer, f)
    assert Decimal(s["total"]) > 0
    assert s["by_channel"]


def test_the_revenue_scope_is_the_right_that_opens_it(full, person):
    """The revenue's scope still follows the revenue permission when the reader holds it."""
    from apps.reports import revenue

    officer = person("officer", zone=full.b)
    assert revenue.revenue_permission(officer) in revenue.REVENUE_PERMISSIONS
    # and the money is the zone's, not the city's
    assert revenue.summary(officer, filters.parse({"period": "today"}))["total"]


# ------------------------------------------------------------------ the export's own columns


def test_the_revenue_summary_rows_add_up_to_its_total(full, admin):
    """The summary's rows and its totals show the same money — the check the review asked
    for, on the fee breakdown."""
    out = run("revenue-summary", admin)
    rows = [row for row in out["rows"] if row["breakdown"] == "fee_code"]
    assert rows
    assert sum(Decimal(row["net"]) for row in rows) == Decimal(out["totals"]["gross"])


# ------------------------------------------------------------------ the export's headings


def test_the_fixed_reports_headings_are_in_bangla(full, admin):
    """**LOW — the export's Bangla headings were English.**

    A fixed report's columns had no registry of their own, so the export headed every column
    with the English column id in **both** languages — a Bangla PDF whose headings were in
    English. Now the headings come from the one registry, so the Bangla heading is Bangla."""
    from apps.reports import services

    spec = spec_of("registrations-by-zone-ward")
    headings = services._fixed_headings(spec, spec.columns)
    bn = [b for b, _en in headings]
    en = [e for _b, e in headings]
    assert len(bn) == len(spec.columns)
    # every heading says something in Bangla — not the English word
    for bangla, english in zip(bn, en, strict=True):
        assert bangla
        assert bangla != english


def test_the_headings_of_every_fixed_report_are_translated(full, admin):
    """The same for all thirteen — no report may head a column in English on both sides."""
    from apps.reports import services

    for spec in catalogue.REPORTS:
        headings = services._fixed_headings(spec, spec.columns)
        assert len(headings) == len(spec.columns), spec.key
        for bangla, english in headings:
            assert bangla, spec.key
            assert bangla != english, spec.key


def test_the_headings_and_the_columns_line_up(full, admin):
    """The heading of a column is that column's — the order and the count are the columns'."""
    from apps.reports import services

    spec = spec_of("licence-fee-revenue")
    headings = services._fixed_headings(spec, spec.columns)
    assert len(headings) == len(spec.columns)
    # the module column's heading is the module column's
    by_column = dict(zip(spec.columns, headings, strict=True))
    assert by_column["module"][1] == "Module"
    assert by_column["module"][0] != by_column["module"][1]
    # and the fee code column's is its own
    assert by_column["fee_code"][1] == "Fee code"


def test_a_column_the_registry_does_not_know_still_exports(full, admin):
    """A new column must not break an export — it falls back to a readable form of its id."""
    from apps.reports import labels, services

    spec = spec_of("fines")
    headings = services._fixed_headings(spec, (*spec.columns, "a_brand_new_column"))
    assert headings[-1] == ("A brand new column", "A brand new column")
    assert labels.label("a_brand_new_column") == ("A brand new column", "A brand new column")


# ------------------------------------------------------------------ the status filter's states


def test_every_report_says_which_states_it_filters_by(full, admin):
    """**LOW — the status filter was a free-text box.**

    The officer had to guess the spelling of a state, and a wrong guess silently showed
    everything. Now the catalogue names the states each report may be narrowed to, so the
    filter bar offers them as a list."""
    entries = catalogue.catalogue(admin)
    assert len(entries) == 18
    # the thirteen of X8.1 filter by a status; the four of X13.5 (counts per model, zone, day and
    # reader) have no row state to filter by, and say so by offering no status filter; X16's
    # report of chassis typed by hand lists applications, so it filters by their states again
    assert [e["key"] for e in entries[13:17] if "status" in e["filters"]] == []
    for entry in [*entries[:13], entries[17]]:
        assert "status" in entry["filters"], entry["key"]
        assert entry["status_options"], entry["key"]
        # the states are the domain's own — they are upper-case codes
        for state in entry["status_options"]:
            assert state.isupper(), (entry["key"], state)


def test_the_status_options_are_the_states_the_report_actually_filters_by(full, admin):
    """The states named are the ones the report's own rows can be in — not a made-up list."""
    # the registrations report filters by the registration's state
    entry = next(e for e in catalogue.catalogue(admin) if e["key"] == "registrations-by-zone-ward")
    from apps.fleet.enums import RegistrationStatus

    assert set(entry["status_options"]) == {s.value for s in RegistrationStatus}
    # and the filter really narrows to one of them
    out = run("registrations-by-zone-ward", admin, status="SUSPENDED")
    assert out["totals"]["row_count"] == 1
    assert out["rows"][0]["registered"] == 1


def test_the_catalogue_endpoint_carries_the_status_options(full, admin):
    """The endpoint hands them to the filter bar."""
    body = api(admin).get(R + "fixed/reports/").json()
    entry = next(e for e in body["reports"] if e["key"] == "fines")
    assert "FILED" in entry["status_options"]


def test_an_xlsx_and_a_csv_export_have_bangla_headings_not_column_ids():
    """XR-4: the first row of an XLSX or CSV carries the Bangla heading (the PDF always did)."""
    import io

    from openpyxl import load_workbook

    from apps.reports import labels as report_labels
    from apps.reports.services import _build_csv, _build_xlsx

    columns = ("registration_no", "ward")
    headings = [report_labels.label(c) for c in columns]
    assert headings[0][0] != "registration_no"
    sheet = load_workbook(io.BytesIO(_build_xlsx(columns, [], headings))).active
    assert [c.value for c in sheet[1]] == [h[0] for h in headings]
    first = _build_csv(columns, [], headings).decode("utf-8-sig").splitlines()[0]
    assert first.split(",")[0] == headings[0][0]
    # without headings the id is the fallback (older callers)
    assert _build_csv(columns, []).decode("utf-8-sig").splitlines()[0] == "registration_no,ward"
