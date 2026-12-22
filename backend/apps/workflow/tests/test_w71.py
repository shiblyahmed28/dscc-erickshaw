# ruff: noqa: F811
"""W7.1: registration fee by seats, its deadline settings, the 30-working-day clock, straight
through, the verification officer's garage change, return/reject/appeal paths and the refund
request on a rejection after payment."""

from datetime import timedelta

import pytest
import time_machine
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import calendar, rules, settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.finance.enums import RefundStatus
from apps.finance.models import Invoice, Refund
from apps.fleet.models import ChassisMaster, Vehicle, VehicleGarage
from apps.fleet.tests.factories import make_garage, make_ward, make_zone
from apps.geo.enums import GarageStatus
from apps.person.models import Person
from apps.workflow import (
    appeals,
    approvals,
    clock,
    fitness,
    garage_change,
    letters,
    regfee,
    services,
    simulation,
    tracker,
    transitions,
)
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    pass_fitness,
    person,
    senior_role,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_limits import approved_up_to_final, owner_of
from apps.workflow.tests.test_rejection import REASON_BN, REASON_EN

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fees(db, masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def set_setting(key, value):
    definition = settings_registry.get_def(key)
    assert definition is not None
    settings_store.save_current(key, value, group=definition.group)


def at_fee_stage(world, person, callbacks, *, capacity=None, owner=None):
    """A submitted application whose fitness is countersigned: the registration fee is due."""
    inspector, traffic = person("police_inspector"), person("police_countersigner")
    owner = owner or owner_of(world, f"f{Application.objects.count()}")
    with callbacks(execute=True):
        filled = world.fill(world.draft(), owner={"mode": "existing", "person_id": str(owner.pk)})
        app = services.submit_application(actor=world.actor, application=filled)
        app = simulation.advance(app, world.actor)
    verify_docs(app)
    if capacity is not None:
        app.form_data["vehicle"]["summary"]["capacity"] = capacity
        app.save()
        Vehicle.objects.filter(pk=app.vehicle_id).update(passenger_capacity=capacity)
    with callbacks(execute=True):
        pass_fitness(app, inspector)
        approvals.approve(actor=inspector, task=open_task(app, "police_inspector"))
        fitness.countersign_and_approve(actor=traffic, task=open_task(app, "police_countersigner"))
    app.refresh_from_db()
    return app


# ------------------------------------------------------------------ the fee by seats


@pytest.mark.parametrize(("seats", "code"), [(2, "REG_2P"), (4, "REG_4P")])
def test_the_registration_fee_follows_the_chassis_seats(
    world, person, django_capture_on_commit_callbacks, seats, code
):
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks, capacity=seats)
    assert app.state == S.REGISTRATION_FEE_DUE
    invoice = app.invoices.get(lines__code__startswith="REG_")
    assert [line.code for line in invoice.lines.all()] == [code]
    assert invoice.total > 0  # the amount is the fee table's (plus VAT), never a constant here


def test_unknown_seats_never_bill_a_guessed_fee_class(world):
    from apps.workflow import billing

    draft = world.draft()  # no vehicle and no chassis summary yet: nothing says how many seats
    with pytest.raises(BusinessRuleError) as e:
        billing.capacity_of(draft)
    assert e.value.code == "REG_FEE_CAPACITY_UNKNOWN"


# ------------------------------------------------------------------ deadline settings


def test_no_deadline_means_no_due_date_and_nothing_to_remind_or_cancel(
    world, person, django_capture_on_commit_callbacks
):
    at_fee_stage(world, person, django_capture_on_commit_callbacks)
    assert regfee.run(timezone.localdate() + timedelta(days=400)) == {"reminded": 0, "cancelled": 0}


