# ruff: noqa: F811
"""X1.4: VAT of refunds. Part refunds that add up to the whole invoice give back exactly its VAT
(no paisa lost to rounding), and the Mushak VAT summary subtracts the VAT of refunds paid out."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db.models import Sum
from django.utils import timezone

from apps.finance import mushak, refunds
from apps.finance.models import Refund
from apps.finance.tests.test_finance_ops import ops, paid  # noqa: F401
from apps.finance.tests.test_payees_channels import F, make  # noqa: F401
from apps.finance.tests.test_payments import _env, actor, api, staff  # noqa: F401

pytestmark = pytest.mark.django_db
D = Decimal


def pay_out(ops, payment, amount=None):
    r = refunds.request_refund(actor=ops.asker, payment_id=payment.pk, amount=amount, reason="r")
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    return refunds.record_payout(
        actor=ops.payer, refund_id=r.pk, method="BANK_TRANSFER", reference="BT"
    )


def summary(ops, **kw):
    return mushak.vat_summary(ops.admin, date_from=kw.get("start"), date_to=kw.get("end"))


@pytest.fixture
def viewer(django_user_model, grant):
    return staff(django_user_model, grant, "finance.mushak_view")


def test_part_refunds_of_the_whole_invoice_give_back_exactly_its_vat(ops, actor):
    invoice, payment = paid(actor)  # 8000 + 1200 VAT = 9200
    for amount in ("3000.01", "3000.01"):
        pay_out(ops, payment, D(amount))
    last = pay_out(ops, payment)  # what is left
    totals = Refund.objects.filter(invoice=invoice).aggregate(
        amount=Sum("amount"), vat=Sum("vat_amount"), base=Sum("base_amount")
    )
    assert totals == {"amount": D("9200.00"), "vat": D("1200.00"), "base": D("8000.00")}
    assert last.amount == last.base_amount + last.vat_amount + last.tax_amount


def test_the_vat_summary_subtracts_the_vat_of_refunds_paid_out(ops, actor, viewer):
    _, payment = paid(actor)
    asked = refunds.request_refund(
        actor=ops.asker, payment_id=payment.pk, amount=D("4600"), reason="r"
    )
    before = mushak.vat_summary(viewer, date_from=None, date_to=None)
    assert before["refund_vat"] == "0.00"  # asked is not given back
    refunds.decide(actor=ops.admin, refund_id=asked.pk, approve=True)
    refunds.record_payout(
        actor=ops.payer, refund_id=asked.pk, method="BANK_TRANSFER", reference="BT"
    )
    after = mushak.vat_summary(viewer, date_from=None, date_to=None)
    assert (after["vat"], after["refund_vat"], after["net_vat"]) == ("1200.00", "600.00", "600.00")
    # a period that ends before the payout does not carry the refund
    yesterday = timezone.localdate() - timedelta(days=1)
    earlier = mushak.vat_summary(viewer, date_from=None, date_to=yesterday)
    assert earlier["refund_vat"] == "0.00"
    today = timezone.localdate()
    assert mushak.vat_summary(viewer, date_from=today, date_to=today)["refund_vat"] == "600.00"
    response = api(viewer).get(F + "vat-summary/")
    assert response.status_code == 200 and response.json()["refund_vat"] == "600.00"


def test_a_user_without_the_mushak_permission_sees_no_refund_vat(ops, actor, django_user_model,
                                                                 grant):  # fmt: skip
    _, payment = paid(actor)
    pay_out(ops, payment)
    nobody = staff(django_user_model, grant, "page.revenue")
    assert mushak.vat_summary(nobody, date_from=None, date_to=None)["refund_vat"] == "0.00"
