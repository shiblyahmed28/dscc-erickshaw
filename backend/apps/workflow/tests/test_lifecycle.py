# ruff: noqa: F811
"""W5.1: the new lifecycle — statuses, stage kinds, transitions, tracker, checks and the clock."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.person.models import Person
from apps.workflow import clock, engine, services, simulation, transitions
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application, ApplicationStatus, ApplicationStep, CheckResult
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401  (no real storage)

pytestmark = pytest.mark.django_db

FULL_PATH = [
    S.FORM_BOUGHT,
    S.FITNESS_FEE_DUE,
    S.FITNESS_FEE_PAID,
    S.INSPECTION_SCHEDULED,
    S.AWAITING_COUNTERSIGN,
    S.FITNESS_COMPLETED,
    S.REGISTRATION_FEE_DUE,
    S.REGISTRATION_FEE_PAID,
    S.UNDER_DSCC_VERIFICATION,
    S.AWAITING_FINAL_APPROVAL,
    S.REGISTERED,
    S.READY_FOR_COLLECTION,
    S.COLLECTED,
]


def _set(code, value, actor):
    from apps.core import settings_registry, settings_store

    group = settings_registry.get_def(code).group
    settings_store.save_current(code, value, group=group, actor=actor)


@pytest.fixture(autouse=True)
def fees(db):
    call_command("seed_fees", verbosity=0)


@pytest.fixture
def admin(person):
    return person("dscc_admin")


def counter_app(world):
    app = world.fill(world.draft())
    return services.submit_application(actor=world.actor, application=app)


def test_a_scripted_run_takes_one_application_through_every_status(world, admin):
    app = counter_app(world)
    # the counter took the form and registration fee with the submission: it waits for fitness
    assert app.state == S.FITNESS_FEE_DUE
    codes = list(app.workflow_steps.order_by("step_no").values_list("code", flat=True))
    assert codes == [
        "FORM_FEE", "SUBMIT", "FITNESS_FEE", "BOOKING", "INSPECTION", "COUNTERSIGN",
        "FITNESS_DOCS", "REG_FEE", "VERIFICATION", "FINAL_APPROVAL", "ISSUANCE", "COLLECTION",
    ]  # fmt: skip
    seen = []
    done = simulation.run_to_end(
        app, payer=world.actor, officer=admin, on_step=lambda a: seen.append(a.state)
    )
    assert done.state == S.COLLECTED and done.registration_id is not None
    states = list(
        ApplicationStatus.objects.filter(application=app)
        .order_by("at", "id")
        .values_list("state", flat=True)
    )
    assert states == FULL_PATH
    # the 30-working-day clock started at the registration fee
    assert done.formally_received_on is not None and done.legal_due_on > done.formally_received_on


def test_the_citizen_tracker_shows_each_step_dates_and_the_next_action(world, admin):
    from rest_framework.test import APIClient

    app = counter_app(world)
    staff = APIClient()
    staff.force_authenticate(admin)
    body = staff.get(f"/api/v1/workflow/applications/{app.pk}/tracker/").json()
    assert body["state"] == S.FITNESS_FEE_DUE
    assert body["next_action"]["en"] == "Pay the fitness fee."
    assert [s["code"] for s in body["steps"]][:3] == ["FORM_FEE", "SUBMIT", "FITNESS_FEE"]
    assert body["steps"][2]["status"] == "ACTIVE" and body["steps"][2]["invoice_id"]
    assert {c["code"] for c in body["checks"]} >= {"AGE", "NID_LIMIT", "DOC_QUALITY"}
    assert body["history"][0]["state"] == S.FORM_BOUGHT and "actor" in body["history"][0]
    assert "actor_bn" in body["history"][0]
    # the citizen sees the same steps without officer names, notes or the checks
    from apps.workflow import tracker

    mine = tracker.build(app, for_citizen=True)
    assert "checks" not in mine and "actor" not in mine["history"][0]
    assert "actor_bn" not in mine["history"][0]
    assert "role_code" not in mine["steps"][4]


def test_a_payment_stage_moves_on_once_when_its_invoice_is_paid(world, admin):
    from apps.finance import invoices

    app = counter_app(world)
    step = simulation.active_step(app)
    assert step.code == "FITNESS_FEE" and step.invoice_id
    invoices.mock_pay(actor=world.actor, invoice_id=step.invoice_id)
    app.refresh_from_db()
    assert app.state == S.FITNESS_FEE_PAID
    step.refresh_from_db()
    assert step.status == "DONE"
    before = ApplicationStatus.objects.filter(application=app).count()
    engine.on_invoice_paid(step.invoice)  # a second paid hook (or a retry) does nothing
    assert ApplicationStatus.objects.filter(application=app).count() == before
    assert simulation.active_step(app).code == "BOOKING"


def test_a_booking_stage_waits_for_the_confirmation(world, admin):
    app = simulation.advance(counter_app(world), world.actor)
    assert app.state == S.INSPECTION_SCHEDULED  # paid, booked: the inspector's task is open
    assert simulation.open_task(app).step.code == "INSPECTION"
    # nothing else to confirm now
    assert simulation.book(app, world.actor) is False


def test_a_fee_that_is_not_active_is_skipped(world, admin):
    from apps.finance import fees
    from apps.finance.models import FeeType

    FeeType.objects.filter(code="FITNESS").update(is_active=False)
    fees.bump_version()
    app = counter_app(world)
    fit = app.workflow_steps.get(code="FITNESS_FEE")
    assert fit.status == "SKIPPED" and fit.invoice_id is None
    # nothing to pay counts as paid (no "fee due" status was shown); the booking waits
    assert app.state == S.FITNESS_FEE_PAID
    assert not ApplicationStatus.objects.filter(application=app, state=S.FITNESS_FEE_DUE).exists()
    assert simulation.active_step(app).code == "BOOKING"


def test_verification_is_skipped_straight_to_the_cro_when_the_setting_is_on_and_all_checks_pass(
    world, admin
):
    _set("STRAIGHT_THROUGH_TO_CRO", True, admin)
    app = counter_app(world)
    # W7.1: the checks are read again at the verification step, so the applicant must really be
    # verified (a stored result forged to PASS no longer counts)
    Person.objects.filter(pk=app.applicant_person_id).update(nid_verify_status="MANUAL_VERIFIED")
    app = simulation.run_to_end(
        app, payer=world.actor, officer=admin, stop_at=("VERIFICATION", "FINAL_APPROVAL")
    )
    verification = ApplicationStep.objects.get(application=app, code="VERIFICATION")
    assert verification.status == "SKIPPED"
    assert simulation.active_step(app).code == "FINAL_APPROVAL"


def test_without_the_setting_verification_is_an_officer_task(world, admin):
    app = counter_app(world)
    CheckResult.objects.filter(application=app).update(status="PASS")
    app = simulation.run_to_end(
        app, payer=world.actor, officer=admin, stop_at=("VERIFICATION", "FINAL_APPROVAL")
    )
    assert simulation.active_step(app).code == "VERIFICATION"
    assert app.state == S.UNDER_DSCC_VERIFICATION


@pytest.mark.parametrize(
    ("current", "to", "ok"),
    [
        (S.DRAFT, S.FORM_BOUGHT, True),
        (S.DRAFT, S.REGISTERED, False),  # no decision without the stages
        (S.FITNESS_FEE_DUE, S.FITNESS_FEE_PAID, True),
        (S.UNDER_DSCC_VERIFICATION, S.RETURNED, True),
        (S.RETURNED, S.UNDER_DSCC_VERIFICATION, True),
        (S.REJECTED, S.APPEALED, True),
        (S.REJECTED, S.REGISTERED, False),
        (S.APPEALED, S.AWAITING_FINAL_APPROVAL, True),
        (S.REGISTERED, S.READY_FOR_COLLECTION, True),
        (S.READY_FOR_COLLECTION, S.COLLECTED, True),
        (S.READY_FOR_COLLECTION, S.DRAFT, False),
        (S.COLLECTED, S.CANCELLED, False),
        (S.WITHDRAWN, S.DRAFT, False),
        (S.CANCELLED, S.FORM_BOUGHT, False),
        (S.FITNESS_FAILED, S.INSPECTION_SCHEDULED, True),  # a re-inspection
        # only the deciding officer's status leads to REGISTERED; collection only after it
        (S.AWAITING_FINAL_APPROVAL, S.REGISTERED, True),
        (S.UNDER_DSCC_VERIFICATION, S.REGISTERED, True),  # a chain that ends at verification
        (S.FITNESS_FEE_DUE, S.REGISTERED, False),
        (S.REGISTRATION_FEE_PAID, S.REGISTERED, False),
        (S.UNDER_DSCC_VERIFICATION, S.READY_FOR_COLLECTION, False),
        (S.AWAITING_FINAL_APPROVAL, S.COLLECTED, False),
    ],
)
def test_the_transition_table(world, current, to, ok):
    app = world.unbought()  # no status row yet
    Application.objects.filter(pk=app.pk).update(state=current)
    app.refresh_from_db()
    assert transitions.can_move(current, to) is ok
    if ok:
        transitions.set_state(app, to, actor=world.actor)
        assert app.state == to and ApplicationStatus.objects.filter(application=app).count() == 1
    else:
        with pytest.raises(BusinessRuleError) as e:
            transitions.set_state(app, to, actor=world.actor)
        assert e.value.code == "STATE_TRANSITION_INVALID"
        app.refresh_from_db()
        assert app.state == current


def test_the_clock_warns_at_the_set_working_days_once_and_escalates_by_setting(world, admin):
    from apps.core import calendar

    app = counter_app(world)
    today = timezone.localdate()
    due = calendar.add_working_days(today, 7)
    Application.objects.filter(pk=app.pk).update(
        state=S.AWAITING_FINAL_APPROVAL, formally_received_on=today, legal_due_on=due
    )
    assert clock.run(today) == {"warned": 1, "overdue": 0}  # 7 working days left
    assert clock.run(today) == {"warned": 0, "overdue": 0}  # once
    warning = EventLog.objects.get(code="application.decision_warning")
    assert warning.payload["days_left"] == 7
    late = due + timedelta(days=3)
    assert clock.run(late)["overdue"] == 0  # the alarm is off by default
    _set("DECISION_ESCALATE_ON_DUE", True, admin)
    assert clock.run(late)["overdue"] == 1
    assert clock.run(late)["overdue"] == 0
    # a returned application waits for the applicant: no warnings
    Application.objects.filter(pk=app.pk).update(state=S.RETURNED)
    EventLog.objects.filter(code="application.decision_warning").delete()
    assert clock.run(today)["warned"] == 0


def test_a_missed_day_does_not_lose_the_warning(world):
    from apps.core import calendar

    app = counter_app(world)
    today = timezone.localdate()
    due = calendar.add_working_days(today, 6)  # the 7-day day was missed: 6 working days left
    Application.objects.filter(pk=app.pk).update(
        state=S.AWAITING_FINAL_APPROVAL, formally_received_on=today, legal_due_on=due
    )
    assert clock.run(today)["warned"] == 1
    sent = EventLog.objects.get(code="application.decision_warning")
    assert sent.payload["days_left"] == 6 and sent.payload["threshold"] == 7
    assert clock.run(today)["warned"] == 0  # the 7-day warning is not sent again
    # the next threshold (5) still fires when it is reached
    assert clock.run(calendar.add_working_days(today, 1))["warned"] == 1
    assert EventLog.objects.filter(code="application.decision_warning").count() == 2
    app.refresh_from_db()
    assert app.decision_warned_days == 5
    # no warning after the due date: that is the overdue alarm's day
    assert clock.run(due + timedelta(days=3))["warned"] == 0


def test_the_in_review_notice_is_sent_once(world):
    from apps.workflow.approvals import _enter_review

    app = counter_app(world)
    _enter_review(app, world.actor)
    _enter_review(app, world.actor)
    assert EventLog.objects.filter(code="application.in_review").count() == 1
    app.refresh_from_db()
    assert app.review_notified is True


def test_the_checks_are_stored_at_submit(world):
    app = counter_app(world)
    results = {r.code: r.status for r in CheckResult.objects.filter(application=app)}
    assert set(results) == {
        "AGE",
        "NID_LIMIT",
        "CHASSIS_FREE",
        "DUPLICATE",
        "NID_MOCK",
        "DOC_QUALITY",
        "CHASSIS_NOT_IN_MASTER",  # X16: PASS for a chassis picked from the master
    }
    assert results["CHASSIS_NOT_IN_MASTER"] == "PASS"
    assert results["AGE"] == "PASS" and results["DUPLICATE"] == "PASS"
    # the chassis this submit has just reserved is free for it (found by the manual walk)
    assert results["CHASSIS_FREE"] == "PASS"
    assert results["NID_MOCK"] in ("WARN", "PASS")  # not verified yet in this world


def test_a_later_request_has_its_own_number_and_links_to_the_original(world, admin):
    from apps.workflow import requests

    app = simulation.run_to_end(counter_app(world), payer=world.actor, officer=admin)
    assert app.application_no.startswith("APP-") and app.kind == "NEW_REGISTRATION"
    from apps.fleet.models import Registration

    reg = Registration.objects.get(pk=app.registration_id)
    req = requests.create_request(
        actor=admin,
        registration=reg,
        type="DUPLICATE_PLATE",
        data={"reason": "LOST", "gd_number": "GD-1"},
    )
    assert req.application_no.startswith("DPL-") and req.kind == "DUPLICATE_PLATE"
    assert req.root_application_id == app.pk
    assert req.state not in (S.DRAFT, "SUBMITTED")
    # the officer sees what they are approving: why, and the police GD (found by the manual walk)
    from apps.workflow import service_view

    shown = {r["key"]: r["after"] for r in service_view.describe(req, staff=True)["rows"]}
    assert shown == {"reason": "LOST", "gd_number": "GD-1"}


def test_seed_policies_replaces_an_old_new_registration_chain_as_a_new_version():
    from apps.workflow.models import ApprovalPolicy

    call_command("seed_policies", verbosity=0)  # nothing new: already the stage chain
    active = ApprovalPolicy.objects.filter(application_type="NEW", is_active=True)
    assert active.count() == 1 and active.get().steps.filter(stage_kind="PAYMENT").count() == 3


# ------------------------------------------------------------------ review fixes (W5.1)


def test_a_failure_after_payment_never_undoes_the_payment_and_can_be_retried(
    world, admin, monkeypatch
):
    from apps.finance import invoices
    from apps.finance.models import Invoice

    app = counter_app(world)
    step = simulation.active_step(app)

    def boom(**kwargs):
        raise RuntimeError("next stage broke")

    monkeypatch.setattr(engine, "activate_next_steps", boom)
    invoices.mock_pay(actor=world.actor, invoice_id=step.invoice_id)
    assert Invoice.objects.get(pk=step.invoice_id).status == "PAID"  # the money stays recorded
    step.refresh_from_db()
    app.refresh_from_db()
    assert step.status == "ACTIVE" and app.state == S.FITNESS_FEE_DUE  # the stage work rolled back
    failed = EventLog.objects.get(code="application.stage_resume_failed")
    assert failed.payload["application_id"] == str(app.pk)
    monkeypatch.undo()
    with transaction.atomic():
        assert engine.resume_payment_step(step_id=step.pk) is True  # the retry
    app.refresh_from_db()
    assert app.state == S.FITNESS_FEE_PAID and simulation.active_step(app).code == "BOOKING"
    with transaction.atomic():
        assert engine.resume_payment_step(step_id=step.pk) is False  # only once


def test_status_changes_steps_checks_and_the_clock_are_audited(world, admin):
    from apps.core.models import AuditLog
    from apps.finance import invoices

    app = counter_app(world)
    checks = AuditLog.objects.get(entity="workflow.check_result", entity_id=str(app.pk))
    assert checks.after["checks"]["AGE"] == "PASS" and checks.actor_type == "SYSTEM"
    step = simulation.active_step(app)
    invoices.mock_pay(actor=world.actor, invoice_id=step.invoice_id)
    moves = AuditLog.objects.filter(entity="workflow.application_status", entity_id=str(app.pk))
    paid = moves.get(after__state=S.FITNESS_FEE_PAID)
    assert paid.before == {"state": S.FITNESS_FEE_DUE} and paid.after["step"] == "FITNESS_FEE"
    assert AuditLog.objects.filter(
        entity="workflow.application_step", entity_id=str(step.pk), after__status="DONE"
    ).exists()
    # every status in the history has its audit row
    assert moves.count() == ApplicationStatus.objects.filter(application=app).count()
    app = simulation.run_to_end(app, payer=world.actor, officer=admin, stop_at=("VERIFICATION",))
    clock_row = AuditLog.objects.get(
        entity="workflow.application", entity_id=str(app.pk), after__has_key="legal_due_on"
    )
    assert clock_row.after["legal_due_on"] == app.legal_due_on.isoformat()


def test_the_payment_step_takes_a_paid_invoice_of_its_fee_before_an_unpaid_one(world, admin):
    from apps.finance import invoices
    from apps.finance.enums import InvoiceKind

    app = counter_app(world)
    step = simulation.active_step(app)
    unpaid_old = step.invoice

    def fitness_invoice():
        return invoices.create_invoice(
            actor=world.actor,
            kind=InvoiceKind.FITNESS,
            lines=[("FITNESS", 1)],
            payer_person=app.applicant_person,
            application=app,
        )

    paid = fitness_invoice()
    invoices.mock_pay(actor=world.actor, invoice_id=paid.pk)  # not the step's: nothing moves
    unpaid_new = fitness_invoice()  # the newest, but unpaid
    chosen = engine.payment_invoice(app, step, world.actor)
    assert chosen.pk == paid.pk and chosen.pk not in (unpaid_old.pk, unpaid_new.pk)


def test_the_clock_counts_from_the_day_the_registration_fee_was_paid_not_from_submit(
    world, admin, object_store
):
    import time_machine

    from apps.core import calendar, rules

    with time_machine.travel("2026-12-01 10:00 +06:00", tick=False):
        app = counter_app(world)  # the form is bought and Form-1 submitted today
        assert app.formally_received_on is None  # no registration fee yet: the clock is off
    with time_machine.travel("2026-12-20 10:00 +06:00", tick=False):
        app = simulation.run_to_end(
            app, payer=world.actor, officer=admin, stop_at=("VERIFICATION",)
        )
    paid_day = timezone.localdate(app.invoices.get(lines__code__startswith="REG_").paid_at)
    assert str(paid_day) == "2026-12-20"
    assert app.formally_received_on == paid_day  # not the submission day (2026-12-01)
    assert app.legal_due_on == calendar.add_working_days(
        paid_day, rules.int_("DECISION_SLA_WD", paid_day)
    )


def test_a_failed_inspection_keeps_the_chain_for_a_re_inspection_and_the_applicant_may_withdraw(
    world, admin, person
):
    from apps.core.models import AuditLog
    from apps.fleet.models import ChassisMaster
    from apps.workflow import approvals
    from apps.workflow.models import ApprovalTask

    inspector = person("police_inspector")
    app = simulation.advance(counter_app(world), world.actor)
    task = ApprovalTask.objects.get(application=app, status="PENDING", step__code="INSPECTION")
    approvals.reject(
        actor=inspector,
        task=task,
        reason_bn="হর্ন সীমার বেশি " * 2,
        reason_en="The horn is louder than the limit allows.",
    )
    app.refresh_from_db()
    assert app.state == S.FITNESS_FAILED and app.decision == ""  # not the DSCC decision
    assert app.rejection_notice_due_on is None  # no rejection letter
    assert app.restart_step_no == task.step.step_no
    later = app.workflow_steps.filter(step_no__gte=task.step.step_no)
    assert set(later.values_list("status", flat=True)) == {"PENDING"}  # nothing cancelled
    assert EventLog.objects.filter(code="application.fitness_failed").exists()
    assert AuditLog.objects.filter(
        entity="workflow.application_status", entity_id=str(app.pk), after__state=S.FITNESS_FAILED
    ).exists()
    # the applicant may give up: the chassis and the NID-limit slot are freed
    from apps.citizen.services import WITHDRAWABLE

    services.withdraw_draft(
        actor=world.actor, application=app, reason="gave up", allowed=WITHDRAWABLE
    )
    app.refresh_from_db()
    assert app.state == S.WITHDRAWN
    assert not ChassisMaster.objects.filter(reserved_by_application_id=app.pk).exists()


def test_one_check_that_needs_a_look_keeps_the_verification_step(world, admin):
    _set("STRAIGHT_THROUGH_TO_CRO", True, admin)
    app = counter_app(world)
    CheckResult.objects.filter(application=app).update(status="PASS")
    CheckResult.objects.filter(application=app, code="NID_MOCK").update(status="WARN")
    app = simulation.run_to_end(
        app, payer=world.actor, officer=admin, stop_at=("VERIFICATION", "FINAL_APPROVAL")
    )
    assert simulation.active_step(app).code == "VERIFICATION"


def test_the_staff_tracker_is_zone_scoped(world, admin, person):
    from rest_framework.test import APIClient

    from apps.fleet.tests.factories import make_zone

    app = counter_app(world)
    url = f"/api/v1/workflow/applications/{app.pk}/tracker/"
    inside, outside = APIClient(), APIClient()
    inside.force_authenticate(person("officer"))
    outside.force_authenticate(person("officer", zone=make_zone("Z1", "ক", "KA")))
    assert inside.get(url).status_code == 200
    assert outside.get(url).status_code == 404
