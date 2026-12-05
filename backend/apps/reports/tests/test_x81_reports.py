# ruff: noqa: F811, E501
"""X8.1: the thirteen pre-built reports.

The prompt: *"Thirteen reports listed under Reports; totals match each other in a consistency
test"* and *"One test per report; consistency test across revenue reports."*

This file does both:

- **one test per report** — each of the thirteen has its own test, which says what the report
  counts and what its totals are; and
- **the consistency test** — the four revenue reports read the **same rows** (the payments and
  the refunds, each on its own date, through ``apps.reports.revenue``), so their net totals are
  the same number and the revenue **summary** and the revenue **trend** agree with them too.

The revenue reports are the sharp end of ADR-X60: before it, the trend read the KPI view (the
invoices' paid totals, no refunds off) while the summary read the payments and the refunds, so
the same question had two answers. Now the four revenue reports and the trend and the summary all
read the same rows and cannot disagree.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.compliance.models import AnnualCycle
from apps.core import modules
from apps.reports import catalogue, filters, revenue, selectors, services
from apps.reports.models import ReportExport
from apps.reports.tests.conftest import _seeds, fleet, full  # noqa: F401
from apps.reports.tests.test_reports import admin, api, f  # noqa: F401
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/reports/"


def run(key, user=None, **params):
    """Run one report through the catalogue (the same path the endpoint takes)."""
    return catalogue.run(key, user, filters.parse({"period": "today", **params}))


# ------------------------------------------------------------------ the catalogue


def test_the_catalogue_lists_the_thirteen_reports_in_order(full, admin):
    """The prompt asks for thirteen; the list has thirteen, numbered 1 to 13."""
    entries = catalogue.catalogue(admin)
    assert len(entries) == 13
    assert [e["number"] for e in entries] == list(range(1, 14))
    assert len({e["key"] for e in entries}) == 13
    for entry in entries:
        assert entry["title_bn"] and entry["title_en"]
        assert entry["description_bn"] and entry["description_en"]
        assert entry["columns"]
        assert entry["export_formats"] == ["XLSX", "CSV", "PDF"]


def test_the_catalogue_is_scoped_to_what_the_caller_may_run(full, person):
    """A report whose permission the caller does not hold is not in the list at all."""
    # the citizen holds nothing: no report
    from apps.iam.models import User

    citizen = User.objects.create_user("c@dscc.local", None, user_type="CITIZEN")
    assert catalogue.catalogue(citizen) == []

    # the CRO holds page.reports and report.operations, but not the revenue ones
    cro = person("cro")
    keys = {e["key"] for e in catalogue.catalogue(cro)}
    assert "registrations-by-zone-ward" in keys
    assert "fines" in keys
    assert "revenue-summary" not in keys
    assert "revenue-by-application" not in keys


def test_the_endpoint_returns_the_list_and_one_report(full, admin):
    listing = api(admin).get(R + "fixed/reports/").json()
    assert len(listing["reports"]) == 13
    body = api(admin).get(R + "fixed/reports/revenue-summary/").json()
    assert body["key"] == "revenue-summary"
    assert body["columns"]
    assert "net" in body["totals"]
    assert api(admin).get(R + "fixed/reports/nope/").status_code == 404


def test_the_endpoint_refuses_a_report_the_caller_may_not_run(full, person):
    """The revenue report needs the revenue permission; a caller without it is refused."""
    cro = person("cro")
    assert api(cro).get(R + "fixed/reports/revenue-summary/").status_code == 403


# ------------------------------------------------------------------ 1: revenue by application


def test_report_1_revenue_by_application(full, admin):
    """One row per application (or request invoice), with the gross, the refunds and the net."""
    out = run("revenue-by-application", admin)
    assert out["totals"]["net"] != "0.00"
    assert out["totals"]["gross"] != "0.00"
    for row in out["rows"]:
        assert row["application_no"] or row["invoice_no"]
        assert Decimal(row["net"]) == Decimal(row["gross"]) - Decimal(row["refunded"])


# ------------------------------------------------------------------ 2: revenue by registration


def test_report_2_revenue_by_registration(full, admin):
    """One row per registration, with its ward."""
    out = run("revenue-by-registration", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["registration_no"] or row["invoice_no"]
        assert Decimal(row["net"]) == Decimal(row["gross"]) - Decimal(row["refunded"])


# ------------------------------------------------------------------ 3: revenue summary


def test_report_3_revenue_summary(full, admin):
    """The summary by fee code, by channel, by zone and by payee — and it is the summary's
    own total, not a recomputed one."""
    out = run("revenue-summary", admin)
    summary = revenue.summary(admin, filters.parse({"period": "today"}))
    assert out["totals"]["net"] == summary["total"]
    assert out["totals"]["gross"] == summary["gross"]
    assert out["totals"]["refunded"] == summary["refunded"]
    breakdowns = {row["breakdown"] for row in out["rows"]}
    assert {"fee_code", "channel", "zone", "payee"} <= breakdowns


# ------------------------------------------------------------------ 4: licence fee revenue


def test_report_4_licence_fee_revenue_by_module(full, admin):
    """Only the **licence** fees count here — the registration chain's money is not a licence
    fee — and the rows name their module."""
    out = run("licence-fee-revenue", admin)
    for row in out["rows"]:
        assert row["module"] != modules.REGISTRATION
        assert row["fee_code"]
    # the fleet's money is the registration chain's: the report is empty here, and that is right
    assert out["totals"]["row_count"] == len(out["rows"])


# ------------------------------------------------------------------ 5: dues and overdue renewals


def test_report_5_dues_and_overdue_renewals(full, admin):
    """The open renewal cycles: what is owed and what is overdue."""
    out = run("dues-and-overdue-renewals", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["registration_no"]
        assert Decimal(row["overdue"]) <= Decimal(row["due"])
    # the fleet's r4 has an OVERDUE cycle; the report shows the open ones
    assert AnnualCycle.objects.filter(registration=full.r4).exists()


# ------------------------------------------------------------------ 6: registrations by zone and ward


def test_report_6_registrations_by_zone_and_ward(full, admin):
    """One row per (zone, ward): the counts and the arrears."""
    out = run("registrations-by-zone-ward", admin)
    assert out["totals"]["registered"] == sum(row["registered"] for row in out["rows"])
    assert out["totals"]["registered"] == 6  # the fleet's six live registrations
    for row in out["rows"]:
        assert row["zone"]
        assert row["registered"] >= row["eligible"]


# ------------------------------------------------------------------ 7: pipeline and clock breaches


def test_report_7_pipeline_and_clock_breaches(full, admin):
    """The applications on their way, with the deadline their chain really keeps."""
    out = run("pipeline-and-clock-breaches", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    # the fleet's applications: three are still open (two in A, one in B)
    assert out["totals"]["in_review"] == 3
    # two of them are past their deadline
    assert out["totals"]["breached"] == 2
    for row in out["rows"]:
        assert row["sla_due_on"]
        assert row["breached"] in (True, False)


# ------------------------------------------------------------------ 8: fitness inspections


def test_report_8_fitness_inspections(full, admin):
    """The fitness certificates, with their issue and validity dates."""
    out = run("fitness-inspections", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["cert_no"]
        assert row["status"]
        assert row["module"] == modules.POLICE_FITNESS


# ------------------------------------------------------------------ 9: driving licences


def test_report_9_driving_licences(full, admin):
    """The driving licences and learner permits, with their validity."""
    out = run("driving-licences", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["licence_kind"] in ("DRIVING", "LEARNER")
        assert row["module"] == modules.DRIVING


# ------------------------------------------------------------------ 10: manufacturer licences and quota


def test_report_10_manufacturer_licences_and_quota(full, admin):
    """Each model's licence, its quota and the quota used."""
    out = run("manufacturer-licences-and-quota", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        # the manufacturer's code is optional (blank=True), the model's name is not
        assert row["model_name"]
        assert row["manufacturer_name_en"]
        assert row["module"] == modules.MANUFACTURER


# ------------------------------------------------------------------ 11: chassis ↔ registration


def test_report_11_chassis_and_registration(full, admin):
    """Which chassis went to which registration."""
    out = run("chassis-registrations", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["chassis_no"]


# ------------------------------------------------------------------ 12: garages and charging points


def test_report_12_garages_and_charging_points(full, admin):
    """The garages and the charging points, with their licences and their occupancy."""
    out = run("garages-and-charging-points", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["place_kind"] in ("GARAGE", "CHARGING")
        assert row["module"] == modules.GARAGE


# ------------------------------------------------------------------ 13: fines


def test_report_13_fines(full, admin):
    """The fines filed, paid and unpaid."""
    out = run("fines", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["case_no"]
        assert Decimal(row["paid"]) + Decimal(row["unpaid"]) == Decimal(row["fine_amount"])


# ------------------------------------------------------------------ the consistency test


def test_the_four_revenue_reports_and_the_summary_and_the_trend_are_the_same_number(full, admin):
    """The prompt's consistency test: *"totals match each other"*.

    The four revenue reports read the **same rows** — the successful payments and the refunds
    paid out, each on its own date (ADR-X60) — so their net totals are the same number. The
    revenue **summary** and the revenue **trend** read the same rows too, so all six agree."""
    period = filters.parse({"period": "today"})
    summary = revenue.summary(admin, period)
    expected = summary["total"]

    by_application = run("revenue-by-application", admin)["totals"]["net"]
    by_registration = run("revenue-by-registration", admin)["totals"]["net"]
    by_summary = run("revenue-summary", admin)["totals"]["net"]
    licence_fees = run("licence-fee-revenue", admin)["totals"]["net"]

    assert by_application == expected
    assert by_registration == expected
    assert by_summary == expected
    # the licence fee report counts only the licence money, so it is the part of the whole
    assert Decimal(licence_fees) <= Decimal(expected)

    trend = selectors.trends(admin, "revenue", period)
    assert sum(Decimal(p["value"]) for p in trend["points"]) == Decimal(expected)


def test_the_revenue_reports_agree_for_a_zone_officer_too(full, person):
    """The reports are scoped the same way for everybody: a zone officer sees their zone's
    money in all of them, and the summary agrees with the report."""
    officer = person("officer", zone=full.b)
    summary = revenue.summary(officer, filters.parse({"period": "today"}))
    by_summary = run("revenue-summary", officer)["totals"]["net"]
    by_application = run("revenue-by-application", officer)["totals"]["net"]
    assert by_summary == summary["total"]
    assert by_application == summary["total"]


def test_a_refund_is_taken_off_the_revenue_reports(full, admin, ops):
    """The refunds come off the revenue reports — the same way they come off the summary.

    The refunds are the reason the reports read the payments and the refunds rather than the
    invoices' paid totals (ADR-X60)."""
    from apps.finance import invoices, refunds
    from apps.finance.enums import InvoiceKind
    from apps.finance.tests.test_payments import through_checkout

    actor = full.actor
    before = Decimal(revenue.summary(admin, filters.parse({"period": "today"}))["total"])
    invoice = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[("REG_2P", 1)])
    payment = payments_start(actor, invoice)
    through_checkout(payment, "SUCCESS")
    amount = Decimal(payment.amount)
    assert Decimal(revenue.summary(admin, filters.parse({"period": "today"}))["total"]) == (
        before + amount
    )

    r = refunds.request_refund(
        actor=ops.asker, payment_id=payment.pk, amount=None, reason="wrong fee"
    )
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    refunds.record_payout(
        actor=ops.payer, refund_id=r.pk, method="BANK_TRANSFER", reference="TRX-1"
    )

    after = Decimal(revenue.summary(admin, filters.parse({"period": "today"}))["total"])
    assert after == before
    assert run("revenue-summary", admin)["totals"]["net"] == f"{before:.2f}"
    assert run("revenue-by-application", admin)["totals"]["net"] == f"{before:.2f}"


def payments_start(actor, invoice):
    from apps.finance import payments

    return payments.start_online_payment(
        actor=actor,
        invoice_id=invoice.pk,
        channel="BKASH",
        return_url="http://testserver/citizen/payments/return",
    )


@pytest.fixture
def ops(django_user_model, grant):
    """The three DSCC people a refund needs: the asker, the decider and the payer."""
    from apps.finance.tests.test_payments import staff

    base = ("page.revenue", "payment.record_counter", "payment.record_dscc")
    return type(
        "Ops",
        (),
        {
            "asker": staff(django_user_model, grant, *base),
            "admin": staff(django_user_model, grant, *base, "finance.refund_decide"),
            "payer": staff(django_user_model, grant, *base, "reconciliation.manage"),
        },
    )


# ------------------------------------------------------------------ the export path


@pytest.fixture
def object_store(monkeypatch):
    """An in-memory object store (no MinIO needed)."""
    objects: dict[str, bytes] = {}
    from apps.core import storage

    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(storage, "delete_object", lambda key: objects.pop(key, None))
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (f"https://files.test/{key}", date(2030, 1, 1)),
    )
    return objects


def test_a_fixed_report_can_be_queued_for_export(full, admin, object_store):
    """The export of a pre-built report is queued like a saved definition's — one row, one
    queue, one download link."""
    resp = api(admin).post(
        R + "fixed/reports/registrations-by-zone-ward/export/",
        {"format": "CSV"},
        format="json",
    )
    assert resp.status_code == 201, resp.content
    body = resp.json()
    assert body["report_key"] == "registrations-by-zone-ward"
    assert body["definition_id"] is None
    assert body["status"] == "PENDING"
    assert body["format"] == "CSV"


def test_a_fixed_report_export_refuses_a_report_the_caller_may_not_run(full, person):
    """The report's own permission opens the export — a caller without the revenue
    permission cannot export the revenue report."""
    cro = person("cro")
    resp = api(cro).post(
        R + "fixed/reports/revenue-summary/export/", {"format": "CSV"}, format="json"
    )
    assert resp.status_code == 403


def test_a_fixed_report_export_refuses_an_unknown_report(full, admin, object_store):
    """An unknown key is a 404, not a 500."""
    resp = api(admin).post(R + "fixed/reports/nope/export/", {"format": "CSV"}, format="json")
    assert resp.status_code == 404


def test_a_fixed_report_export_builds_the_same_rows_the_screen_shows(full, admin, object_store):
    """The exported file is what the screen shows: the same builder, the same filters, the
    same scope — so the row counts agree."""
    key = "registrations-by-zone-ward"
    on_screen = run(key, admin)
    export = ReportExport.objects.create(
        report_key=key,
        format="CSV",
        status="PENDING",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=admin,
    )
    services.finalize_export(export.pk, "CSV")
    export.refresh_from_db()
    assert export.status == "READY"
    assert export.file is not None
    body = object_store[export.file.object_key].decode("utf-8-sig")
    lines = [line for line in body.splitlines() if line.strip()]
    # the header plus one line per row (the report's rows are one per zone/ward)
    assert len(lines) == len(on_screen["rows"]) + 1


def test_a_fixed_report_export_honours_the_filters_it_was_given(full, admin, object_store):
    """The filters travel with the export row, so the worker builds the file from the same
    rows the screen showed — not from "today" whatever the caller asked for."""
    key = "revenue-by-application"
    export = ReportExport.objects.create(
        report_key=key,
        filters={"period": "month"},
        format="CSV",
        status="PENDING",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=admin,
    )
    services.finalize_export(export.pk, "CSV")
    export.refresh_from_db()
    assert export.status == "READY"
    assert export.file is not None
    body = object_store[export.file.object_key].decode("utf-8-sig")
    lines = [line for line in body.splitlines() if line.strip()]
    expected = catalogue.run(key, admin, filters.parse({"period": "month"}))["rows"]
    assert len(lines) == len(expected) + 1


def test_a_fixed_report_export_is_refused_for_a_report_without_rows(full, admin, object_store):
    """An empty report cannot be exported — the file would be a header and nothing else."""
    from apps.core.exceptions import BusinessRuleError

    export = ReportExport.objects.create(
        report_key="driving-licences",
        format="CSV",
        status="PENDING",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=admin,
    )
    with pytest.raises(BusinessRuleError):
        services.finalize_export(export.pk, "CSV")


def test_a_fixed_report_export_download_needs_the_reports_permission(full, admin, person):
    """The download checks the report's own permission — a caller who lost it cannot still
    fetch a revenue export they queued earlier.

    The row is the CRO's **own**, so the row's owner check passes and the report's permission
    is the only thing that can refuse it."""
    cro = person("cro")
    export = ReportExport.objects.create(
        report_key="revenue-summary",
        format="CSV",
        status="READY",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=cro,
    )
    # the CRO holds page.reports but not the revenue permission the report needs
    assert api(cro).get(f"{R}exports/{export.pk}/download/").status_code == 404


def test_a_fixed_report_export_download_works_for_the_caller_who_may_run_it(
    full, admin, object_store
):
    """The admin holds the revenue permission, so the download goes through."""
    export = ReportExport.objects.create(
        report_key="revenue-summary",
        format="CSV",
        status="PENDING",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=admin,
    )
    services.finalize_export(export.pk, "CSV")
    export.refresh_from_db()
    assert export.status == "READY"
    resp = api(admin).get(f"{R}exports/{export.pk}/download/")
    assert resp.status_code == 200, resp.content
    assert resp.json()["download_url"]
    assert resp.json()["expires_at"]
