# ruff: noqa: F811
"""W5.1: the new lifecycle — statuses, stage kinds, transitions, tracker, checks and the clock."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.workflow import clock, engine, services, simulation, transitions
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application, ApplicationStatus, ApplicationStep, CheckResult
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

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
    # the citizen sees the same steps without officer names, notes or the checks
    from apps.workflow import tracker

    mine = tracker.build(app, for_citizen=True)
    assert "checks" not in mine and "actor" not in mine["history"][0]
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
    CheckResult.objects.filter(application=app).update(status="PASS")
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
    ],
)
def test_the_transition_table(world, current, to, ok):
    app = world.draft()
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
    }
    assert results["AGE"] == "PASS" and results["DUPLICATE"] == "PASS"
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


def test_seed_policies_replaces_an_old_new_registration_chain_as_a_new_version():
    from apps.workflow.models import ApprovalPolicy

    call_command("seed_policies", verbosity=0)  # nothing new: already the stage chain
    active = ApprovalPolicy.objects.filter(application_type="NEW", is_active=True)
    assert active.count() == 1 and active.get().steps.filter(stage_kind="PAYMENT").count() == 3