def test_the_deadline_sets_the_due_date_one_reminder_and_the_automatic_cancel(
    world, person, django_capture_on_commit_callbacks
):
    set_setting("REG_FEE_DEADLINE_DAYS", 10)
    set_setting("REG_FEE_REMINDER_DAYS", 3)
    set_setting("REG_FEE_AUTO_CANCEL", True)
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    today = timezone.localdate()
    invoice = app.invoices.get(lines__code__startswith="REG_")
    assert invoice.due_date == today + timedelta(days=10)

    assert regfee.run(today + timedelta(days=6)) == {"reminded": 0, "cancelled": 0}  # 4 days left
    assert regfee.run(today + timedelta(days=7)) == {"reminded": 1, "cancelled": 0}  # 3 days left
    assert regfee.run(today + timedelta(days=8)) == {"reminded": 0, "cancelled": 0}  # once only
    assert EventLog.objects.filter(code="application.reg_fee_due_soon").count() == 1

    assert regfee.run(today + timedelta(days=10)) == {"reminded": 0, "cancelled": 0}  # the day
    assert regfee.run(today + timedelta(days=11)) == {"reminded": 0, "cancelled": 1}
    app.refresh_from_db()
    invoice.refresh_from_db()
    assert app.state == S.CANCELLED and invoice.status == "CANCELLED"
    assert not ChassisMaster.objects.filter(
        reserved_by_application_id=app.pk, status="RESERVED"
    ).exists()  # the chassis is free again
    assert AuditLog.objects.filter(
        entity="workflow.application", entity_id=str(app.pk), after__reason="REG_FEE_DEADLINE"
    ).exists()
    assert EventLog.objects.filter(code="application.reg_fee_cancelled").exists()
    assert regfee.run(today + timedelta(days=12)) == {"reminded": 0, "cancelled": 0}  # idempotent


def test_without_auto_cancel_a_late_application_waits_and_a_paid_one_is_never_cancelled(
    world, person, django_capture_on_commit_callbacks
):
    set_setting("REG_FEE_DEADLINE_DAYS", 5)
    set_setting("REG_FEE_AUTO_CANCEL", False)
    late = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    today = timezone.localdate()
    assert regfee.run(today + timedelta(days=30))["cancelled"] == 0
    late.refresh_from_db()
    assert late.state == S.REGISTRATION_FEE_DUE

    set_setting("REG_FEE_AUTO_CANCEL", True)
    paid = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    simulation.advance(paid, world.actor)  # pays the fee
    result = regfee.run(today + timedelta(days=30))
    paid.refresh_from_db()
    assert paid.state != S.CANCELLED and result["cancelled"] == 1  # only the unpaid one


# ------------------------------------------------------------------ the clock


def test_paying_starts_the_clock_and_the_staff_tracker_shows_it(
    world, person, django_capture_on_commit_callbacks
):
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    assert app.legal_due_on is None  # nothing runs before the registration fee is paid
    with django_capture_on_commit_callbacks(execute=True):
        app = simulation.advance(app, world.actor)
    app.refresh_from_db()
    today = timezone.localdate()
    assert app.state == S.UNDER_DSCC_VERIFICATION and app.formally_received_on == today
    assert app.legal_due_on == calendar.add_working_days(
        today, rules.int_("DECISION_SLA_WD", today)
    )
    view = tracker.build(app, for_citizen=False)
    assert view["clock"]["days_left"] == clock.days_left(app) > 0
    assert view["clock"]["sla_days"] == rules.int_("DECISION_SLA_WD", today)
    assert {c["code"] for c in view["checks"]} >= {"AGE", "NID_LIMIT", "CHASSIS_FREE"}
    assert [h["state"] for h in view["history"]][-1] == S.UNDER_DSCC_VERIFICATION
    assert "checks" not in tracker.build(app, for_citizen=True)  # the citizen never sees them


def test_the_clock_warns_at_the_configured_working_days_left_once(
    world, person, django_capture_on_commit_callbacks
):
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True):
        app = simulation.advance(app, world.actor)
    app.refresh_from_db()
    with time_machine.travel(f"{app.legal_due_on} 09:00:00+06:00", tick=False):
        assert clock.run()["warned"] == 1  # 0 days left: the nearest threshold reached (5)
        assert clock.run()["warned"] == 0


# ------------------------------------------------------------------ straight through


def go_to_verification(world, person, callbacks, *, nid_status, straight=True):
    set_setting("STRAIGHT_THROUGH_TO_CRO", straight)
    owner = owner_of(world, f"st{nid_status}{straight}")
    Person.objects.filter(pk=owner.pk).update(nid_verify_status=nid_status)
    app = at_fee_stage(world, person, callbacks, owner=owner)
    with callbacks(execute=True):
        app = simulation.advance(app, world.actor)
    app.refresh_from_db()
    return app


