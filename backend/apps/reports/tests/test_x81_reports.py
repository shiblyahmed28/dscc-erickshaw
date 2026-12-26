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
    """The prompt asks for thirteen; the list has those thirteen, numbered 1 to 13, and the four
    reports of the smart plates and chips (X13.5) after them, numbered 14 to 17, then the report of chassis typed by hand (X16), number 18."""
    entries = catalogue.catalogue(admin)
    assert len(entries) == 18
    assert [e["number"] for e in entries] == list(range(1, 19))
    assert len({e["key"] for e in entries}) == 18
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
    assert len(listing["reports"]) == 18  # the thirteen of X8.1, the four of X13.5 and X16's
    body = api(admin).get(R + "fixed/reports/revenue-summary/").json()
    assert body["key"] == "revenue-summary"
    assert body["columns"]
    assert "net" in body["totals"]
    assert api(admin).get(R + "fixed/reports/nope/").status_code == 404


def test_every_column_and_total_of_every_report_has_its_own_words(full, admin):
    """X11 (I-42): a report showed raw keys as headings. ``labels.label`` would make words of an
    unknown id, so the registry itself is checked."""
    from apps.reports import catalogue
    from apps.reports.labels import LABELS

    not_shown = {"by_state", "open_states"}  # nested totals the page leaves out
    missing = {}
    for spec in catalogue.REPORTS:
        body = api(admin).get(R + f"fixed/reports/{spec.key}/").json()
        names = {*body["columns"], *body["totals"]}
        assert set(body["column_labels"]) == names
        if gap := names - LABELS.keys() - not_shown:
            missing[spec.key] = gap
    assert missing == {}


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
    # the fleet's money belongs to registrations, so every row names one
    assert out["rows"]
    for row in out["rows"]:
        assert row["registration_no"]
        assert row["payee"]
        assert Decimal(row["net"]) == Decimal(row["gross"]) - Decimal(row["refunded"])
    # r1 took the fitness fee and the fine's money; r6 took the renewal
    numbers = {row["registration_no"] for row in out["rows"]}
    assert full.r1.registration_no in numbers
    assert full.r6.registration_no in numbers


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
    assert out["totals"]["row_count"] == len(out["rows"])
    # the fleet's licence money is the manufacturer's licence fee — and it is **not** the
    # registration chain's money (the fitness fee and the renewal are not licence fees)
    codes = {row["fee_code"] for row in out["rows"]}
    assert codes == {"MFR_LIC"}
    assert out["totals"]["gross"] != "0.00"
    assert all(row["module"] == modules.MANUFACTURER for row in out["rows"])


# ------------------------------------------------------------------ 5: dues and overdue renewals


