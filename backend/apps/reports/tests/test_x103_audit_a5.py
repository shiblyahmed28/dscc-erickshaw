# ruff: noqa: F401, F811
# (the fixtures are imported from the earlier tests of the module and used by name)
"""X10.3 audit, block A5 (X8.1): the revenue reports offer the states their rows are in.

Reports 1 to 4 hold payments that went through and refunds that were paid out. They offered the
invoice's states, and every choice gave 0.00."""

from apps.finance.enums import PaymentStatus, RefundStatus
from apps.reports import catalogue
from apps.reports.tests.conftest import _seeds, fleet, full
from apps.reports.tests.test_reports import admin, api, f
from apps.reports.tests.test_x81_review import run
from apps.workflow.tests.test_engine import masters, person, world

REVENUE = (
    "revenue-by-application",
    "revenue-by-registration",
    "revenue-summary",
    "licence-fee-revenue",
)


def test_the_revenue_reports_offer_the_money_states(full, admin):
    entries = {e["key"]: e for e in catalogue.catalogue(admin)}
    for key in REVENUE:
        assert set(entries[key]["status_options"]) == {
            PaymentStatus.SUCCESS.value,
            RefundStatus.PAID_OUT.value,
        }, key


def test_the_payment_state_keeps_the_payments(full, admin):
    everything = run("revenue-by-application", admin)
    assert everything["totals"]["row_count"] > 0
    paid = run("revenue-by-application", admin, status=PaymentStatus.SUCCESS.value)
    assert paid["totals"]["row_count"] > 0