def test_straight_through_skips_verification_only_for_a_verified_applicant(
    world, person, django_capture_on_commit_callbacks
):
    app = go_to_verification(
        world, person, django_capture_on_commit_callbacks, nid_status="MANUAL_VERIFIED"
    )
    assert app.state == S.AWAITING_FINAL_APPROVAL  # the DSCC verification step was skipped
    assert app.workflow_steps.get(code="VERIFICATION").status == "SKIPPED"


@pytest.mark.parametrize("status", ["UNVERIFIED", "FAILED"])
def test_straight_through_never_skips_an_applicant_whose_nid_was_not_verified(
    world, person, django_capture_on_commit_callbacks, status
):
    app = go_to_verification(world, person, django_capture_on_commit_callbacks, nid_status=status)
    assert app.state == S.UNDER_DSCC_VERIFICATION
    assert open_task(app, "officer") is not None


def test_straight_through_reads_the_checks_again_not_the_ones_stored_at_submit(
    world, person, django_capture_on_commit_callbacks
):
    """The applicant was verified when the form was submitted but the mark failed before the fee
    was paid: the stored (green) result is stale and must not skip a human."""
    set_setting("STRAIGHT_THROUGH_TO_CRO", True)
    owner = owner_of(world, "stale")
    Person.objects.filter(pk=owner.pk).update(nid_verify_status="MANUAL_VERIFIED")
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks, owner=owner)
    assert app.check_results.get(code="NID_MOCK").status == "PASS"  # stored at submit
    Person.objects.filter(pk=owner.pk).update(nid_verify_status="FAILED")
    with django_capture_on_commit_callbacks(execute=True):
        app = simulation.advance(app, world.actor)
    app.refresh_from_db()
    assert app.state == S.UNDER_DSCC_VERIFICATION


def test_with_the_setting_off_a_person_always_verifies(
    world, person, django_capture_on_commit_callbacks
):
    app = go_to_verification(
        world,
        person,
        django_capture_on_commit_callbacks,
        nid_status="MANUAL_VERIFIED",
        straight=False,
    )
    assert app.state == S.UNDER_DSCC_VERIFICATION


# ------------------------------------------------------------------ the garage change


@pytest.fixture
def at_verification(world, person, django_capture_on_commit_callbacks):
    app = go_to_verification(
        world, person, django_capture_on_commit_callbacks, nid_status="UNVERIFIED", straight=False
    )
    other_zone = make_zone("Z8", "ঘ", "GH")
    other = make_garage(make_ward(2, other_zone, x=90.50, y=23.80), status=GarageStatus.APPROVED)
    return app, other


def test_the_verification_officer_moves_the_application_to_another_garage_and_zone(
    at_verification, person
):
    app, other = at_verification
    officer = person("officer")
    api = APIClient()
    api.force_authenticate(officer)
    out = api.post(
        f"/api/v1/workflow/applications/{app.pk}/garage/",
        {"garage": str(other.pk), "reason": "The rickshaw is kept in Dhanmondi."},
        format="json",
    )
    assert out.status_code == 200, out.json()
    app.refresh_from_db()
    assert app.op_zone_id == other.ward.op_zone_id
    assert app.form_data["zone_garage"]["garage"]["garage_id"] == str(other.pk)
    vehicle = Vehicle.objects.get(pk=app.vehicle_id)
    assert vehicle.op_zone_id == other.ward.op_zone_id
    links = VehicleGarage.objects.filter(vehicle=vehicle)
    assert links.get(is_primary=True, period__upper_inf=True).garage_id == other.pk
    assert links.count() >= 2  # the old link is closed, not deleted
    assert AuditLog.objects.filter(
        entity="workflow.application", entity_id=str(app.pk), after__reason__startswith="The rick"
    ).exists()
    assert app.events.filter(event="COMMENT", data__garage_changed=True).exists()


