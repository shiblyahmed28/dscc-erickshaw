# ruff: noqa: F811
"""P4.1: annual cycles, status, reminders, fitness expiry and end of economic life (time travel
by passing ``today`` to the jobs; certificates are countersigned under ``time_machine``)."""

from datetime import date, timedelta

import pytest
import time_machine
from django.core.management import call_command

from apps.compliance import cycles, dues, eligibility, jobs, services
from apps.compliance.enums import CycleStatus
from apps.compliance.models import AnnualCycle, FitnessCertificate
from apps.compliance.tests.helpers import complete
from apps.core import rules
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog, RegulatoryRule
from apps.finance import invoices
from apps.fleet.models import Registration
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_requests import issued  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _seeds(masters):
    call_command("seed_fees", verbosity=0)
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)


def _codes(code: str) -> list[EventLog]:
    return list(EventLog.objects.filter(code=code).order_by("id"))


def _set_rule(code: str, value) -> None:
    RegulatoryRule.objects.filter(code=code).update(value=value)
    rules.bump_version()


def _fresh_certificate(reg, person, on: date):
    """An annual inspection passed and countersigned on ``on``."""
    inspector, traffic = person("police_inspector"), person("police_countersigner")
    with time_machine.travel(on, tick=False):
        insp = services.start_inspection(
            actor=inspector, vehicle=reg.vehicle, kind="ANNUAL", application_id=None
        )
        if insp.invoice is not None:
            invoices.mock_pay(actor=inspector, invoice_id=insp.invoice_id)
        values = {"HORN": 38, "SPEED_CONTROLLER": 24}
        services.record_results(
            actor=inspector,
            inspection=insp,
            results=[
                {"item": i.code, "passed": True, "measured_value": values.get(i.code)}
                for i in insp.checklist.items.all()
            ],
        )
        done = complete(actor=inspector, inspection=insp)
        return services.countersign_certificate(actor=traffic, certificate=done.certificate)


def _cycle2(reg) -> AnnualCycle:
    return AnnualCycle.objects.get(registration=reg, cycle_no=2)


def test_periods_follow_the_anniversary_including_leap_days():
    vf = date(2028, 2, 29)
    assert cycles.period_of(vf, 1) == (date(2028, 2, 29), date(2029, 2, 27))
    assert cycles.period_of(vf, 2) == (date(2029, 2, 28), date(2030, 2, 27))
    assert cycles.period_of(vf, 5)[0] == date(2032, 2, 29)  # next leap year keeps the 29th


def test_cycle_two_is_in_sight_then_opens_sixty_days_ahead_with_a_renewal_invoice(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=reg.valid_from)
    c2 = _cycle2(reg)
    assert c2.status == CycleStatus.UPCOMING and c2.invoice is None and c2.renewal_due_on == start
    assert not AnnualCycle.objects.filter(registration=reg, cycle_no=3).exists()
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=61))
    c2.refresh_from_db()
    assert c2.status == CycleStatus.UPCOMING and c2.invoice is None
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    c2.refresh_from_db()
    assert c2.status == CycleStatus.OPEN and c2.invoice is not None
    # 5,000 + 15 % VAT; no print fees since W0.2
    assert c2.invoice.kind == "RENEWAL" and c2.invoice.total == 5750
    assert [line.code for line in c2.invoice.lines.all()] == ["RENEW_4P"]
    assert c2.invoice.registration == reg and c2.invoice.due_date == start
    c3 = AnnualCycle.objects.get(registration=reg, cycle_no=3)
    assert c3.status == CycleStatus.UPCOMING  # the next one is kept in sight
    again = cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    assert again == [] and AnnualCycle.objects.filter(registration=reg).count() == 3


