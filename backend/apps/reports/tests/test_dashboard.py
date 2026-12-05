# ruff: noqa: F811
"""P5.2 backend: the activity feed, the pipeline, the zone page and the revenue gate."""

import pytest

from apps.fleet.models import VehicleGarage, open_period
from apps.fleet.tests.factories import make_garage, make_ward
from apps.reports import dashboard, selectors
from apps.reports.tests.conftest import _seeds, fleet, full  # noqa: F401
from apps.reports.tests.test_reports import admin, api, f  # noqa: F401
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/reports/"


def test_the_feed_shows_alerts_and_payments_to_a_user_who_may_see_everything(full, admin):
    rows = dashboard.activity(admin, f())["results"]
    titles = {r["title_en"] for r in rows}
    assert any(t.startswith("Out-of-zone scan: ") for t in titles)
    # the fleet's four payments: the fitness fee, the renewal, the fine and the manufacturer's
    # licence fee
    assert sum(t.startswith("Payment: INV-") for t in titles) == 4
    assert all(r["severity"] in ("alert", "info") and r["title_bn"] for r in rows)
    assert not any("scanned" in t.lower() and "OK" in t for t in titles)  # an OK scan is no news


def test_the_feed_is_limited_to_the_users_zones_and_hides_payments_without_revenue_access(
    full, person
):
    officer = person("cro")  # zone A; no page.revenue (the officer has it since X2.3)
    titles = {r["title_en"] for r in dashboard.activity(officer, f())["results"]}
    assert not any(t.startswith("Out-of-zone scan") for t in titles)  # the scanned vehicle is in B
    assert not any(t.startswith("Payment:") for t in titles)
    other = person("officer", zone=full.b)
    assert any(
        r["title_en"].startswith("Out-of-zone scan")
        for r in dashboard.activity(other, f())["results"]
    )


def test_the_police_organisation_sees_only_the_treasurys_payments_in_the_feed(
    full, admin, monkeypatch
):
    """W3.1/F5: of the four payments in this world the fitness one and the fine are the
    treasury's and the renewal and the manufacturer's licence fee are DSCC's, so a Police user
    sees two."""

    def payments():
        rows = dashboard.activity(admin, f())["results"]
        return [r["title_en"] for r in rows if r["title_en"].startswith("Payment:")]

    assert len(payments()) == 4
    monkeypatch.setattr("apps.finance.selectors.organisation_kind_of", lambda user: "POLICE")
    assert len(payments()) == 2
    rows = dashboard.activity(admin, f())["results"]
    assert any(r["title_en"].startswith("Out-of-zone scan") for r in rows)  # the rest is unchanged


def test_the_feed_pages_by_cursor_and_filters_by_zone(full, admin):
    first = dashboard.activity(admin, f(), limit=1)
    assert len(first["results"]) == 1 and first["next"] is not None
    second = dashboard.activity(admin, f(), before=first["next"], limit=1)
    assert second["results"][0]["id"] < first["results"][0]["id"]
    only_a = dashboard.activity(admin, f(op_zone=str(full.a.pk)))["results"]
    assert not any(r["title_en"].startswith("Out-of-zone") for r in only_a)  # that scan is zone B's


def test_the_feed_endpoint(full, admin):
    r = api(admin).get(R + "activity/", {"limit": 2}).json()
    assert len(r["results"]) == 2 and {
        "id",
        "at",
        "severity",
        "title_bn",
        "title_en",
        "link",
    } <= set(r["results"][0])
    assert api(admin).get(R + "activity/", {"before": "x"}).status_code == 400


def test_the_pipeline_counts_how_far_applications_got(full, admin):
    Application.objects.filter(application_no="APP-R-4").update(state="READY_FOR_COLLECTION")
    out = dashboard.pipeline(admin, f())
    assert {s["stage"]: s["count"] for s in out["stages"]} == {
        "submitted": 5, "documents_verified": 0, "inspected": 0, "countersigned": 0, "issued": 1,
    }  # fmt: skip
    assert api(admin).get(R + "pipeline/").json()["stages"][0] == {"stage": "submitted", "count": 5}


def test_the_zone_page_has_kpis_wards_and_top_garages(full, admin):
    ward = make_ward(70, full.a)
    garage = make_garage(ward, status="APPROVED")
    for reg in (full.r1, full.r2):
        VehicleGarage.objects.create(
            vehicle=reg.vehicle, garage=garage, period=open_period(), is_primary=True
        )
    page = api(admin).get(f"{R}zone/{full.a.code}/").json()
    assert page["zone"]["code"] == full.a.code and page["kpis"]["registered"] == 3
    w = next(x for x in page["wards"] if x["number"] == 70)
    assert (w["registered"], w["eligible"], w["garages"]) == (2, 1, 1)
    assert page["top_garages"][0]["vehicles"] == 2 and page["top_garages"][0]["ward_number"] == 70
    assert api(admin).get(f"{R}zone/NOPE/").status_code == 404


def test_the_zone_page_is_scoped_and_needs_its_permission(full, person, django_user_model):
    mine, theirs = person("officer"), person("officer", zone=full.b)
    assert api(mine).get(f"{R}zone/{full.a.code}/").status_code == 200
    assert api(theirs).get(f"{R}zone/{full.a.code}/").status_code == 404
    nobody = django_user_model.objects.create_user(
        "z@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert api(nobody).get(f"{R}zone/{full.a.code}/").status_code == 403


def test_revenue_is_hidden_from_users_without_revenue_access(full, admin, person):
    officer = person("cro")  # the officer role holds page.revenue since X2.3 (ADR-X26)
    k = selectors.kpis(officer, f())
    assert k["revenue"] is None and k["registered"] == 3
    q11 = selectors.answer_questions(officer, f())["answers"]["Q11"]
    assert q11["value"] is None and q11["detail"] == {"hidden": True}
    assert api(officer).get(R + "trends/", {"metric": "revenue"}).status_code == 403
    assert api(officer).get(R + "trends/", {"metric": "scans"}).status_code == 200
    assert selectors.kpis(admin, f())["revenue"]["total"] == "64250.00"
    assert api(admin).get(R + "trends/", {"metric": "revenue"}).status_code == 200


def test_events_about_things_that_no_longer_exist_are_not_shown(full, admin):
    from apps.core import events

    events.emit("invoice.paid", payload={"invoice_id": "00000000-0000-0000-0000-000000000000"})
    events.emit(
        "registration.issued", payload={"registration_id": "00000000-0000-0000-0000-000000000000"}
    )
    titles = [r["title_en"] for r in dashboard.activity(admin, f())["results"]]
    assert all(t.strip() and not t.endswith(": ") for t in titles)
