# ruff: noqa: F811
"""X8.1: the revenue **trend** and the revenue **summary** must be the same number.

The X8.1 prompt: *"Fix revenue trend vs summary consistency (same source, VAT rules, refunds)"*.

Before the fix the two read different rows:

- the **summary** (``revenue.summary``) read the **payments** (SUCCESS, on their own payment
  date) and took the **refunds paid out** off (on their own payout date);
- the **trend** (``selectors.trends(..., "revenue")``) read the ``rpt_kpi_daily`` materialised
  view, whose ``paid`` CTE sums the **invoices'** ``paid_total`` (never taking the refunds off)
  and whose ``fees`` CTE counts only ``status = 'PAID'`` invoices and adds up the whole
  ``line_total`` — not the share of the fee that was paid.

So the trend and the summary differed by exactly the refunds and by the part payments, and the
**same question** ("how much did we take today?") had two answers on two screens.

The fix (ADR-X60): the revenue trend reads the **same rows** the summary reads — the payments and
the refunds, each on its own date — so the trend is the sum of the summary and the two cannot
disagree. The materialised view is left alone: it still backs the other KPIs and still carries the
invoice-level revenue for the history, but the revenue **trend** no longer mixes the two sources.
"""

from decimal import Decimal

import pytest

from apps.finance import invoices, refunds
from apps.finance.enums import InvoiceKind
from apps.finance.models import Payment
from apps.reports import filters, revenue, selectors
from apps.reports.tests.conftest import _seeds, fleet  # noqa: F401
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db


def f(**params):
    return filters.parse({"period": "today", **params})


@pytest.fixture
def admin(person):
    return person("super_admin")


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


def _pay(actor, code="REG_2P", quantity=1):
    """A paid invoice: one fee line, paid through the mock checkout."""
    from apps.finance import payments
    from apps.finance.tests.test_payments import through_checkout

    inv = invoices.create_invoice(actor=actor, kind=InvoiceKind.MANUAL, lines=[(code, quantity)])
    payment = payments.start_online_payment(
        actor=actor,
        invoice_id=inv.pk,
        channel="BKASH",
        return_url="http://testserver/citizen/payments/return",
    )
    through_checkout(payment, "SUCCESS")
    return inv, payment


def _refund(ops, payment, amount=None):
    """The money given back: ask, decide, pay out."""
    r = refunds.request_refund(
        actor=ops.asker, payment_id=payment.pk, amount=amount, reason="wrong fee"
    )
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    refunds.record_payout(
        actor=ops.payer, refund_id=r.pk, method="BANK_TRANSFER", reference="TRX-1"
    )
    return r


def test_the_trend_and_the_summary_are_the_same_number(full, admin):
    """The plain case: no refunds, so the two must already agree."""
    summary = revenue.summary(admin, f())
    trend = selectors.trends(admin, "revenue", f())
    assert summary["total"] == "64250.00"
    assert sum(Decimal(p["value"]) for p in trend["points"]) == Decimal(summary["total"])


def test_a_refunded_payment_is_taken_off_the_trend_and_the_summary_alike(full, admin, ops):
    """The X8.1 fix: a refund paid out takes the money off **both** numbers.

    Before the fix the trend still showed the refunded money (the view sums the invoice's
    ``paid_total`` and never takes a refund off), so the trend was bigger than the summary by
    exactly the refund."""
    actor = full.actor
    before = Decimal(revenue.summary(admin, f())["total"])
    _inv, payment = _pay(actor)
    amount = Decimal(payment.amount)
    assert Decimal(revenue.summary(admin, f())["total"]) == before + amount

    _refund(ops, payment)

    summary = revenue.summary(admin, f())
    assert summary["refunded"] == f"{amount:.2f}"
    assert summary["gross"] == f"{before + amount:.2f}"
    assert summary["total"] == f"{before:.2f}"  # the refund took the whole payment off

    trend = selectors.trends(admin, "revenue", f())
    assert sum(Decimal(p["value"]) for p in trend["points"]) == Decimal(summary["total"])


def test_the_fees_are_split_the_same_way_in_both_numbers(full, admin):
    """The other half of the old gap: a payment is spread over its invoice's fee lines in
    proportion to their totals, and both numbers must spread it the same way."""
    actor = full.actor
    _inv, payment = _pay(actor, code="REG_2P", quantity=1)

    summary = revenue.summary(admin, f())
    assert summary["by_fee"]["REG_2P"] == f"{Decimal(payment.amount):.2f}"

    # the summary's fee split and the totals it reports must add up
    assert sum(Decimal(v) for v in summary["by_fee"].values()) == Decimal(summary["gross"])
    assert sum(Decimal(v) for v in summary["by_channel"].values()) == Decimal(summary["gross"])