def test_reminders_fire_exactly_once_per_threshold(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    sent = []
    for left in (60, 60, 45, 30, 30, 20, 7, 7, 3):
        sent.append(cycles.send_reminders(cycle=cycle, today=start - timedelta(days=left)))
    assert sent == [60, None, None, 30, None, None, 7, None, None]
    assert [e.payload["threshold"] for e in _codes("renewal.due")] == [60, 30, 7]


def test_a_job_that_missed_days_sends_only_the_nearest_threshold_once(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    assert cycles.send_reminders(cycle=cycle, today=start - timedelta(days=5)) == 7
    assert cycles.send_reminders(cycle=cycle, today=start - timedelta(days=4)) is None
    assert len(_codes("renewal.due")) == 1


def test_unpaid_after_the_due_date_is_overdue_and_the_vehicle_is_not_eligible(issued, person):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    _fresh_certificate(reg, person, start - timedelta(days=10))  # fit, but the fee is unpaid
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    cycles.recompute_cycle_status(cycle=cycle, today=start)
    assert cycle.status == CycleStatus.OPEN  # the due day itself is still fine
    cycles.recompute_cycle_status(cycle=cycle, today=start + timedelta(days=1))
    assert cycle.status == CycleStatus.OVERDUE
    assert len(_codes("renewal.overdue")) == 1
    cycles.recompute_cycle_status(cycle=cycle, today=start + timedelta(days=9))
    assert len(_codes("renewal.overdue")) == 1  # once
    result = eligibility.eligibility(reg, on=start + timedelta(days=1))
    assert not result.eligible and eligibility.CYCLE_OVERDUE in result.reasons


def test_paying_with_a_covering_certificate_makes_the_cycle_compliant_and_eligible(issued, person):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    cycles.recompute_cycle_status(cycle=cycle, today=start + timedelta(days=5))
    assert cycle.status == CycleStatus.OVERDUE
    with time_machine.travel(start + timedelta(days=5), tick=False):
        invoices.mock_pay(
            actor=issued["world"].actor, invoice_id=cycle.invoice_id
        )  # hook recomputes
    cycle.refresh_from_db()
    assert cycle.status == CycleStatus.OVERDUE  # paid but no fitness yet
    cert = _fresh_certificate(reg, person, start + timedelta(days=6))
    cycle.refresh_from_db()
    assert cycle.status == CycleStatus.COMPLIANT and cycle.fitness_certificate == cert
    assert eligibility.eligibility(reg, on=start + timedelta(days=6)).eligible


def test_the_initial_certificate_cannot_cover_cycle_two(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    invoices.mock_pay(actor=issued["world"].actor, invoice_id=cycle.invoice_id)
    cycles.recompute_cycle_status(cycle=cycle, today=start - timedelta(days=1))
    assert cycle.status == CycleStatus.OPEN and cycle.fitness_certificate is None


def test_grace_days_delay_overdue(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    _set_rule("RENEWAL_GRACE_DAYS", 10)
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    assert cycle.invoice is not None
    assert cycle.invoice.due_date == start + timedelta(days=10)
    cycles.recompute_cycle_status(cycle=cycle, today=start + timedelta(days=10))
    assert cycle.status == CycleStatus.OPEN
    cycles.recompute_cycle_status(cycle=cycle, today=start + timedelta(days=11))
    assert cycle.status == CycleStatus.OVERDUE


def test_a_year_inside_its_grace_period_is_still_due_soon(issued, person):
    """X1.5: with grace days, an unpaid year past its due date but inside the grace period is not
    overdue yet, so the due-soon list must still show it."""
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    _set_rule("RENEWAL_GRACE_DAYS", 10)
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    officer = person("dscc_admin", scope="ALL")
    found = dues.dues_queryset(officer, tab="due_soon", today=start + timedelta(days=5))
    assert reg.pk in {r.pk for r in found}
    late = dues.dues_queryset(officer, tab="due_soon", today=start + timedelta(days=11))
    assert reg.pk not in {r.pk for r in late}


def test_a_late_renewal_fee_is_added_only_when_active_and_late_at_invoice_time(issued):
    from apps.finance.models import FeeType

    reg = issued["reg"]
    FeeType.objects.filter(code="LATE_RENEWAL").update(is_active=True, amount="500.00")
    from apps.finance import fees

    fees.bump_version()
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start + timedelta(days=30))  # job ran late
    cycle = _cycle2(reg)
    assert cycle.invoice is not None
    assert [line.code for line in cycle.invoice.lines.all()] == ["RENEW_4P", "LATE_RENEWAL"]
    assert cycle.invoice.total == 6325  # (5,000 + 500) + 15 % VAT, no print fees (W0.2)


def test_the_renewal_invoice_never_carries_print_fees(issued):
    """W0.2: RENEWAL_INCLUDES_PRINT_FEES is retired; a yearly renewal is the renewal fee only."""
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    assert cycle.invoice is not None
    assert [line.code for line in cycle.invoice.lines.all()] == ["RENEW_4P"]
    assert cycle.invoice.total == 5750  # 5,000 + 15 % VAT


def test_waiving_cancels_the_invoice_and_needs_a_reason(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    cycles.ensure_cycles(registration=reg, today=start - timedelta(days=60))
    cycle = _cycle2(reg)
    actor = issued["world"].actor
    with pytest.raises(BusinessRuleError):
        cycles.waive_cycle(actor=actor, cycle=cycle, reason=" ")
    done = cycles.waive_cycle(actor=actor, cycle=cycle, reason="Government relief order")
    assert done.invoice is not None
    assert done.status == CycleStatus.WAIVED and done.invoice.status == "CANCELLED"
    cycles.recompute_cycle_status(cycle=done, today=start + timedelta(days=90))
    assert done.status == CycleStatus.WAIVED  # never overdue
    with pytest.raises(BusinessRuleError) as again:
        cycles.waive_cycle(actor=actor, cycle=done, reason="again")
    assert again.value.code == "CYCLE_NOT_WAIVABLE"


def test_no_cycle_is_created_beyond_the_economic_life(issued):
    reg = issued["reg"]
    far = reg.valid_from + timedelta(days=366 * 13)
    cycles.ensure_cycles(registration=reg, today=far)
    numbers = sorted(
        AnnualCycle.objects.filter(registration=reg).values_list("cycle_no", flat=True)
    )
    assert numbers == list(range(1, 13))  # cycle 1 + 2..12; a 13th would start after the life end
    assert all(
        c.period_start <= reg.economic_life_end
        for c in AnnualCycle.objects.filter(registration=reg)
    )


def test_the_nightly_status_job_marks_overdue_and_sends_reminders(issued):
    reg = issued["reg"]
    start = cycles.period_of(reg.valid_from, 2)[0]
    jobs.generate_cycles(start - timedelta(days=60))
    assert jobs.update_cycle_status(start - timedelta(days=60)) == {"overdue": 0, "reminders": 1}
    assert jobs.update_cycle_status(start - timedelta(days=60)) == {"overdue": 0, "reminders": 0}
    assert jobs.update_cycle_status(start + timedelta(days=1)) == {"overdue": 1, "reminders": 0}
    assert jobs.update_cycle_status(start + timedelta(days=2)) == {"overdue": 0, "reminders": 0}


def test_the_expiry_job_expires_only_certificates_past_their_date(issued, person):
    reg = issued["reg"]
    cert = _fresh_certificate(reg, person, reg.valid_from + timedelta(days=1))
    assert cert.status == "VALID"
    jobs.expire_certificates(cert.valid_until)
    cert.refresh_from_db()
    assert cert.status == "VALID"  # the last day still counts
    jobs.expire_certificates(cert.valid_until + timedelta(days=1))
    cert.refresh_from_db()
    assert cert.status == "EXPIRED"
    n = len(_codes("fitness.expired"))
    assert jobs.expire_certificates(cert.valid_until + timedelta(days=2)) == {"expired": 0}
    assert len(_codes("fitness.expired")) == n and n >= 1
    assert not FitnessCertificate.objects.filter(status="VALID", pk=cert.pk).exists()


def test_end_of_life_cancels_revokes_and_waives(issued):
    reg = issued["reg"]
    cycles.ensure_cycles(registration=reg, today=reg.valid_from)
    assert jobs.end_of_life(reg.economic_life_end)["cancelled"] == 0  # the last day still counts
    out = jobs.end_of_life(reg.economic_life_end + timedelta(days=1))
    assert out["cancelled"] == 1
    reg.refresh_from_db()
    assert reg.status == "CANCELLED" and reg.status_reason == "END_OF_LIFE"
    assert reg.vehicle.status == "END_OF_LIFE"
    assert not reg.qr_tokens.filter(revoked_at__isnull=True).exists()
    assert not AnnualCycle.objects.filter(
        registration=reg, status__in=["UPCOMING", "OPEN", "OVERDUE"]
    ).exists()
    assert len(_codes("registration.cancelled")) == 1
    assert jobs.end_of_life(reg.economic_life_end + timedelta(days=2))["cancelled"] == 0
    assert (
        eligibility.public_status(reg, on=reg.economic_life_end + timedelta(days=2)) == "CANCELLED"
    )


def test_end_of_life_warnings_go_out_at_90_and_30_days_once(issued):
    reg = issued["reg"]
    end = reg.economic_life_end
    assert jobs.end_of_life(end - timedelta(days=91))["warned"] == 0
    assert jobs.end_of_life(end - timedelta(days=90))["warned"] == 1
    assert jobs.end_of_life(end - timedelta(days=80))["warned"] == 0
    assert jobs.end_of_life(end - timedelta(days=30))["warned"] == 1
    assert jobs.end_of_life(end - timedelta(days=29))["warned"] == 0
    assert sorted(e.payload["threshold"] for e in _codes("registration.life_ending")) == [30, 90]


def test_simulate_days_runs_the_jobs_day_by_day_and_is_idempotent(issued, settings):
    reg = issued["reg"]
    settings.DEBUG = True
    start = cycles.period_of(reg.valid_from, 2)[0]
    from django.utils import timezone

    days = (start - timezone.localdate()).days + 5
    call_command("simulate_days", days=days, verbosity=0)
    cycle = _cycle2(reg)
    assert cycle.status == CycleStatus.OVERDUE or cycle.status == CycleStatus.OPEN
    before = (Registration.objects.count(), AnnualCycle.objects.count(), EventLog.objects.count())
    call_command("simulate_days", days=days, verbosity=0)
    assert before == (
        Registration.objects.count(),
        AnnualCycle.objects.count(),
        EventLog.objects.count(),
    )
    settings.DEBUG = False
    with pytest.raises(Exception, match="development only"):
        call_command("simulate_days", days=1, verbosity=0)
