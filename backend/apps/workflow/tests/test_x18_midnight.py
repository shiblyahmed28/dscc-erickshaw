# ruff: noqa: F811  (fixtures imported from the other test modules are used as arguments)
"""X18-T7: the days change at midnight in Dhaka (UTC+6), not in UTC. A payment a few minutes
before or after midnight, over a month end and a year end, starts the clock on the right day and
the deadline counts working days (Friday and Saturday are the weekend)."""

import pytest
import time_machine
from django.core.management import call_command
from django.utils import timezone

from apps.core import calendar, rules
from apps.workflow import simulation
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_lifecycle import admin, counter_app  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fees(db):
    call_command("seed_fees", verbosity=0)


@pytest.mark.parametrize(
    ("moment", "paid_day"),
    [
        ("2026-12-31 23:55 +06:00", "2026-12-31"),  # five minutes before the new year in Dhaka
        (
            "2027-01-01 00:05 +06:00",
            "2027-01-01",
        ),  # five minutes after it (still 18:05 UTC, Dec 31)
        ("2026-12-22 00:00 +06:00", "2026-12-22"),  # exactly midnight
    ],
)
def test_the_clock_starts_on_the_dhaka_day_of_the_payment(
    world, admin, object_store, moment, paid_day
):
    with time_machine.travel("2026-12-01 10:00 +06:00", tick=False):
        app = counter_app(world)
    with time_machine.travel(moment, tick=False):
        app = simulation.run_to_end(
            app, payer=world.actor, officer=admin, stop_at=("VERIFICATION",)
        )
    paid_at = app.invoices.get(lines__code__startswith="REG_").paid_at
    assert str(timezone.localdate(paid_at)) == paid_day
    assert str(app.formally_received_on) == paid_day
    day = app.formally_received_on
    assert app.legal_due_on == calendar.add_working_days(day, rules.int_("DECISION_SLA_WD", day))
    assert app.legal_due_on.weekday() not in (4, 5)  # never a Friday or a Saturday


def test_working_days_skip_the_weekend_over_a_year_end():
    """2026-12-31 is a Thursday: one working day later is Sunday 2027-01-03 (Fri and Sat rest)."""
    thursday = timezone.datetime(2026, 12, 31).date()
    assert thursday.weekday() == 3
    assert str(calendar.add_working_days(thursday, 1)) == "2027-01-03"