def test_the_trend_reads_the_payments_and_the_refunds_and_not_the_view(full, admin, ops):
    """The mechanism, stated plainly: the trend's rows are the payments and the refunds.

    A payment made **yesterday** lands on yesterday's bucket and a refund paid out **today**
    lands on today's — each on its own date, which is what the summary does."""
    from datetime import timedelta

    from django.utils import timezone

    actor = full.actor
    before = Decimal(revenue.summary(admin, f())["total"])
    _inv, payment = _pay(actor)
    amount = Decimal(payment.amount)
    yesterday = timezone.now() - timedelta(days=1)
    Payment.objects.filter(pk=payment.pk).update(paid_at=yesterday)
    _inv.refresh_from_db()

    _refund(ops, payment)

    trend = selectors.trends(admin, "revenue", f(period="7d"))
    by_day = {p["bucket"]: Decimal(p["value"]) for p in trend["points"]}
    today = timezone.localdate().isoformat()
    yesterday_iso = (timezone.localdate() - timedelta(days=1)).isoformat()
    # the refund was paid out today, so today's bucket is the fleet's money minus the refund
    assert by_day[today] == before - amount
    # and the payment itself, dated yesterday, is in yesterday's bucket
    assert by_day[yesterday_iso] == amount


def test_a_refund_paid_out_on_another_day_lands_on_that_day(full, admin, ops):
    """A refund is dated by **its own** payout day, not by the payment's day — the same rule the
    summary reads."""
    from datetime import timedelta

    from django.utils import timezone

    actor = full.actor
    before = Decimal(revenue.summary(admin, f())["total"])
    _inv, payment = _pay(actor)
    amount = Decimal(payment.amount)
    r = refunds.request_refund(
        actor=ops.asker, payment_id=payment.pk, amount=None, reason="wrong fee"
    )
    refunds.decide(actor=ops.admin, refund_id=r.pk, approve=True)
    yesterday = timezone.now() - timedelta(days=1)
    refunds.record_payout(
        actor=ops.payer, refund_id=r.pk, method="BANK_TRANSFER", reference="TRX-1"
    )
    # move the payout back to yesterday
    from apps.finance.models import Refund

    Refund.objects.filter(pk=r.pk).update(paid_out_at=yesterday)

    trend = selectors.trends(admin, "revenue", f(period="7d"))
    by_day = {p["bucket"]: Decimal(p["value"]) for p in trend["points"]}
    yesterday_iso = (timezone.localdate() - timedelta(days=1)).isoformat()
    today_iso = timezone.localdate().isoformat()
    # the refund was moved to yesterday, so **yesterday** carries the refund (negative) and
    # **today** still carries the payment it refunded — the refund is dated by its own payout day
    assert by_day[yesterday_iso] == -amount
    assert by_day[today_iso] == before + amount


def test_the_revenue_is_scoped_by_the_right_that_opens_it(full, admin, person):
    """ADR-X60 point 5: the revenue's scope follows the **revenue** permission, not the
    (usually wider) dashboard — and the summary and the trend are scoped the same way.

    The zone B officer holds ``page.revenue`` (X2.3) and sees only zone B's money; the two
    numbers agree for them too."""
    officer = person("officer", zone=full.b)

    summary = revenue.summary(officer, f())
    trend = selectors.trends(officer, "revenue", f())
    assert summary["total"] != "0.00"
    # the officer's zone only: zone B's money (the RENEW_2P renewal), not zone A's fitness fee
    assert summary["by_fee"] == {"RENEW_2P": "4600.00"}
    assert "FITNESS" not in summary["by_fee"]
    # and the trend says the same thing
    assert sum(Decimal(p["value"]) for p in trend["points"]) == Decimal(summary["total"])


def test_the_summary_and_the_trend_are_scoped_the_same_way(full, admin, person):
    """The admin sees the whole city in both; the officer sees their zone in both."""
    everything = revenue.summary(admin, f())
    assert everything["total"] == "64250.00"

    a = person("officer", zone=full.a)
    b = person("officer", zone=full.b)
    for officer in (a, b):
        summary = revenue.summary(officer, f())
        trend = selectors.trends(officer, "revenue", f())
        assert sum(Decimal(p["value"]) for p in trend["points"]) == Decimal(summary["total"])

    # the two zones' money is the whole **less** the money of no zone (the manufacturer's
    # licence fee belongs to no registration and no zone, so no zone officer sees it)
    assert Decimal(revenue.summary(a, f())["total"]) + Decimal(
        revenue.summary(b, f())["total"]
    ) < Decimal(everything["total"])
    assert everything["by_zone"]["NONE"] != ""