def test_a_garage_change_needs_the_permission_an_open_task_an_approved_garage_and_a_reason(
    at_verification, person
):
    app, other = at_verification
    body = {"garage": str(other.pk), "reason": "closer"}
    url = f"/api/v1/workflow/applications/{app.pk}/garage/"
    for role in ("police_inspector", "cro"):
        c = APIClient()
        c.force_authenticate(person(role))
        assert c.post(url, body, format="json").status_code in (403, 404)
    officer = person("officer")
    with pytest.raises(BusinessRuleError) as no_reason:
        garage_change.change_garage(actor=officer, application=app, garage_id=other.pk, reason=" ")
    assert no_reason.value.code == "REASON_REQUIRED"
    same = app.vehicle.garage_links.get(is_primary=True, period__upper_inf=True).garage_id
    with pytest.raises(BusinessRuleError) as dup:
        garage_change.change_garage(actor=officer, application=app, garage_id=same, reason="x")
    assert dup.value.code == "GARAGE_CHANGE_SAME"
    type(other).objects.filter(pk=other.pk).update(status=GarageStatus.PENDING)
    with pytest.raises(BusinessRuleError) as pending:
        garage_change.change_garage(actor=officer, application=app, garage_id=other.pk, reason="x")
    assert pending.value.code == "GARAGE_NOT_USABLE"
    Application.objects.filter(pk=app.pk).update(state=S.AWAITING_FINAL_APPROVAL)
    type(other).objects.filter(pk=other.pk).update(status=GarageStatus.APPROVED)
    app.refresh_from_db()
    with pytest.raises(BusinessRuleError) as late:
        garage_change.change_garage(actor=officer, application=app, garage_id=other.pk, reason="x")
    assert late.value.code == "GARAGE_CHANGE_STATE"


# ------------------------------------------------------------------ return, reject, appeal


def test_a_return_from_verification_comes_back_to_verification_and_asks_for_no_fee_again(
    at_verification, person
):
    app, _ = at_verification
    officer = person("officer")
    paid_invoices = list(app.invoices.filter(status="PAID").values_list("pk", flat=True))
    approvals.return_for_correction(
        actor=officer, task=open_task(app, "officer"), reason="NID copy unclear"
    )
    app.refresh_from_db()
    assert app.state == S.RETURNED
    step_no = app.workflow_steps.get(code="VERIFICATION").step_no
    assert app.restart_step_no == step_no
    approvals.resubmit(actor=world_actor(app), application=app, note="new copy")
    app.refresh_from_db()
    assert app.state == S.UNDER_DSCC_VERIFICATION  # the same step, not the fee or the fitness
    assert open_task(app, "officer") is not None
    assert set(app.invoices.filter(status="PAID").values_list("pk", flat=True)) == set(
        paid_invoices
    )
    assert not app.invoices.filter(status="UNPAID").exists()


def world_actor(app):
    return app.created_by


def final_stage(world, person, callbacks):
    owner = owner_of(world, f"fin{Application.objects.count()}")
    app, _ = approved_up_to_final(world, person, callbacks, owner)
    return app, owner


