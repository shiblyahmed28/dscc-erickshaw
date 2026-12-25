# ruff: noqa: F811
"""Audit X1: a citizen can never record their own fee as paid. A ``fee_receipt_no`` is the
counter operator's paper receipt; the portal must ignore it and the finance layer refuse it."""

import pytest
from rest_framework.test import APIClient

from apps.core import pii
from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.finance import invoices
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Invoice, Payment
from apps.workflow.models import Application, ApplicationDocument
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_limits import owner_of
from apps.workflow.tests.test_w81 import fees, issued  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def owner_user(issued, django_user_model):
    return django_user_model.objects.create_user(
        "selfpay@example.com", None, user_type="CITIZEN", person=issued["reg"].owner_person
    )


def my_upload(user):
    n = File.objects.count() + 1
    return File.objects.create(
        bucket="b", object_key=f"selfpay/{n}.pdf", original_name="c.pdf",
        mime_type="application/pdf", size_bytes=1, sha256="3" * 64,
        purpose=FilePurpose.APPLICATION_DOC, uploaded_by=user,
    )  # fmt: skip


@pytest.mark.parametrize("kind", ["TRANSFER", "DUPLICATE_PLATE"])
def test_a_citizen_receipt_number_pays_nothing(issued, owner_user, kind):
    from django.core.management import call_command

    call_command("seed_fees", verbosity=0)
    from apps.finance import fees as fee_lookup
    from apps.finance.models import FeeType

    FeeType.objects.filter(code="DUP_PLATE").update(is_active=True, amount=200)
    fee_lookup.bump_version()
    body = {"type": kind, "fee_receipt_no": "FAKE-1"}
    if kind == "TRANSFER":
        buyer = owner_of(issued["world"], "selfpay")
        body["new_owner_nid"] = "1234567890"
        body["consent_file_id"] = str(my_upload(owner_user).pk)
        buyer.nid_hash = pii.nid_hash("1234567890")
        buyer.save(update_fields=["nid_hash"])
    else:
        body["reason"] = "LOST"
        body["gd_number"] = "GD-1"
    client = APIClient()
    client.force_authenticate(owner_user)
    vehicle = issued["reg"].vehicle_id
    res = client.post(f"/api/v1/citizen/vehicles/{vehicle}/requests/", body, format="json")
    assert res.status_code == 201, res.content
    app = Application.objects.get(pk=res.json()["id"])
    bill = Invoice.objects.get(application=app)
    assert bill.status == InvoiceStatus.UNPAID and bill.paid_total == 0
    assert not Payment.objects.filter(invoice=bill).exists()
    assert not ApplicationDocument.objects.filter(application=app, reference="FAKE-1").exists()
    # the transfer belongs to the buyer and is not in the seller's list, so the seller's vehicle
    # says that it was sent (by-hand walk of W17), without a word about the buyer
    shown = client.get("/api/v1/citizen/vehicles/").json()[0]["registration"]
    if kind == "TRANSFER":
        assert set(shown["transfer_request"]) == {"application_no", "submitted_at"}
        assert shown["transfer_request"]["application_no"] == app.application_no
        Application.objects.filter(pk=app.pk).update(state="WITHDRAWN")
        after = client.get("/api/v1/citizen/vehicles/").json()[0]["registration"]
        assert after["transfer_request"] is None
    else:
        assert shown["transfer_request"] is None


def test_the_finance_layer_refuses_a_citizen_actor(issued, owner_user):
    from django.core.management import call_command

    call_command("seed_fees", verbosity=0)
    bill = invoices.create_invoice(
        actor=issued["world"].actor,
        kind="MANUAL",
        lines=[("FORM", 1)],
        payer_person=issued["reg"].owner_person,
    )
    with pytest.raises(BusinessRuleError) as e:
        invoices.record_counter_payment(actor=owner_user, invoice=bill, receipt_no="FAKE-2")
    assert e.value.code == "PAYEE_OPERATOR_REQUIRED"
    bill.refresh_from_db()
    assert bill.status == InvoiceStatus.UNPAID
