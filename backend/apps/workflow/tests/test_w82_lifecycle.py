# ruff: noqa: F811
"""W8.2 regressions (check of 2026-11-30): reinstating, what happens to renewal invoices on
cancellation and transfer, the renewal request number, the status history, officer notices and a
nightly job that survives a bad record."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.compliance import cycles, dues, jobs
from apps.compliance import services as compliance_services
from apps.compliance.enums import CycleStatus
from apps.compliance.models import Checklist, FitnessCertificate, Inspection, InspectionCentre
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.finance import invoices
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Payment
from apps.fleet import profiles, registration_services
from apps.fleet import services as fleet_services
from apps.fleet.enums import RegistrationStatus, VehicleStatus
from apps.notify import catalogue
from apps.notify.defaults import DEFAULTS
from apps.person import services as person_services
from apps.person.tests.factories import fake_nid
from apps.workflow import approvals, effects, issuance, requests
from apps.workflow.models import Application, ApprovalPolicy
from apps.workflow.tests.test_engine import masters, open_task, person, world  # noqa: F401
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
    assert all("@" not in r["actor_name_bn"] for r in rows)
    assert all(bool(r["actor_name_bn"]) == bool(r["actor_name"]) for r in rows)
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
        nid=fake_nid(),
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


def test_an_approved_cancellation_waives_the_coming_year_and_keeps_the_begun_one(issued, person):
    reg = issued["reg"]
    # registered 13 months ago: the second year has begun, the third has not
    started = timezone.localdate() - timedelta(days=396)
    type(reg).objects.filter(pk=reg.pk).update(valid_from=started)
    reg.refresh_from_db()
    third_start = cycles.period_of(reg.valid_from, 3)[0]
    cycles.ensure_cycles(registration=reg, today=third_start - timedelta(days=60))
    second, third = reg.cycles.get(cycle_no=2), reg.cycles.get(cycle_no=3)
    assert second.period_start < timezone.localdate() < third.period_start
    app = requests.create_request(
        actor=issued["world"].actor, type="CANCEL", registration=reg,
        data={"reason": "vehicle scrapped"},
    )  # fmt: skip
    for role in ("officer", "cro"):
        approvals.approve(actor=person(role), task=open_task(app, role))
    effects.apply_effect(application_id=app.pk)
    for row in (second, third):
        row.refresh_from_db()
        row.invoice.refresh_from_db()
    assert (third.status, third.invoice.status) == (CycleStatus.WAIVED, InvoiceStatus.CANCELLED)
    assert second.status != CycleStatus.WAIVED and second.invoice.status == InvoiceStatus.UNPAID


def test_the_suspension_message_carries_its_reason_and_reaches_officers(issued):
    suspend(issued, reason="Unpaid fines")
    context = catalogue.build("registration.suspended", {"registration_id": str(issued["reg"].pk)})
    assert context is not None and context.values["reason"] == "Unpaid fines"
    for code in ("registration.suspended", "registration.cancelled", "registration.reinstated"):
        audiences = {a for a, _ in DEFAULTS[code][0]}
        assert {"OWNER", "ZONE_ROLE:cro", "ZONE_ROLE:officer"} <= audiences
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
    assert (
        api(person("licence_verification_officer")).post(url, body, format="json").status_code
        == 403
    )
    policy = ApprovalPolicy.objects.get(
        application_type="CANCEL", is_active=True, op_zone__isnull=True
    )
    assert [s.role.code for s in policy.steps.order_by("step_no")] == ["officer", "cro"]
    res = api(person("officer")).post(url, body, format="json")
    assert res.status_code == 201, res.json()
    reg.refresh_from_db()
    assert reg.status == RegistrationStatus.ACTIVE  # starting it cancels nothing yet
    app = Application.objects.get(pk=res.json()["id"])
    approvals.approve(actor=person("officer"), task=open_task(app, "officer"))
    with pytest.raises(BusinessRuleError):  # nothing to apply after one approval
        effects.apply_effect(application_id=app.pk)
    reg.refresh_from_db()
    assert reg.status == RegistrationStatus.ACTIVE
    approvals.approve(actor=person("cro"), task=open_task(app, "cro"))
    effects.apply_effect(application_id=app.pk)
    reg.refresh_from_db()
    assert reg.status == RegistrationStatus.CANCELLED


def seed_fitness():
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)


def paid_certificate(cycle, actor, *, issued_on, valid_until):
    """A countersigned certificate of the cycle's vehicle."""
    n = FitnessCertificate.objects.count() + 1
    inspection = Inspection.objects.create(
        inspection_no=f"INS-W82-{n}", vehicle=cycle.registration.vehicle,
        centre=InspectionCentre.objects.first(), inspector=actor,
        checklist=Checklist.objects.first(), kind="ANNUAL",
        completed_at=timezone.now(), result="PASS",
    )  # fmt: skip
    return FitnessCertificate.objects.create(
        cert_no=f"FIT-W82-{n}", vehicle=cycle.registration.vehicle, inspection=inspection,
        status="VALID", issued_on=issued_on, valid_until=valid_until,
    )  # fmt: skip


