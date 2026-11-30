# ruff: noqa: F811
"""W8.2 regressions (check of 2026-11-30): reinstating, what happens to renewal invoices on
cancellation and transfer, the renewal request number, the status history, officer notices and a
nightly job that survives a bad record."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.compliance import cycles, jobs
from apps.compliance.enums import CycleStatus
from apps.compliance.models import Checklist, FitnessCertificate, Inspection, InspectionCentre
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.finance.enums import InvoiceStatus
from apps.fleet import profiles, registration_services
from apps.fleet import services as fleet_services
from apps.fleet.enums import RegistrationStatus, VehicleStatus
from apps.notify import catalogue
from apps.notify.defaults import DEFAULTS
from apps.person import services as person_services
from apps.workflow import effects
from apps.workflow.models import ApprovalPolicy
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_w82 import R, api, fees, issued  # noqa: F401

pytestmark = pytest.mark.django_db


def open_second_year(reg):
    """Cycle 2 opens 60 days before it begins, with its renewal invoice."""
    start = cycles.period_of(reg.valid_from, 2)[0]
    today = start - timedelta(days=60)
    cycles.ensure_cycles(registration=reg, today=today)
    return reg.cycles.get(cycle_no=2), today


def suspend(issued, reason="Owner requested"):
    return registration_services.suspend_registration(
        actor=issued["world"].actor, registration=issued["reg"], reason=reason
    )


def test_a_suspended_registration_can_be_reinstated_with_history(issued, person):
    suspend(issued)
    cro: APIClient = api(person("cro"))
    url = f"{R}{issued['reg'].pk}/reinstate/"
    assert cro.post(url, {"reason": " "}, format="json").status_code == 400
    out = cro.post(url, {"reason": "Dues paid"}, format="json")
    assert out.status_code == 200, out.content
    reg = issued["reg"]
    reg.refresh_from_db()
    reg.vehicle.refresh_from_db()
    assert (reg.status, reg.vehicle.status) == (
        RegistrationStatus.ACTIVE,
        VehicleStatus.REGISTERED,
    )
    rows = cro.get(f"{R}{reg.pk}/history/").json()
    assert [(r["to_status"], r["reason"]) for r in rows][-2:] == [
        ("SUSPENDED", "Owner requested"),
        ("ACTIVE", "Dues paid"),
    ]
    assert all("@" not in r["actor_name"] for r in rows)
    assert EventLog.objects.filter(code="registration.reinstated").exists()
    actions = set(
        AuditLog.objects.filter(entity="fleet.registration", entity_id=str(reg.pk)).values_list(
            "action", flat=True
        )
    )
    assert {"SUSPEND", "REINSTATE"} <= actions
    again = cro.post(url, {"reason": "again"}, format="json")
    assert again.json()["code"] == "REGISTRATION_NOT_SUSPENDED"


def test_reinstating_needs_the_permission(issued, django_user_model):
    suspend(issued)
    nobody = django_user_model.objects.create_user(
        "nobody2@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    out = api(nobody).post(f"{R}{issued['reg'].pk}/reinstate/", {"reason": "x"}, format="json")
    assert out.status_code == 403


def test_a_vehicle_past_its_economic_life_is_not_reinstated(issued):
    suspend(issued)
    reg = issued["reg"]
    type(reg).objects.filter(pk=reg.pk).update(
        economic_life_end=timezone.localdate() - timedelta(days=1)
    )
    with pytest.raises(BusinessRuleError) as err:
        registration_services.reinstate_registration(
            actor=issued["world"].actor, registration=reg, reason="x"
        )
    assert err.value.code == "REGISTRATION_LIFE_ENDED"


def test_an_opened_renewal_year_has_its_own_request_number(issued):
    cycle, _ = open_second_year(issued["reg"])
    assert cycle.request_no.startswith("REN-")
    cycles.ensure_cycles(registration=issued["reg"], today=cycle.period_start)
    cycle.refresh_from_db()
    assert issued["reg"].cycles.filter(request_no=cycle.request_no).count() == 1


def test_cancelling_leaves_no_bill_for_a_year_that_will_not_happen(issued):
    reg = issued["reg"]
    cycle, today = open_second_year(reg)
    invoice = cycle.invoice
    assert cycles.close_cycles(registration=reg, reason="Registration cancelled", after=today)
    cycle.refresh_from_db()
    invoice.refresh_from_db()
    assert (cycle.status, invoice.status) == (CycleStatus.WAIVED, InvoiceStatus.CANCELLED)


def test_a_year_already_begun_stays_owed_after_cancellation(issued):
    reg = issued["reg"]
    cycle, _ = open_second_year(reg)
    cycles.close_cycles(registration=reg, reason="Registration cancelled", after=cycle.period_start)
    cycle.invoice.refresh_from_db()
    assert cycle.invoice.status == InvoiceStatus.UNPAID


def test_a_transfer_moves_the_coming_years_bill_to_the_new_owner(issued):
    reg = issued["reg"]
    cycle, today = open_second_year(reg)
    old = cycle.invoice
    buyer = person_services.create_person(
        actor=issued["world"].actor,
        name_bn="নতুন মালিক",
        name_en="New Owner",
        nid="9990000555",
        date_of_birth=timezone.localdate().replace(year=1990, day=1),
    )
    fleet_services.transfer_ownership(
        actor=issued["world"].actor,
        vehicle=reg.vehicle,
        new_owner_id=buyer.pk,
        application_id=None,
    )
    assert cycles.move_future_invoices(registration=reg, today=today) == 1
    cycle.refresh_from_db()
    old.refresh_from_db()
    assert old.status == InvoiceStatus.CANCELLED
    assert cycle.invoice_id != old.pk
    assert cycle.invoice.payer_person_id == buyer.pk
    assert cycle.invoice.status == InvoiceStatus.UNPAID


def test_the_effects_use_the_same_rules():
    """The approved CANCEL and TRANSFER requests go through the two functions tested above."""
    import inspect

    assert "close_cycles" in inspect.getsource(effects._cancel)
    assert "move_future_invoices" in inspect.getsource(effects._transfer)


def test_the_suspension_message_carries_its_reason_and_reaches_officers(issued):
    suspend(issued, reason="Unpaid fines")
    context = catalogue.build("registration.suspended", {"registration_id": str(issued["reg"].pk)})
    assert context is not None and context.values["reason"] == "Unpaid fines"
    for code in ("registration.suspended", "registration.cancelled", "registration.reinstated"):
        audiences = {a for a, _ in DEFAULTS[code][0]}
        assert {"OWNER", "ZONE_ROLE:cro", "ZONE_ROLE:verification_officer"} <= audiences
    call_command("seed_templates", verbosity=0)


def test_one_failing_record_does_not_stop_the_nightly_job(issued, monkeypatch):
    reg = issued["reg"]
    _, today = open_second_year(reg)

    def boom(**kwargs):
        raise RuntimeError("bad record")

    monkeypatch.setattr(cycles, "ensure_cycles", boom)
    assert jobs.generate_cycles(today) == {"cycles": 0, "failed": 1}


def test_a_reminder_is_claimed_before_it_is_sent(issued):
    cycle, _ = open_second_year(issued["reg"])
    today = cycle.period_start - timedelta(days=7)
    stale = type(cycle).objects.get(pk=cycle.pk)  # a second run holding the same old row
    assert cycles.send_reminders(cycle=cycle, today=today) is not None
    assert cycles.send_reminders(cycle=stale, today=today) is None


# ------------------------------------------------------------------ against the prompt


@pytest.mark.parametrize(("seats", "code", "total"), [(2, "RENEW_2P", 4600), (4, "RENEW_4P", 5750)])
def test_the_renewal_amount_follows_the_seats_from_the_fee_table(issued, seats, code, total):
    """RENEW_2P 4,000 and RENEW_4P 5,000, each + 15 % VAT."""
    reg = issued["reg"]
    type(reg.vehicle).objects.filter(pk=reg.vehicle_id).update(passenger_capacity=seats)
    cycle, _ = open_second_year(type(reg).objects.select_related("vehicle").get(pk=reg.pk))
    assert [str(line.code) for line in cycle.invoice.lines.all()] == [code]
    assert cycle.invoice.total == total


def test_an_overdue_year_is_flagged_and_told_but_never_suspends(issued):
    reg = issued["reg"]
    cycle, _ = open_second_year(reg)
    late = cycle.period_start + timedelta(days=200)
    assert jobs.update_cycle_status(late)["overdue"] == 1
    jobs.run_all(late + timedelta(days=1))
    cycle.refresh_from_db()
    reg.refresh_from_db()
    assert cycle.status == CycleStatus.OVERDUE
    assert EventLog.objects.filter(code="renewal.overdue").count() == 1
    assert reg.status == RegistrationStatus.ACTIVE  # no automatic suspension
    assert not reg.status_history.filter(to_status="SUSPENDED").exists()


def test_cancelling_needs_the_permission_and_two_approvals(issued, person, django_user_model):
    """ADR-W-037: a cancellation cannot be undone, so it keeps its two approvals."""
    reg = issued["reg"]
    url = f"{R}{reg.pk}/requests/"
    body = {"type": "CANCEL", "reason": "vehicle scrapped"}
    nobody = django_user_model.objects.create_user(
        "nobody3@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert api(nobody).post(url, body, format="json").status_code == 403
    assert api(person("verification_officer")).post(url, body, format="json").status_code == 403
    policy = ApprovalPolicy.objects.get(
        application_type="CANCEL", is_active=True, op_zone__isnull=True
    )
    assert [s.role.code for s in policy.steps.order_by("step_no")] == ["officer", "cro"]
    res = api(person("officer")).post(url, body, format="json")
    assert res.status_code == 201, res.json()
    reg.refresh_from_db()
    assert reg.status == RegistrationStatus.ACTIVE  # starting it cancels nothing yet


def paid_certificate(cycle, actor, days_before: int):
    """A countersigned certificate issued ``days_before`` the cycle starts, reaching into it."""
    centre, checklist = InspectionCentre.objects.first(), Checklist.objects.first()
    inspection = Inspection.objects.create(
        inspection_no=f"INS-W82-{days_before}", vehicle=cycle.registration.vehicle,
        centre=centre, inspector=actor, checklist=checklist, kind="ANNUAL",
        completed_at=timezone.now(), result="PASS",
    )  # fmt: skip
    return FitnessCertificate.objects.create(
        cert_no=f"FIT-W82-{days_before}", vehicle=cycle.registration.vehicle,
        inspection=inspection, status="VALID",
        issued_on=cycle.period_start - timedelta(days=days_before),
        valid_until=cycle.period_start + timedelta(days=200),
    )  # fmt: skip


@pytest.mark.parametrize(("reminders", "counts"), [([60, 30, 7], False), ([90, 30, 7], True)])
def test_the_fitness_window_before_a_renewal_year_follows_the_reminder_rule(
    issued, reminders, counts
):
    """The window was a fixed 60 days in the code; it is the renewal window of the rules."""
    from apps.core import rules
    from apps.core.models import RegulatoryRule

    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    RegulatoryRule.objects.filter(code="RENEWAL_REMINDER_DAYS").update(value=reminders)
    rules.bump_version()
    cycle, _ = open_second_year(issued["reg"])
    certificate = paid_certificate(cycle, issued["world"].actor, days_before=75)
    found = cycles._fitness_covering(cycle)
    assert (found == certificate) is counts


def test_the_owner_profile_lists_the_renewal_numbers_the_viewer_may_see(
    issued, person, django_user_model
):
    reg = issued["reg"]
    cycle, _ = open_second_year(reg)
    rows = profiles.owner_summary(reg.owner_person, person("cro"))["renewals"]
    assert [(r["request_no"], r["registration_no"]) for r in rows] == [
        (cycle.request_no, reg.registration_no)
    ]
    assert set(rows[0]) == {
        "request_no",
        "registration_no",
        "vehicle_id",
        "status",
        "period_start",
        "period_end",
    }  # fmt: skip  (no money: dues are narrowed by payee elsewhere)
    nobody = django_user_model.objects.create_user(
        "nobody4@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert profiles.owner_summary(reg.owner_person, nobody)["renewals"] == []