def test_report_5_dues_and_overdue_renewals(full, admin):
    """The open renewal cycles: what is owed and what is overdue."""
    out = run("dues-and-overdue-renewals", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["registration_no"]
        assert Decimal(row["overdue"]) <= Decimal(row["due"])
    # the fleet's r4 has an OVERDUE cycle; the report shows the **open** ones — r2's cycle,
    # which is past its renewal date and still unpaid
    assert AnnualCycle.objects.filter(registration=full.r4).exists()
    numbers = {row["registration_no"] for row in out["rows"]}
    assert numbers == {full.r2.registration_no}
    row = out["rows"][0]
    assert row["invoice_no"] == full.open_invoice.invoice_no
    assert Decimal(row["due"]) == Decimal(full.open_invoice.total)
    # it is past its renewal date, so the whole of it is overdue
    assert Decimal(row["overdue"]) == Decimal(full.open_invoice.total)
    assert out["totals"]["overdue"] == out["totals"]["due"] != "0.00"


# ------------------------------------------------------------------ 6: registrations by zone and ward


def test_report_6_registrations_by_zone_and_ward(full, admin):
    """One row per (zone, ward): the counts and the arrears."""
    out = run("registrations-by-zone-ward", admin)
    assert out["totals"]["registered"] == sum(row["registered"] for row in out["rows"])
    assert out["totals"]["registered"] == 6  # the fleet's six live registrations
    for row in out["rows"]:
        assert row["zone"]
        assert row["registered"] >= row["eligible"]

    # the rows are **per (zone, ward)** — the fleet's registrations sit in two zones, and the
    # ones that carry no ward (r1, r2) group together under the empty ward
    assert {row["zone"] for row in out["rows"]} == {full.a.code, full.b.code}
    rows = {(row["zone"], str(row["ward"])): row for row in out["rows"]}
    # zone A holds r1, r2 (no ward) and r3 (ward 11, suspended); zone B holds r4, r5, r6
    assert rows[(full.a.code, "")]["registered"] == 2
    assert rows[(full.a.code, str(full.ward_a.number))]["registered"] == 1
    assert rows[(full.b.code, "")]["registered"] == 3
    # r3 is suspended, so it is registered but **not** legally eligible
    assert rows[(full.a.code, str(full.ward_a.number))]["eligible"] == 0
    # and the arrears are the fleet's two owing registrations — r4's and r2's cycles
    assert out["totals"]["arrears"] == "11500.00"
    assert out["totals"]["arrears"] != "0.00"
    assert Decimal(out["totals"]["arrears"]) > Decimal(
        run("dues-and-overdue-renewals", admin)["totals"]["due"]
    )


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

    # the fleet's five certificates (r1, r3, r4, r5, r6) — one row each
    assert out["totals"]["row_count"] == 5
    from apps.compliance.models import FitnessCertificate

    certs = set(FitnessCertificate.objects.values_list("cert_no", flat=True))
    assert {row["cert_no"] for row in out["rows"]} == certs
    # each row names the plate of its vehicle and the zone the vehicle stands in
    plates = {row["vehicle_plate"] for row in out["rows"]}
    assert len(plates) == 5
    zones = {row["zone"] for row in out["rows"]}
    assert zones == {full.a.code, full.b.code}
    # the certificate was issued today (the fixture issues it today, so "today" finds it) and
    # it is valid beyond the day it was issued
    row = next(r for r in out["rows"] if r["zone"] == full.a.code)
    assert row["issued_on"] == date.today().isoformat()
    assert date.fromisoformat(row["valid_until"]) > date.fromisoformat(row["issued_on"])
    assert row["status"] == "VALID"


# ------------------------------------------------------------------ 9: driving licences


def test_report_9_driving_licences(full, admin):
    """The driving licences and learner permits, with their validity."""
    out = run("driving-licences", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["licence_kind"] in ("DRIVING", "LEARNER")
        assert row["module"] == modules.DRIVING

    # the fleet's one driving licence — for o1, in ward 11 of zone A
    assert out["totals"]["row_count"] == 1
    row = out["rows"][0]
    assert row["licence_no"] == full.licence.licence_no
    assert row["licence_kind"] == "DRIVING"
    assert row["holder_name_en"] == full.o1.name_en
    assert row["status"] == "ACTIVE"
    assert row["ward"] == full.ward_a.number
    assert row["zone"] == full.a.code
    # the licence is valid beyond the day it was issued
    assert date.fromisoformat(row["valid_until"]) > date.fromisoformat(row["valid_from"])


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

    # the fleet's own model, with its licence and its quota of 100 — the world's sample
    # manufacturer has a model too (without a licence and without a quota), so the row is
    # looked up by its model name rather than by its position
    row = next(r for r in out["rows"] if r["model_name"] == full.model.model_name)
    assert row["manufacturer_name_en"] == full.maker.name_en
    assert row["manufacturer_code"] == full.maker.code
    assert row["licence_no"] == full.model_licence.licence_no
    assert row["licence_status"] == "ACTIVE"
    assert row["model_status"] == "APPROVED"
    assert row["quota_total"] == 100
    assert row["quota_used"] == 0
    assert row["quota_remaining"] == 100
    # the totals are the rows' own figures added up — the model without a quota adds nothing
    assert out["totals"]["quota_total"] == 100
    assert out["totals"]["quota_used"] == 0


# ------------------------------------------------------------------ 11: chassis ↔ registration


def test_report_11_chassis_and_registration(full, admin):
    """Which chassis went to which registration."""
    out = run("chassis-registrations", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["chassis_no"]

    # the fleet's one chassis — the one that went to r4 and was sold to its owner
    assert out["totals"]["row_count"] == 1
    row = out["rows"][0]
    assert row["chassis_no"] == full.r4.vehicle.chassis_master.chassis_no
    assert row["manufacturer"] == full.maker.name_en
    assert row["model_name"] == full.model.model_name
    assert row["registration_no"] == full.r4.registration_no
    assert row["owner_name"] == full.o2.name_en
    # the buyer is the owner (the chassis was sold to o2) and the NID is in full — the audience
    # is the DSCC and the manufacturers (ADR-X49)
    from apps.core import pii

    assert row["buyer_nid"] == pii.plain_nid(full.o2)
    assert row["owner_nid"] == pii.plain_nid(full.o2)
    assert row["sale_date"]
    assert row["zone"] == full.b.code


# ------------------------------------------------------------------ 12: garages and charging points


def test_report_12_garages_and_charging_points(full, admin):
    """The garages and the charging points, with their licences and their occupancy."""
    out = run("garages-and-charging-points", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["place_kind"] in ("GARAGE", "CHARGING")
        assert row["module"] == modules.GARAGE

    # the fleet's one garage and one charging point — the world's garage is a row too, so the
    # fleet's own place is looked up by its number rather than by its position
    assert out["totals"]["charging_points"] == 1
    by_no = {row["place_no"]: row for row in out["rows"] if row["place_no"]}
    garage = by_no[full.garage.garage_no]
    assert garage["place_kind"] == "GARAGE"
    assert garage["ward"] == full.ward_a.number
    assert garage["zone"] == full.a.code
    assert garage["capacity"] == 10
    assert garage["has_charging"] is True
    assert garage["licence_no"] == full.garage.licence_no
    assert garage["status"] == "ACTIVE"
    # one vehicle stands in it — r3's, the one the fixture linked
    assert garage["occupied"] == 1

    point = next(r for r in out["rows"] if r["place_kind"] == "CHARGING")
    assert point["ward"] == full.ward_b.number
    assert point["zone"] == full.b.code
    assert point["capacity"] == 5
    assert point["occupied"] == 0
    assert point["licence_no"] == full.point.licence_no


# ------------------------------------------------------------------ 13: fines


def test_report_13_fines(full, admin):
    """The fines filed, paid and unpaid."""
    out = run("fines", admin)
    assert out["totals"]["row_count"] == len(out["rows"])
    for row in out["rows"]:
        assert row["case_no"]
        assert Decimal(row["paid"]) + Decimal(row["unpaid"]) == Decimal(row["fine_amount"])

    # the fleet's one case — against r1's vehicle, its fine of 1000 paid
    assert out["totals"]["row_count"] == 1
    row = out["rows"][0]
    assert row["case_no"] == full.case.case_no
    assert row["offence_code"] == "R19-OVERSPEED"
    assert row["subject_type"] == "VEHICLE"
    assert row["fine_amount"] == "1000.00"
    assert row["paid"] == "1000.00"
    assert row["unpaid"] == "0.00"
    assert row["payment_status"] == "PAID"
    # the payer is the owner of the vehicle the case was filed against
    assert row["payer_name"] == full.o1.name_en
    assert row["zone"] == full.a.code
    # the totals are the rows' own figures added up
    assert out["totals"]["fine_amount"] == "1000.00"
    assert out["totals"]["paid"] == "1000.00"
    assert out["totals"]["unpaid"] == "0.00"
    assert out["totals"]["filed"] == 1


# ------------------------------------------------------------------ the consistency test


def test_the_four_revenue_reports_and_the_summary_and_the_trend_are_the_same_number(full, admin):
    """The prompt's consistency test: *"totals match each other"*.

    The four revenue reports read the **same rows** — the successful payments and the refunds
    paid out, each on its own date (ADR-X60) — so their net totals are the same number. The
    revenue **summary** and the revenue **trend** read the same rows too, so all six agree.

    The one that is **a part** of the whole is the report *by registration*: the money of no
    registration (the manufacturer's licence fee) belongs to no row of it, so its total is the
    whole minus that money — and never more."""
    period = filters.parse({"period": "today"})
    summary = revenue.summary(admin, period)
    expected = summary["total"]

    by_application = run("revenue-by-application", admin)["totals"]["net"]
    by_registration = run("revenue-by-registration", admin)["totals"]["net"]
    by_summary = run("revenue-summary", admin)["totals"]["net"]
    licence_fees = run("licence-fee-revenue", admin)["totals"]["net"]

    assert by_application == expected
    assert by_summary == expected
    # the report by registration leaves out the money of no registration
    assert Decimal(by_registration) <= Decimal(expected)
    assert Decimal(by_registration) > Decimal("0")
    # the licence fee report counts only the licence money, so it is the part of the whole
    assert Decimal(licence_fees) <= Decimal(expected)

    trend = selectors.trends(admin, "revenue", period)
    assert sum(Decimal(p["value"]) for p in trend["points"]) == Decimal(expected)


def test_the_report_by_registration_leaves_out_the_money_of_no_registration(full, admin):
    """The registration-less money (the manufacturer's licence fee) is in the summary and the
    trend but not in the report *by registration* — and the two differ by exactly that money."""
    from apps.finance.models import Invoice, Payment

    registration_less = Invoice.objects.filter(
        registration__isnull=True, application__isnull=True
    ).values_list("pk", flat=True)
    expected_missing = sum(
        Decimal(p.amount)
        for p in Payment.objects.filter(invoice_id__in=registration_less, status="SUCCESS")
    )
    summary = Decimal(run("revenue-summary", admin)["totals"]["net"])
    by_registration = Decimal(run("revenue-by-registration", admin)["totals"]["net"])
    assert expected_missing > 0
    assert summary - by_registration == expected_missing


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
    """An empty report cannot be exported — the file would be a header and nothing else.

    The export is **empty** because of a filter that narrows the report away (the driving
    licences report has rows, but not for a module it does not belong to)."""
    from apps.core.exceptions import BusinessRuleError

    export = ReportExport.objects.create(
        report_key="driving-licences",
        filters={"period": "today", "module": "registration"},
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


def test_the_fees_of_an_application_belong_to_the_registration_it_produced(full, admin):
    """B-127: a registration's own fees are paid on its application's invoices, before it has a
    number; the report showed only the money paid afterwards."""
    from apps.finance.models import Invoice, Payment
    from apps.fleet.models import Registration
    from apps.workflow.models import Application

    application = Application.objects.create(
        application_no="APP-B127", type="NEW", state="REGISTERED", op_zone=full.b,
        applicant_person=full.o1,
    )  # fmt: skip
    Registration.objects.filter(pk=full.r4.pk).update(application_id=application.pk)
    before = Decimal(run("revenue-by-registration", admin)["totals"]["net"])
    paid = Payment.objects.filter(status="SUCCESS", invoice__registration=full.r6).first()
    assert paid is not None
    Invoice.objects.filter(pk=paid.invoice_id).update(registration=None, application=application)
    out = run("revenue-by-registration", admin)
    assert Decimal(out["totals"]["net"]) == before  # the same money, now r4's
    assert full.r4.registration_no in {row["registration_no"] for row in out["rows"]}


def test_a_reader_of_reports_without_the_case_page_sees_the_fines(full, person):
    """B-128: the report opened for them and said that there were no cases."""
    out = run("fines", person("auditor", scope="ALL"))
    assert out["totals"]["filed"] == 1


def test_the_pdf_of_a_wide_report_is_on_a_lying_page():
    """B-130: twelve columns ran off the right edge of an upright page."""
    import io

    from pypdf import PdfReader

    from apps.reports import services

    def page(count):
        columns = tuple(f"c{i}" for i in range(count))
        data = services._build_pdf(
            "শিরোনাম", "Title", [(c, c) for c in columns], columns, [dict.fromkeys(columns, "x")]
        )
        return PdfReader(io.BytesIO(data)).pages[0].mediabox

    assert page(4).height > page(4).width
    assert page(12).width > page(12).height


@pytest.mark.parametrize(
    "key",
    [
        "registrations-by-zone-ward",
        "fitness-inspections",
        "garages-and-charging-points",
        "driving-licences",
        "fines",
    ],
)
def test_a_report_viewer_reads_the_rows_an_administrator_reads(full, admin, person, key):
    """B-128: the report opened, and said "no rows", for a caller with ``report.operations`` but
    without the page the rows come from. A zone's officer still gets only that zone's rows."""
    viewer = person("report_viewer", scope="ALL")
    spec = catalogue.get_report(key)
    assert spec is not None and spec.may_run(viewer)
    assert len(run(key, viewer)["rows"]) == len(run(key, admin)["rows"])


def test_a_zone_limited_reader_gets_only_the_zone(full, admin, person):
    mine = run("registrations-by-zone-ward", person("report_viewer", zone=full.a))["rows"]
    assert mine and {row["zone"] for row in mine} == {full.a.code}


def test_the_manufacturer_reports_are_not_offered_to_the_police(full, person):
    """Only the DSCC and the manufacturers get rows (ADR-X49), so the police's list left them
    three reports that were always empty."""
    keys = {e["key"] for e in catalogue.catalogue(person("police_inspector"))}
    assert "fines" in keys
    assert not keys & {"manufacturer-licences-and-quota", "chassis-registrations", "tag-chips"}