def test_a_fitness_renewed_on_the_first_allowed_day_covers_the_renewal_year(issued):
    """The first certificate is countersigned before the registration, so its renewal opens more
    than 60 days before the anniversary. It must still count (ADR-W-038)."""
    seed_fitness()
    cycle, today = open_second_year(issued["reg"])
    first_ends = cycle.period_start - timedelta(days=20)  # registered 19 days after it was issued
    renewed_on = first_ends - timedelta(days=60)
    assert renewed_on < cycle.period_start - timedelta(days=60)  # outside the old window
    certificate = paid_certificate(
        cycle, issued["world"].actor, issued_on=renewed_on,
        valid_until=compliance_services.validity_end(renewed_on),
    )  # fmt: skip
    invoices.mock_pay(actor=issued["world"].actor, invoice_id=cycle.invoice_id)
    cycles.recompute_cycle_status(cycle=cycle, today=today)
    assert cycle.status == CycleStatus.COMPLIANT
    assert cycle.fitness_certificate == certificate


def test_a_certificate_that_ends_before_the_year_does_not_count(issued):
    seed_fitness()
    cycle, _ = open_second_year(issued["reg"])
    paid_certificate(
        cycle, issued["world"].actor, issued_on=cycle.period_start - timedelta(days=370),
        valid_until=cycle.period_start - timedelta(days=1),
    )  # fmt: skip
    assert cycles._fitness_covering(cycle) is None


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


# ------------------------------------------------------------------ Phase W8 audit


def pending_payment(invoice, actor):
    """A bank slip waiting to be checked."""
    return Payment.objects.create(
        payment_no=f"PAY-W82-{invoice.pk}"[:30], invoice=invoice, channel="BANK_SLIP",
        amount=invoice.total, status="PENDING", payer_person=invoice.payer_person,
    )  # fmt: skip


def test_no_invoice_is_cancelled_while_its_payment_is_on_the_way(issued, person):
    reg, actor = issued["reg"], issued["world"].actor
    cycle, today = open_second_year(reg)
    invoice = cycle.invoice
    pending_payment(invoice, actor)
    with pytest.raises(BusinessRuleError) as err:
        invoices.cancel_invoice(actor=actor, invoice=invoice, reason="x")
    assert err.value.code == "INVOICE_PAYMENT_PENDING"
    with pytest.raises(BusinessRuleError) as waived:
        cycles.waive_cycle(actor=actor, cycle=cycle, reason="goodwill")
    assert waived.value.code == "INVOICE_PAYMENT_PENDING"
    assert cycles.move_future_invoices(registration=reg, today=today) == 0
    assert cycles.close_cycles(registration=reg, reason="Registration cancelled", after=today)
    invoice.refresh_from_db()
    assert invoice.status == InvoiceStatus.UNPAID  # money that arrives can still be refunded


def test_a_renewal_invoice_is_not_cancelled_by_hand(issued):
    actor = issued["world"].actor
    cycle, _ = open_second_year(issued["reg"])
    with pytest.raises(BusinessRuleError) as err:
        invoices.cancel_invoice_by_hand(actor=actor, invoice=cycle.invoice, reason="mistake")
    assert err.value.code == "INVOICE_OF_RENEWAL_YEAR"
    cycle.invoice.refresh_from_db()
    assert cycle.invoice.status == InvoiceStatus.UNPAID


def test_a_cancelled_registration_gets_no_new_qr(issued):
    reg, actor = issued["reg"], issued["world"].actor
    registration_services.cancel_registration(actor=actor, registration=reg, reason="scrapped")
    with pytest.raises(BusinessRuleError) as err:
        issuance.reissue_qr(registration=reg, reason="lost plate", actor=actor)
    assert err.value.code == "REGISTRATION_QR_NOT_LIVE"
    assert not reg.qr_tokens.filter(revoked_at__isnull=True).exists()


