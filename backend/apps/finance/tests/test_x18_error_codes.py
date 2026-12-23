# ruff: noqa: F811
"""G-018: every refusal of the finance services has a test that fails if the check is removed."""

import uuid
from datetime import date
from types import SimpleNamespace

import pytest

from apps.core.tests.refusals import refused
from apps.finance import invoices, payees, payments, reconciliation, refunds, tax_services
from apps.finance.tests.test_finance_ops import ops, paid  # noqa: F401  (fixtures and helpers)
from apps.finance.tests.test_payments import _env, actor, start  # noqa: F401

pytestmark = pytest.mark.django_db


def test_a_statement_needs_a_known_channel():
    refused(
        "CHANNEL_UNKNOWN",
        reconciliation.import_statement,
        actor=None,
        channel="NOPE",
        statement_date=date(2026, 12, 1),
        content=b"",
    )


def test_a_payee_must_exist_and_an_invoice_must_have_fees():
    refused("PAYEE_NOT_FOUND", payees.get, "NOPE")
    refused("INVOICE_EMPTY", payees.of_fee_types, [])


def test_an_unknown_tax_version_cannot_be_deleted():
    refused(
        "TAX_VERSION_NOT_FOUND",
        tax_services.delete_future_setting,
        actor=None,
        setting=SimpleNamespace(pk=uuid.uuid4()),
        reason="mistake",
    )


def test_a_paid_invoice_cannot_be_cancelled(ops, actor):
    invoice, _ = paid(actor)
    refused(
        "INVOICE_CANCEL_NOT_ALLOWED",
        invoices.cancel_invoice,
        actor=ops.admin,
        invoice=invoice,
        reason="x",
    )


def test_an_idempotency_key_belongs_to_one_invoice(actor):
    _, payment = paid(actor)
    payment.idempotency_key = "g018-key"
    payment.save(update_fields=["idempotency_key"])
    refused("IDEMPOTENCY_KEY_REUSED", payments._replay, "g018-key", uuid.uuid4())


def test_a_refund_payout_names_its_method_and_reference(ops, actor):
    _, payment = paid(actor)
    asked = refunds.request_refund(actor=ops.asker, payment_id=payment.pk, amount=None, reason="r")
    refunds.decide(actor=ops.admin, refund_id=asked.pk, approve=True)
    for method, reference in (("NOPE", "R-1"), ("CASH", "  ")):
        refused(
            "REFUND_METHOD_REQUIRED",
            refunds.record_payout,
            actor=ops.payer,
            refund_id=asked.pk,
            method=method,
            reference=reference,
        )
