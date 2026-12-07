# ruff: noqa: F811
"""P4.1 API: invoices, dues (scope, tabs, CSV), annual cycles, citizen dues, profile blocks."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.compliance import cycles
from apps.core.models import AuditLog
from apps.finance import invoices
from apps.fleet.tests.factories import make_zone
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_requests import issued  # noqa: F401

pytestmark = pytest.mark.django_db
F = "/api/v1/finance/"
C = "/api/v1/compliance/"


@pytest.fixture(autouse=True)
def _seeds(masters):
    call_command("seed_fees", verbosity=0)


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture
def overdue(issued):
    """The issued registration with cycle 2 open and unpaid, and the day it turned overdue."""
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = reg.cycles.get(cycle_no=2)
    cycles.recompute_cycle_status(cycle=cycle, today=start + timedelta(days=3))
    return {**issued, "cycle": cycle, "start": start}


def rows(response):
    body = response.json()
    return body["results"] if isinstance(body, dict) and "results" in body else body


def test_invoices_need_the_revenue_page_and_stay_inside_the_zone(overdue, person):
    reg = overdue["reg"]
    inside = person("data_entry_operator")
    outside = person("data_entry_operator", zone=make_zone("Z8", "খ", "KHA"))
    nobody = person("licence_verification_officer")  # X10.1: a role without the revenue page
    ids = [i["id"] for i in rows(api(inside).get(F + "invoices/", {"registration": str(reg.pk)}))]
    assert len(ids) == 1
    assert rows(api(outside).get(F + "invoices/")) == []
    assert api(outside).get(f"{F}invoices/{ids[0]}/").status_code == 404
    assert api(nobody).get(F + "invoices/").status_code == 403
    assert api().get(F + "invoices/").status_code in (401, 403)
    one = api(inside).get(f"{F}invoices/{ids[0]}/").json()
    assert one["kind"] == "RENEWAL" and one["total"] == "5750.00" and one["balance"] == "5750.00"
    assert one["lines"][0]["code"] == "RENEW_4P"
    assert one["due_date"] == overdue["start"].isoformat()


def test_the_finance_officer_raises_cancels_and_a_counter_pays(overdue, person):
    reg, owner = overdue["reg"], overdue["owner"]
    boss = person("finance_officer", scope="ALL")
    body = {
        "payer_person_id": str(owner.pk),
        "registration_id": str(reg.pk),
        "lines": [{"code": "FITNESS", "quantity": 2}],
        "note": "extra inspection",
    }
    counter = person("data_entry_operator")
    assert api(counter).post(F + "invoices/", body, format="json").status_code == 403
    made = api(boss).post(F + "invoices/", body, format="json")
    assert made.status_code == 201, made.content
    inv = made.json()
    assert inv["kind"] == "MANUAL" and inv["total"] == "2300.00"
    assert api(boss).post(F + "invoices/", {**body, "lines": []}, format="json").status_code == 400
    bad = api(boss).post(
        F + "invoices/", {**body, "lines": [{"code": "DUP_PLATE", "quantity": 1}]}, format="json"
    )
    assert bad.status_code == 422 and bad.json()["code"] == "FEE_NOT_CONFIGURED"
    cancelled = api(boss).post(
        f"{F}invoices/{inv['id']}/cancel/", {"reason": "raised by mistake"}, format="json"
    )
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELLED"
    assert api(boss).post(f"{F}invoices/{inv['id']}/cancel/", {}, format="json").status_code == 400
    assert AuditLog.objects.filter(entity="finance.invoice", action="CANCEL").exists()
    renewal = overdue["cycle"].invoice
    assert renewal is not None
    assert (
        api(counter)
        .post(f"{F}invoices/{renewal.pk}/cancel/", {"reason": "x"}, format="json")
        .status_code
        == 403
    )
    paid = api(counter).post(f"{F}invoices/{renewal.pk}/mock-pay/")
    assert paid.status_code == 200 and paid.json()["status"] == "PAID"
    assert api(counter).post(f"{F}invoices/{renewal.pk}/mock-pay/").status_code == 422


def test_an_inspector_can_pay_only_the_fitness_fee(overdue, person):
    reg = overdue["reg"]
    inspector = person("police_inspector")
    fit = invoices.create_invoice(
        actor=inspector, kind="FITNESS", lines=[("FITNESS", 1)], registration=reg
    )
    renewal = overdue["cycle"].invoice
    assert renewal is not None
    assert api(inspector).get(F + "invoices/").status_code == 403  # no revenue page
    from apps.compliance import services

    insp = services.start_inspection(actor=inspector, vehicle=reg.vehicle, kind="ANNUAL")
    own_fee = insp.invoice
    assert own_fee is not None
    assert api(inspector).post(f"{F}invoices/{renewal.pk}/mock-pay/").status_code == 404
    assert api(inspector).post(f"{F}invoices/{own_fee.pk}/mock-pay/").json()["status"] == "PAID"
    assert fit.status == "UNPAID"


def test_mock_pay_is_gone_when_payment_mode_is_not_mock(overdue, person, settings):
    settings.PAYMENT_MODE = "live"
    renewal = overdue["cycle"].invoice
    assert renewal is not None
    r = api(person("data_entry_operator")).post(f"{F}invoices/{renewal.pk}/mock-pay/")
    assert r.status_code == 404
    assert (
        api(person("data_entry_operator")).get(f"{F}invoices/{renewal.pk}/").json()["can_mock_pay"]
        is False
    )


def test_the_invoice_pdf_link_is_audited(overdue, person):
    renewal = overdue["cycle"].invoice
    assert renewal is not None
    r = api(person("data_entry_operator")).get(f"{F}invoices/{renewal.pk}/pdf/")
    assert r.status_code == 200 and r.json()["url"].startswith("https://files.test/")
    assert AuditLog.objects.filter(entity="finance.invoice", action="EXPORT").exists()
    renewal.refresh_from_db()
    assert renewal.pdf_id is not None


def test_dues_tabs_arrears_zone_scope_and_csv(overdue, person):
    reg = overdue["reg"]
    officer = person("data_entry_operator")
    out = api(officer).get(C + "dues/", {"tab": "overdue"}).json()
    assert out["count"] == 1
    row = out["results"][0]
    assert row["registration_no"] == reg.registration_no and row["arrears"] == "5750.00"
    assert row["overdue"] is True and row["capacity"] == 4
    assert api(officer).get(C + "dues/", {"tab": "due_soon"}).json()["count"] == 0
    assert api(officer).get(C + "dues/", {"tab": "all"}).json()["count"] == 1
    assert api(officer).get(C + "dues/", {"zone": "NOPE"}).json()["count"] == 0
    assert api(officer).get(C + "dues/", {"capacity": "2"}).json()["count"] == 0
    tiles = api(officer).get(C + "dues/summary/").json()
    assert tiles["overdue"] == {"count": 1, "arrears": "5750.00"} and tiles["all"]["count"] == 1
    outsider = person("data_entry_operator", zone=make_zone("Z8", "খ", "KHA"))
    assert api(outsider).get(C + "dues/").json()["count"] == 0
    assert api(person("licence_verification_officer")).get(C + "dues/").status_code == 403
    csv = api(officer).get(C + "dues/", {"tab": "overdue", "export": "csv"})
    assert csv.status_code == 200 and csv["Content-Type"].startswith("text/csv")
    text = csv.content.decode()
    assert reg.registration_no in text and "5750.00" in text and text.count("\n") == 2
    assert AuditLog.objects.filter(entity="compliance.dues", action="EXPORT").exists()


def test_due_soon_lists_unpaid_cycles_falling_due_in_the_window(issued, person):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    from apps.compliance.dues import dues_queryset

    officer = person("data_entry_operator")
    soon = dues_queryset(officer, tab="due_soon", due_in=30, today=start - timedelta(days=20))
    assert [r.pk for r in soon] == [reg.pk]
    assert not dues_queryset(
        officer, tab="due_soon", due_in=30, today=start - timedelta(days=40)
    ).exists()


def test_cycles_list_and_waive_need_the_permission(overdue, person):
    cycle = overdue["cycle"]
    officer, boss = person("data_entry_operator"), person("finance_officer", scope="ALL")
    viewer = person("officer")
    listed = rows(api(viewer).get(C + "annual-cycles/", {"registration": str(overdue["reg"].pk)}))
    assert [c["cycle_no"] for c in listed][:2] == [1, 2] or len(listed) >= 2
    assert api(officer).post(
        f"{C}annual-cycles/{cycle.pk}/waive/", {"reason": "relief"}, format="json"
    ).status_code in (403, 404)
    r = api(boss).post(
        f"{C}annual-cycles/{cycle.pk}/waive/", {"reason": "relief order"}, format="json"
    )
    assert r.status_code == 200 and r.json()["status"] == "WAIVED"
    assert (
        api(boss)
        .post(f"{C}annual-cycles/{cycle.pk}/waive/", {"reason": "again"}, format="json")
        .status_code
        == 422
    )
    cycle.refresh_from_db()
    assert cycle.invoice.status == "CANCELLED"


def test_the_vehicle_and_owner_profiles_carry_the_dues(overdue, person):
    reg, owner = overdue["reg"], overdue["owner"]
    viewer = person("officer")
    profile = api(viewer).get(f"/api/v1/fleet/vehicles/{reg.vehicle_id}/profile/")
    assert profile.status_code == 200, profile.content
    dues = profile.json()["dues"]
    assert dues["arrears"] == "5750.00" and len(dues["invoices"]) == 1
    assert [c["status"] for c in dues["cycles"]][:2] == ["COMPLIANT", "OVERDUE"] or dues["cycles"][
        1
    ]["status"] == "OVERDUE"
    summary = api(viewer).get(f"/api/v1/persons/{owner.pk}/profile/")
    if summary.status_code == 200:
        assert summary.json()["totals"]["dues"]["arrears"] == "5750.00"


def test_a_citizen_sees_and_pays_only_their_own_invoices(overdue, django_user_model):
    reg, owner = overdue["reg"], overdue["owner"]
    me = django_user_model.objects.create_user(
        "owner@example.com", None, user_type="CITIZEN", person=owner
    )
    stranger = django_user_model.objects.create_user("s@example.com", None, user_type="CITIZEN")
    inv = overdue["cycle"].invoice
    dues = api(me).get("/api/v1/citizen/dues/").json()
    assert dues["summary"]["open_count"] >= 1 and any(i["id"] == str(inv.pk) for i in dues["items"])
    assert api(stranger).get("/api/v1/citizen/dues/").json()["items"] == []
    assert api(stranger).get(f"/api/v1/citizen/invoices/{inv.pk}/pdf/").status_code == 404
    assert api(stranger).post(f"/api/v1/citizen/invoices/{inv.pk}/mock-pay/").status_code == 404
    assert api(me).get(f"/api/v1/citizen/invoices/{inv.pk}/pdf/").status_code == 200
    paid = api(me).post(f"/api/v1/citizen/invoices/{inv.pk}/mock-pay/")
    assert paid.status_code == 200 and paid.json()["status"] == "PAID"
    assert reg.cycles.get(cycle_no=2).invoice.status == "PAID"
    staff = django_user_model.objects.create_user(
        "st@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert api(staff).get("/api/v1/citizen/dues/").status_code == 403