def test_a_stale_copy_never_reopens_or_rewrites_a_year(issued):
    """What two runs at once, or a run beside an officer, would do with an old copy."""
    reg, actor = issued["reg"], issued["world"].actor
    cycle, _ = open_second_year(reg)
    stale = type(cycle).objects.select_related("invoice", "registration").get(pk=cycle.pk)
    stale_reg = type(reg).objects.select_related("vehicle").get(pk=reg.pk)
    cycles.waive_cycle(actor=actor, cycle=cycle, reason="goodwill")
    cycles.recompute_cycle_status(cycle=stale, today=cycle.period_start + timedelta(days=200))
    cycle.refresh_from_db()
    assert cycle.status == CycleStatus.WAIVED
    registration_services.cancel_registration(actor=actor, registration=reg, reason="scrapped")
    later = cycles.period_of(reg.valid_from, 3)[0]
    assert cycles.ensure_cycles(registration=stale_reg, today=later) == []


def test_the_renewal_notice_goes_to_whoever_was_billed(issued):
    reg, actor = issued["reg"], issued["world"].actor
    cycle, _ = open_second_year(reg)
    billed = cycle.invoice.payer_person
    buyer = person_services.create_person(
        actor=actor, name_bn="ক্রেতা", name_en="Buyer", nid=fake_nid(),
        date_of_birth=timezone.localdate().replace(year=1990, day=1),
    )  # fmt: skip
    fleet_services.transfer_ownership(
        actor=actor, vehicle=reg.vehicle, new_owner_id=buyer.pk, application_id=None
    )
    # the year has begun, so the bill stays where it was
    context = catalogue.build(
        "renewal.overdue", {"registration_id": str(reg.pk), "cycle_id": str(cycle.pk)}
    )
    assert context is not None and context.owner == billed


def test_a_paid_year_is_not_reminded(issued):
    cycle, _ = open_second_year(issued["reg"])
    invoices.mock_pay(actor=issued["world"].actor, invoice_id=cycle.invoice_id)
    assert cycles.send_reminders(cycle=cycle, today=cycle.period_start - timedelta(days=7)) is None


def test_a_debt_stays_on_the_dues_list_after_cancellation(issued, person):
    reg, actor = issued["reg"], issued["world"].actor
    cycle, _ = open_second_year(reg)
    registration_services.cancel_registration(actor=actor, registration=reg, reason="scrapped")
    cycles.close_cycles(registration=reg, reason="cancelled", after=cycle.period_start)
    late = cycle.period_start + timedelta(days=40)
    assert jobs.update_cycle_status(late)["overdue"] == 1
    listed = dues.dues_queryset(person("finance_officer"), tab="overdue", today=late)
    assert [r.pk for r in listed] == [reg.pk]


def test_one_failing_end_of_life_warning_does_not_stop_the_job(issued, monkeypatch):
    reg = issued["reg"]
    day = reg.economic_life_end - timedelta(days=20)

    def boom(*args, **kwargs):
        raise RuntimeError("bad record")

    monkeypatch.setattr(jobs.events, "emit", boom)
    assert jobs.end_of_life(day) == {"cancelled": 0, "warned": 0, "failed": 1}


def test_every_status_notice_says_why(issued):
    reg, actor = issued["reg"], issued["world"].actor
    for code in ("registration.suspended", "registration.cancelled", "registration.reinstated"):
        for channel, text in DEFAULTS[code][1].items():
            assert "{{ reason }}" in str(text), (code, channel)
    registration_services.cancel_registration(actor=actor, registration=reg, reason="END_OF_LIFE")
    context = catalogue.build("registration.cancelled", {"registration_id": str(reg.pk)})
    assert context is not None
    assert context.values["reason"]["en"] == "End of economic life"


def test_creating_and_opening_a_year_is_audited(issued):
    cycle, _ = open_second_year(issued["reg"])
    actions = list(
        AuditLog.objects.filter(entity="compliance.annual_cycle", entity_id=str(cycle.pk))
        .order_by("at")
        .values_list("action", flat=True)
    )
    assert actions[:2] == ["CREATE", "UPDATE"]


def test_police_see_no_renewal_invoice_on_a_cycle(issued, person):
    cycle, _ = open_second_year(issued["reg"])
    url = f"/api/v1/compliance/annual-cycles/{cycle.pk}/"
    officer = api(person("cro")).get(url)
    assert officer.status_code == 200
    assert officer.json()["invoice_no"] == cycle.invoice.invoice_no
    police = api(person("police_admin")).get(url)
    assert police.status_code == 200, police.content  # the year is shown, DSCC's money is not
    body = police.json()
    assert (body["invoice_no"], body["invoice_id"], body["invoice_status"]) == (None,) * 3
    assert body["request_no"] == cycle.request_no
