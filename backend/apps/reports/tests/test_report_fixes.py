# ruff: noqa: F811
"""Regressions of the W11.1 check (2026-11-30): column order in the PDF, rows counted once,
filters refused instead of ignored, all dates by default, export lifecycle, organisation scope."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.template.loader import render_to_string
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.notify import catalogue
from apps.reports import datasets, revenue, services, tasks
from apps.reports.enums import ExportStatus
from apps.reports.models import ReportDefinition, ReportExport
from apps.reports.tests.conftest import fleet  # noqa: F401
from apps.reports.tests.test_builder import (  # noqa: F401  (fixtures and helpers)
    R,
    actor,
    api,
    division,
    f,
    object_store,
    police_officer,
    seeds,
)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db


def saved(user, dataset, columns, **kwargs):
    return ReportDefinition.objects.create(
        name_bn="প্রতিবেদন",
        name_en="Report",
        dataset=dataset,
        columns=columns,
        filters=kwargs.get("filters", {}),
        period=kwargs.get("period", {}),
        created_by=user,
        organisation=user.organisation,
    )


def run(user, dataset, columns, **kwargs):
    definition = {"dataset": dataset, "columns": columns, **kwargs}
    return datasets.run_definition(definition, user)


# ------------------------------------------------------------------ the PDF


def test_pdf_headings_follow_the_saved_column_order(actor, monkeypatch):
    seen = {}

    def capture(template, context):
        seen.update(context)
        seen["html"] = render_to_string(template, context)
        return seen["html"]

    monkeypatch.setattr(services, "render_to_string", capture)
    definition = saved(actor, "APPLICATIONS", ["state", "application_no"])
    # X8.1: the headings are worked out by the caller (a saved definition reads them from the
    # dataset's registry, a pre-built report from its own columns) and handed to the builder —
    # in the **saved column order**, which is the whole point of this test
    labels = {cid: (bn, en) for cid, bn, en in datasets.column_labels("APPLICATIONS")}
    headings = [labels[cid] for cid in ("state", "application_no")]
    services._build_pdf(
        definition.name_bn,
        definition.name_en,
        headings,
        ("state", "application_no"),
        [{"state": "DRAFT", "application_no": "APP-1"}],
    )
    assert [en for _, en in seen["headings"]] == ["State", "Application no."]
    assert seen["rows"] == [["DRAFT", "APP-1"]]
    assert "প্রস্তুত হয়েছে" in seen["html"]


# ------------------------------------------------------------------ rows and totals


def test_an_owner_with_several_vehicles_is_listed_once_per_zone(actor, fleet):
    rows = run(actor, "OWNERS", ["name_en", "zone", "vehicle_count"])
    keys = [(r["name_en"], r["zone"]) for r in rows]
    assert len(keys) == len(set(keys))


def test_seat_capacity_is_not_totalled():
    assert datasets.totals([{"capacity": 2}, {"capacity": 4}])["sums"] == {}


def test_no_period_means_all_dates(actor, fleet):
    old = timezone.localdate() - timedelta(days=400)
    type(fleet.owed).objects.filter(pk=fleet.owed.pk).update(issue_date=old)
    numbers = [r["invoice_no"] for r in run(actor, "INVOICES_DUES", ["invoice_no"])]
    assert fleet.owed.invoice_no in numbers
    today_only = run(actor, "INVOICES_DUES", ["invoice_no"], period={"period": "today"})
    assert fleet.owed.invoice_no not in [r["invoice_no"] for r in today_only]


def test_vehicle_ward_is_a_number_never_an_id(actor, fleet):
    for row in run(actor, "VEHICLES", ["ward"]):
        assert row["ward"] == "" or isinstance(row["ward"], int)


# ------------------------------------------------------------------ filters


@pytest.mark.parametrize(("dataset", "name"), [("PAYMENTS", "status"), ("OWNERS", "status")])
def test_a_filter_the_dataset_cannot_apply_is_refused(actor, dataset, name):
    with pytest.raises(BusinessRuleError) as err:
        run(actor, dataset, [], filters={name: "PAID"})
    assert err.value.code == "REPORT_FILTER_UNSUPPORTED"
    out = api(actor).post(
        R + "saved/",
        {"name_bn": "ক", "name_en": "a", "dataset": dataset, "filters": {name: "PAID"}},
        format="json",
    )
    assert out.status_code == 400


def test_payments_are_narrowed_by_zone(actor, fleet):
    all_rows = run(actor, "PAYMENTS", ["registration_no"])
    in_a = run(actor, "PAYMENTS", ["registration_no"], filters={"op_zone": str(fleet.a.pk)})
    assert {r["registration_no"] for r in in_a} == {fleet.r1.registration_no}
    assert len(all_rows) > len(in_a)


def test_a_bad_filter_value_is_a_refusal_not_a_server_error(actor):
    definition = saved(actor, "APPLICATIONS", ["application_no"], filters={"op_zone": "zone-9"})
    out = api(actor).post(f"{R}saved/{definition.pk}/run/", {}, format="json")
    assert out.status_code == 422
    assert out.json()["code"] == "REPORT_FILTER_INVALID"


def test_a_long_run_is_cut_and_says_so_while_totals_count_everything(actor, fleet, monkeypatch):
    monkeypatch.setattr(datasets, "RUN_MAX_ROWS", 1)
    definition = saved(actor, "VEHICLES", ["registration_no"])
    body = api(actor).post(f"{R}saved/{definition.pk}/run/", {}, format="json").json()
    assert body["truncated"] is True and len(body["rows"]) == 1
    assert body["totals"]["row_count"] > 1


def test_a_police_user_sees_no_dscc_arrears_on_vehicles(fleet, police_officer):
    assert datasets._visible_arrears(police_officer, [fleet.r4.pk]) == {}


def test_dscc_sees_the_arrears(actor, fleet):
    assert datasets._visible_arrears(actor, [fleet.r4.pk]) == {fleet.r4.pk: Decimal("5750.00")}


def test_revenue_report_is_scoped_by_the_revenue_permission(actor, fleet, monkeypatch):
    used = []
    original = revenue.zone_scope

    def spy(user, code):
        used.append(code)
        return original(user, code)

    monkeypatch.setattr(revenue, "zone_scope", spy)
    revenue.by_payee_channel(actor, f(period="30d"))
    assert set(used) == {"report.revenue"}


def test_paper_forms_report_is_for_dscc_only(police_officer):
    police_officer.is_superuser = False
    assert api(police_officer).get(R + "forms-outside-system/").status_code == 403


# ------------------------------------------------------------------ export lifecycle


def pending(actor, dataset="APPLICATIONS"):
    definition = saved(actor, dataset, ["application_no"])
    export = ReportExport(
        definition=definition,
        format="CSV",
        status=ExportStatus.PENDING,
        expires_at=timezone.now() + services.export_kept_for(),
        created_by=actor,
    )
    export.stamp(actor)
    export.save()
    return export


def test_an_export_with_nothing_in_it_fails_with_a_message_not_an_exception(actor):
    export = pending(actor)
    assert tasks.generate_export_task.apply(args=[str(export.pk), "CSV"]).get() == "failed"
    body = api(actor).get(f"{R}exports/{export.pk}/").json()
    assert (body["status"], body["error"]) == ("FAILED", "EMPTY_EXPORT")
    assert body["error_en"].startswith("There are no rows") and body["error_bn"]


def test_a_technical_error_keeps_no_exception_text(actor, monkeypatch):
    export = pending(actor)

    def boom(*args, **kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(services, "finalize_export", boom)
    with pytest.raises(Exception, match="Retry"):  # a retry is queued: still waiting
        tasks.generate_export_task.apply(args=[str(export.pk), "CSV"]).get()
    export.refresh_from_db()
    assert export.status == ExportStatus.PENDING
    last = tasks.generate_export_task.max_retries
    with pytest.raises(RuntimeError):
        tasks.generate_export_task.apply(args=[str(export.pk), "CSV"], retries=last).get()
    export.refresh_from_db()
    assert (export.status, export.error) == (ExportStatus.FAILED, "REPORT_EXPORT_FAILED")


def test_how_long_an_export_is_kept_is_a_setting(
    actor, fleet, object_store, django_capture_on_commit_callbacks
):
    """X11 I-10: EXPORT_KEPT_HOURS decides, not a number in the code."""
    from apps.core.settings_services import change_setting

    change_setting(actor=actor, key="EXPORT_KEPT_HOURS", value=2)
    definition = saved(actor, "VEHICLES", ["registration_no"])
    with django_capture_on_commit_callbacks(execute=True):
        made = api(actor).post(
            R + "exports/", {"definition_id": str(definition.pk), "format": "CSV"}, format="json"
        )
    export = ReportExport.objects.get(pk=made.json()["id"])
    assert export.status == ExportStatus.READY
    left = export.expires_at - timezone.now()
    assert timedelta(hours=1, minutes=55) < left <= timedelta(hours=2)


def test_a_ready_export_lasts_a_day_is_audited_and_then_expires_and_is_purged(
    actor, fleet, object_store, django_capture_on_commit_callbacks
):
    definition = saved(actor, "VEHICLES", ["registration_no"])
    client = api(actor)
    with django_capture_on_commit_callbacks(execute=True):
        made = client.post(
            R + "exports/", {"definition_id": str(definition.pk), "format": "CSV"}, format="json"
        ).json()
    export = ReportExport.objects.get(pk=made["id"])
    assert export.status == ExportStatus.READY
    assert export.expires_at > timezone.now() + timedelta(hours=23)
    assert client.get(f"{R}exports/{export.pk}/download/").status_code == 200
    assert AuditLog.objects.filter(
        action="EXPORT", entity="reports.export", entity_id=str(export.pk)
    ).exists()
    assert services.purge_expired_exports() == 0
    assert export.file is not None
    key = export.file.object_key

    later = export.expires_at + timedelta(seconds=1)
    ReportExport.objects.filter(pk=export.pk).update(expires_at=timezone.now())
    assert client.get(f"{R}exports/{export.pk}/").json()["status"] == "EXPIRED"
    gone = client.get(f"{R}exports/{export.pk}/download/")
    assert gone.json()["code"] == "REPORT_EXPORT_EXPIRED"
    assert services.purge_expired_exports(later) == 1
    assert key not in object_store
    assert ReportExport.objects.filter(pk=export.pk, file__isnull=True).exists()


def test_the_notification_link_opens_the_officer_portal(actor):
    export = pending(actor)
    context = catalogue.build("export.ready", {"export_id": str(export.pk)})
    assert context is not None
    assert context.officer_path == f"/officer/reports?export={export.pk}"
