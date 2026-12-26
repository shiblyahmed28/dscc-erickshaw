# ruff: noqa: F811  (the fixtures are imported from test_clarification)
"""M3.1: ``GET /citizen/home/`` — the mobile app's home screen in one answer."""

import pytest

from apps.finance import invoices
from apps.finance.enums import InvoiceKind
from apps.workflow import simulation
from apps.workflow.models import Application

from .conftest import api
from .test_application import C, citizen, start  # noqa: F401  (fixture)
from .test_clarification import (  # noqa: F401  (fixtures)
    admin_officer,
    chain,
    online,
    reviewer,
    submitted_online,
)

pytestmark = pytest.mark.django_db
HOME = f"{C}home/"


def test_a_new_account_sees_an_empty_home(make_citizen):
    body = api(make_citizen()).get(HOME).json()
    assert body["profile_complete"] is False
    assert body["unread"] == 0 and body["todo"] == [] and body["current"] == []
    assert body["hotline"] == api(None).get("/api/v1/core/city/").json()["hotline"]


def test_a_fee_due_is_one_to_do_item_and_not_a_second_bill(make_citizen, world):
    citizen, app_id = submitted_online(make_citizen, world)
    c = api(citizen)
    body = c.get(HOME).json()
    step = c.get(f"{C}actions/").json()[0]["next_step"]
    (item,) = body["todo"]  # the invoice is asked for by the application already
    for key in ("code", "title_bn", "title_en", "text_bn", "amount", "due_at", "button"):
        assert item[key] == step[key], key
    app = Application.objects.get(pk=app_id)
    assert item["reference"] == app.application_no
    assert (item["service_bn"], item["service_en"]) == ("নতুন নিবন্ধন", "New registration")
    (row,) = body["current"]
    assert row["id"] == app_id and row["target"] == f"/applications/{app_id}"
    assert 1 <= row["step"] <= row["steps"]
    assert body["profile_complete"] is True


def test_an_unpaid_form_is_one_thing_to_do(citizen):
    """B-160: "fill in the form" and "pay" stood side by side; the form opens with the payment."""
    c = api(citizen)
    app_id, _ = start(citizen, buy=False)
    (item,) = c.get(HOME).json()["todo"]
    assert item["code"] == "PAY_BILL"
    assert c.post(f"{C}applications/{app_id}/mock-pay-form-fee/").status_code == 200
    (item,) = c.get(HOME).json()["todo"]
    assert item["code"] == "FILL_FORM"


def test_the_step_number_is_the_trackers(online):
    c = api(online["citizen"])
    body = c.get(HOME).json()
    assert body["todo"] == []  # the office is at work
    steps = [
        s["progress"]
        for s in c.get(f"{C}applications/{online['id']}/tracker/").json()["steps"]
        if s["progress"] != "SKIPPED"
    ]
    (row,) = body["current"]
    assert (row["step"], row["steps"]) == (steps.index("CURRENT") + 1, len(steps))


def test_a_bill_without_an_application_is_on_the_list(online, django_user_model):
    """A fine or a yearly renewal has no application that asks for it."""
    citizen = online["citizen"]
    admin = django_user_model.objects.get(email="dscc.admin@dscc.local")  # made by `online`
    bill = invoices.create_invoice(
        actor=admin, kind=InvoiceKind.MANUAL, lines=[("FITNESS", 1)], payer_person=citizen.person
    )
    (item,) = api(citizen).get(HOME).json()["todo"]
    assert item["code"] == "PAY_BILL" and item["reference"] == bill.invoice_no
    assert item["amount"] == str(bill.total) and item["title_en"] == "Invoice"
    assert item["due_at"] == bill.due_date.isoformat()
    assert item["button"]["target"] == f"/dues/{bill.pk}/pay" and item["button"]["label_bn"]


def test_a_finished_application_leaves_the_current_list(online):
    Application.objects.filter(pk=online["id"]).update(decision="APPROVED", state="COLLECTED")
    assert api(online["citizen"]).get(HOME).json()["current"] == []


def test_paying_changes_the_home(make_citizen, world, django_user_model):
    citizen, app_id = submitted_online(make_citizen, world)
    admin = admin_officer(django_user_model)
    assert simulation.pay(Application.objects.get(pk=app_id), admin)
    (item,) = api(citizen).get(HOME).json()["todo"]
    assert item["code"] == "BOOK_APPOINTMENT" and item["amount"] is None


def test_only_ones_own(online, make_citizen, staff_user):
    stranger = api(make_citizen()).get(HOME).json()
    assert stranger["todo"] == [] and stranger["current"] == []
    assert api(staff_user("page.approvals")).get(HOME).status_code == 403
    assert api(None).get(HOME).status_code == 401