def test_a_return_from_the_cro_comes_back_to_the_cro_step(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = final_stage(world, person, django_capture_on_commit_callbacks)
    cro = person("cro")
    approvals.return_for_correction(actor=cro, task=open_task(app, "cro"), reason="chassis photo")
    app.refresh_from_db()
    assert app.state == S.RETURNED
    approvals.resubmit(actor=world_actor(app), application=app)
    app.refresh_from_db()
    assert app.state == S.AWAITING_FINAL_APPROVAL
    assert open_task(app, "cro") is not None
    assert open_task(app, "officer") is None  # verification is not repeated


def test_a_rejection_after_payment_asks_for_the_fee_back_and_sets_the_letter_and_appeal_dates(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = final_stage(world, person, django_capture_on_commit_callbacks)
    cro = person("cro")
    with django_capture_on_commit_callbacks(execute=True):
        approvals.reject(
            actor=cro, task=open_task(app, "cro"), reason_bn=REASON_BN, reason_en=REASON_EN
        )
    app.refresh_from_db()
    assert app.state == S.REJECTED
    day = timezone.localdate(app.decided_at)
    assert app.rejection_notice_due_on == calendar.add_working_days(
        day, rules.int_("REJECTION_NOTICE_WD", day)
    )
    assert letters.appeal_deadline(app) == calendar.add_working_days(
        day, rules.int_("APPEAL_WINDOW_WD", day)
    )
    refund = Refund.objects.get(invoice__application=app)
    paid = app.invoices.get(lines__code__startswith="REG_")
    assert refund.status == RefundStatus.REQUESTED and refund.amount == paid.total
    assert refund.requested_by == cro and refund.decided_by is None  # the administrator decides
    assert not Refund.objects.filter(invoice__lines__code="FITNESS").exists()
    assert AuditLog.objects.filter(entity="finance.refund", entity_id=str(refund.pk)).exists()


def test_a_rejection_at_verification_that_is_overturned_reopens_verification(
    at_verification, person, django_user_model
):
    app, _ = at_verification
    officer = person("officer")
    approvals.reject(
        actor=officer,
        task=open_task(app, "officer"),
        reason_bn=REASON_BN,
        reason_en=REASON_EN,
    )
    app.refresh_from_db()
    assert app.state == S.REJECTED and Refund.objects.filter(invoice__application=app).exists()
    user = django_user_model.objects.create_user(
        "c-w71@example.com", None, user_type="CITIZEN", person=app.applicant_person
    )
    appeal = appeals.file_appeal(actor=user, application=app, grounds="The papers were complete.")
    admin = person("dscc_admin")
    appeals.decide_appeal(actor=admin, appeal=appeal, decision="OVERTURNED", note="Heard.")
    app.refresh_from_db()
    assert app.state == S.UNDER_DSCC_VERIFICATION  # not AWAITING_FINAL_APPROVAL
    assert open_task(app, "officer") is not None
    assert app.workflow_steps.get(code="FINAL_APPROVAL").status == "PENDING"
    assert AuditLog.objects.filter(
        entity="workflow.application_step", after__reopened=True
    ).exists()  # the reopening is audited, not a silent update
    refund = Refund.objects.get(invoice__application=app)
    assert refund.status == RefundStatus.DENIED  # the request is closed with the overturn


def test_the_whole_path_pay_verify_return_once_from_the_cro_then_approve(
    world, person, django_capture_on_commit_callbacks
):
    """The manual test of the prompt: fitness done, the registration fee paid, DSCC verification,
    the CRO returns the application once, the applicant resubmits, the CRO approves."""
    app, _ = final_stage(world, person, django_capture_on_commit_callbacks)
    app.refresh_from_db()
    assert app.state == S.AWAITING_FINAL_APPROVAL and app.formally_received_on is not None
    assert tracker.build(app, for_citizen=False)["clock"]["days_left"] > 0  # the clock is visible
    cro = person("cro")
    approvals.return_for_correction(actor=cro, task=open_task(app, "cro"), reason="photo missing")
    approvals.resubmit(actor=world_actor(app), application=app, note="photo added")
    app.refresh_from_db()
    assert app.state == S.AWAITING_FINAL_APPROVAL
    with django_capture_on_commit_callbacks(execute=False):
        approvals.approve(actor=cro, task=open_task(app, "cro"))
    app.refresh_from_db()
    assert app.state == S.REGISTERED and app.decision == "APPROVED"
    assert EventLog.objects.filter(code="application.approved").exists()


# ------------------------------------------------------------------ the review fixes


def test_a_part_paid_invoice_is_never_cancelled_and_one_failure_does_not_stop_the_night(
    world, person, django_capture_on_commit_callbacks
):
    from unittest import mock

    set_setting("REG_FEE_DEADLINE_DAYS", 5)
    set_setting("REG_FEE_AUTO_CANCEL", True)
    part = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    Invoice.objects.filter(application=part, lines__code__startswith="REG_").update(
        status="PARTIAL"
    )
    broken = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    fine = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    day = timezone.localdate() + timedelta(days=30)
    real = regfee.cancel_for_deadline

    def flaky(app_id, today):
        if str(app_id) == str(broken.pk):
            raise RuntimeError("boom")
        return real(app_id, today)

    with mock.patch.object(regfee, "cancel_for_deadline", side_effect=flaky):
        result = regfee.run(day)
    part.refresh_from_db()
    fine.refresh_from_db()
    broken.refresh_from_db()
    assert result["cancelled"] == 1 and fine.state == S.CANCELLED  # the rest still ran
    assert part.state == S.REGISTRATION_FEE_DUE  # money is held: an officer decides
    assert broken.state == S.REGISTRATION_FEE_DUE


def test_an_invoice_paid_before_the_job_gets_to_it_is_left_alone(
    world, person, django_capture_on_commit_callbacks
):
    set_setting("REG_FEE_DEADLINE_DAYS", 5)
    set_setting("REG_FEE_AUTO_CANCEL", True)
    app = at_fee_stage(world, person, django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True):
        simulation.advance(app, world.actor)  # paid on the last day
    assert regfee.cancel_for_deadline(app.pk, timezone.localdate() + timedelta(days=9)) is False
    app.refresh_from_db()
    assert app.state != S.CANCELLED


def test_the_refund_of_a_rejection_waits_for_the_appeal_window(
    world, person, django_capture_on_commit_callbacks, django_user_model
):
    from apps.finance import refunds

    app, _ = final_stage(world, person, django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True):
        approvals.reject(
            actor=person("cro"),
            task=open_task(app, "cro"),
            reason_bn=REASON_BN,
            reason_en=REASON_EN,
        )
    app.refresh_from_db()
    refund = Refund.objects.get(invoice__application=app)
    admin = person("dscc_admin")
    with pytest.raises(BusinessRuleError) as inside:
        refunds.decide(actor=admin, refund_id=refund.pk, approve=True)
    assert inside.value.code == "REFUND_APPEAL_OPEN"
    after = letters.appeal_deadline(app) + timedelta(days=1)
    with time_machine.travel(f"{after} 10:00:00+06:00", tick=False):
        done = refunds.decide(actor=admin, refund_id=refund.pk, approve=True)
    assert done.status == RefundStatus.APPROVED


def test_a_garage_change_into_a_full_zone_is_refused_and_a_moved_task_goes_back_to_the_role(
    at_verification, person
):
    app, other = at_verification
    officer = person("officer")
    zone = other.ward.op_zone
    zone.quota = 0
    zone.save()
    with pytest.raises(BusinessRuleError) as full:
        garage_change.change_garage(
            actor=officer, application=app, garage_id=other.pk, reason="closer"
        )
    assert full.value.code == "QUOTA_FULL"
    zone.quota = None
    zone.save()
    task = open_task(app, "officer")
    type(task).objects.filter(pk=task.pk).update(assignee_user=officer, assignee_role=None)
    garage_change.change_garage(actor=officer, application=app, garage_id=other.pk, reason="closer")
    task.refresh_from_db()
    assert task.assignee_user_id is None and task.assignee_role_id == task.step.role_id


def test_the_other_review_endpoints_need_the_permission_and_the_recheck_names_who_asked(
    at_verification, person
):
    app, _ = at_verification
    base = f"/api/v1/workflow/applications/{app.pk}"
    stranger = APIClient()
    stranger.force_authenticate(person("police_inspector"))
    assert stranger.get(f"{base}/garage-options/").status_code in (403, 404)
    assert stranger.post(f"{base}/recheck/").status_code in (403, 404)
    officer = person("officer")
    c = APIClient()
    c.force_authenticate(officer)
    options = c.get(f"{base}/garage-options/?q=garage")
    assert options.status_code == 200 and isinstance(options.json(), list)
    assert c.get(f"{base}/garage-options/?q=nothing-called-this").json() == []
    assert c.post(f"{base}/recheck/").status_code == 200
    assert AuditLog.objects.filter(
        entity="workflow.check_result", entity_id=str(app.pk), actor_user=officer
    ).exists()


# --- X18: statuses hidden from citizens ---


def test_a_hidden_status_shows_the_citizen_the_last_visible_one(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = final_stage(world, person, django_capture_on_commit_callbacks)
    app.refresh_from_db()
    assert app.state == S.AWAITING_FINAL_APPROVAL
    plain = tracker.build(app, for_citizen=True)
    assert plain["state"] == S.AWAITING_FINAL_APPROVAL
    set_setting("CITIZEN_HIDDEN_STATES", [S.AWAITING_FINAL_APPROVAL])
    hidden = tracker.build(app, for_citizen=True)
    assert hidden["state"] != S.AWAITING_FINAL_APPROVAL
    assert hidden["label"] != plain["label"]
    assert S.AWAITING_FINAL_APPROVAL not in [h["state"] for h in hidden["history"]]
    # the officer still sees the real status
    assert tracker.build(app, for_citizen=False)["state"] == S.AWAITING_FINAL_APPROVAL


def test_a_status_where_the_citizen_must_act_cannot_be_hidden():
    set_setting("CITIZEN_HIDDEN_STATES", [S.REGISTRATION_FEE_DUE, S.RETURNED, S.DRAFT, S.ISSUED])
    for state in (S.REGISTRATION_FEE_DUE, S.RETURNED, S.DRAFT, S.ISSUED):
        assert transitions.citizen_visible(state)
    set_setting("CITIZEN_HIDDEN_STATES", [S.AWAITING_COUNTERSIGN])
    assert not transitions.citizen_visible(S.AWAITING_COUNTERSIGN)
    assert transitions.citizen_visible(S.AWAITING_FINAL_APPROVAL)
