# ruff: noqa: F811  (fixtures imported from the enforcement and finance tests)
"""M3.3: ``/citizen/my-payments/`` — the app's dues, payments and fines are the web's, and a payment
started in the app ends on a page that needs no sign-in."""

from decimal import Decimal

import pytest

from apps.enforcement.enums import SubjectType
from apps.enforcement.tests.test_x41 import (  # noqa: F401  (fixtures)
    MINE_URL,
    api,
    case_officer,
    citizen,
    clerk,
    division,
    driver,
    fees,
    file,
    issued,
    masters,
    object_store,
    person,
    seeds,
    through_checkout,
    world,
)
from apps.finance.models import Payment

pytestmark = pytest.mark.django_db
MY = "/api/v1/citizen/my-payments/"


@pytest.fixture
def fine(issued, case_officer, division, citizen, settings, monkeypatch):
    settings.PAYMENT_MODE = "mock"
    settings.PUBLIC_BASE_URL = "http://testserver"
    monkeypatch.setattr("django.db.transaction.on_commit", lambda fn, *a, **k: fn())
    [case] = file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    return case, api(citizen(issued["owner"]))


def test_the_lists_are_the_webs(fine):
    case, c = fine
    body = c.get(MY).json()
    web = c.get("/api/v1/citizen/dues/").json()
    assert body["total_due"] == web["summary"]["open_total"]
    assert [(b["id"], b["amount"]) for b in body["due"]] == [
        (i["id"], i["balance"]) for i in web["items"]
    ]
    bill = next(b for b in body["due"] if b["reference"] == case.case_no)
    assert bill["title_bn"] == "জরিমানা" and bill["can_pay"] is True
    [row] = body["fines"]
    [web_case] = c.get(MINE_URL).json()
    assert (row["case_no"], row["offence_bn"], row["amount"]) == (
        web_case["case_no"], web_case["offence_bn"], web_case["fine_amount"],
    )  # fmt: skip
    assert row["bill"]["id"] == web_case["invoice"]["id"] and row["status_bn"] == "দায়ের করা"


def test_the_pay_screen_adds_up_and_offers_what_the_web_offers(fine):
    case, c = fine
    body = c.get(f"{MY}bills/{case.fine_invoice_id}/").json()
    assert sum(Decimal(line["amount"]) for line in body["lines"]) == Decimal(body["amount"])
    web = c.get("/api/v1/citizen/pay/channels/").json()["channels"]
    assert [(b["code"], b["online"]) for b in body["channels"]] == [
        (b["code"], b["mode"] == "CHECKOUT") for b in web
    ]
    counter = next(b for b in body["channels"] if b["code"] == "COUNTER")
    assert body["invoice_no"] in counter["how_bn"] and body["payee_bn"] in counter["how_bn"]
    assert "পরীক্ষামূলক" in body["note_bn"]


def test_paying_from_the_app_ends_on_the_open_page_and_settles_the_fine(fine):
    case, c = fine
    started = c.post(
        f"/api/v1/citizen/invoices/{case.fine_invoice_id}/pay/",
        {"channel": "BKASH", "from_app": True},
        format="json",
    )
    assert started.status_code == 201 and started.json()["redirect_url"]
    no = started.json()["payment_no"]
    payment = Payment.objects.get(payment_no=no)
    assert payment.return_url.endswith("/api/v1/public/app/paid/")
    waiting = c.get(f"{MY}{no}/").json()
    assert waiting["is_open"] is True and waiting["is_paid"] is False
    through_checkout(payment)
    done = c.get(f"{MY}{no}/").json()
    assert done["is_paid"] is True and done["is_open"] is False and done["has_receipt"] is True
    assert done["outcome_bn"] == "পরিশোধ পাওয়া গেছে" and done["channel_en"] == "bKash"
    body = c.get(MY).json()
    assert body["due"] == [] and body["paid"][0]["payment_no"] == no
    [row] = body["fines"]
    assert (row["status_en"], row["payment_no"]) == ("Settled", no)
    assert row["bill"]["can_pay"] is False
    paid = c.get(f"{MY}bills/{case.fine_invoice_id}/").json()
    assert paid["channels"] == [] and paid["bank_slip"] == ""
    pdf = c.get(f"{MY}{no}/receipt/")
    assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf"
    assert pdf["Cache-Control"] == "private, no-store" and pdf.content
    assert c.get(f"{MY}bills/{case.fine_invoice_id}/pdf/").content


def test_the_open_page_tells_nothing(client):
    page = client.get("/api/v1/public/app/paid/?payment=PAY-1")
    assert page.status_code == 200 and "PAY-1" not in page.content.decode()


def test_somebody_elses_bill_payment_and_file_are_not_found(fine, citizen, driver):
    case, c = fine
    no = c.post(
        f"/api/v1/citizen/invoices/{case.fine_invoice_id}/pay/", {"channel": "BKASH"}, format="json"
    ).json()["payment_no"]
    c.get(f"{MY}bills/{case.fine_invoice_id}/pdf/")
    case.fine_invoice.refresh_from_db()
    own_file = f"/api/v1/citizen/my-files/{case.fine_invoice.pdf_id}/"
    assert c.get(own_file)["Content-Type"] == "application/pdf"
    stranger = api(citizen(driver))
    assert stranger.get(MY).json() == {"total_due": "0.00", "due": [], "paid": [], "fines": []}
    for url in (
        f"{MY}bills/{case.fine_invoice_id}/",
        f"{MY}bills/{case.fine_invoice_id}/pdf/",
        f"{MY}{no}/",
        f"{MY}{no}/receipt/",
        own_file,
    ):
        assert stranger.get(url).status_code == 404, url
