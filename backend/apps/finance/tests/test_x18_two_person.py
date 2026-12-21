# ruff: noqa: F811
"""X18 W04: the two-person money rules. Whoever asks for a refund cannot decide it, and whoever
decided it (or asked) cannot pay it out while ``REFUND_REQUIRES_TWO_PEOPLE`` is on (the default)."""

import pytest

from apps.core.exceptions import BusinessRuleError
from apps.finance import refunds
from apps.finance.tests.test_finance_ops import ops, paid  # noqa: F401
from apps.finance.tests.test_payees_channels import F, make  # noqa: F401
from apps.finance.tests.test_payments import _env, actor, api, staff  # noqa: F401

pytestmark = pytest.mark.django_db


def _asked(ops, actor):
    _, payment = paid(actor)
    return refunds.request_refund(actor=ops.admin, payment_id=payment.pk, amount=None, reason="r")


def test_the_person_who_asked_for_a_refund_cannot_decide_it(ops, actor):
    asked = _asked(ops, actor)  # the administrator asks, so the administrator may not decide
    with pytest.raises(BusinessRuleError) as e:
        refunds.decide(actor=ops.admin, refund_id=asked.pk, approve=True)
    assert e.value.code == "REFUND_SAME_PERSON"
    asked.refresh_from_db()
    assert asked.status == "REQUESTED"


def test_the_person_who_decided_a_refund_cannot_pay_it_out(ops, actor):
    _, payment = paid(actor)
    asked = refunds.request_refund(actor=ops.asker, payment_id=payment.pk, amount=None, reason="r")
    refunds.decide(actor=ops.admin, refund_id=asked.pk, approve=True)
    for who in (ops.admin, ops.asker):  # the decider and the asker
        with pytest.raises(BusinessRuleError) as e:
            refunds.record_payout(
                actor=who, refund_id=asked.pk, method="BANK_TRANSFER", reference="BT"
            )
        assert e.value.code == "REFUND_SAME_PERSON"
    paid_out = refunds.record_payout(
        actor=ops.payer, refund_id=asked.pk, method="BANK_TRANSFER", reference="BT"
    )
    assert paid_out.status == "PAID_OUT"
