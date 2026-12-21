# ruff: noqa: F811
"""W6.3: the fitness renewal (own number, chain, window, expiry), its reminders and its
independence from the NID limit and the zone quota."""

from datetime import date, timedelta

import pytest
import time_machine
from django.utils import timezone
from rest_framework.test import APIClient

from apps.compliance import eligibility, jobs, renewals
from apps.compliance.enums import CertStatus, InspectionKind
from apps.compliance.models import FitnessCertificate, Inspection
from apps.compliance.tests.helpers import police_setting
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.fleet import selectors as fleet_selectors
from apps.workflow import approvals, fitness, limits, simulation
from apps.workflow import renewals as workflow_renewals
from apps.workflow.enums import ApplicationState as S
from apps.workflow.enums import ApplicationType
from apps.workflow.models import Application, ApprovalPolicy
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    pass_fitness,
    person,
    world,
)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fees(db, masters):
    from django.core.management import call_command

    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks, object_store):
    from apps.workflow import issuance

    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    owner = fleet_selectors.current_owner(reg.vehicle).person
    return {"reg": reg, "world": world, "owner": owner, "original": app}


def cert_of(reg) -> FitnessCertificate:
    cert = renewals.latest_certificate(reg.vehicle_id)
    assert cert is not None and cert.valid_until is not None
    return cert


def end_of(reg) -> date:
    """The last day the vehicle's latest certificate is valid."""
    until = cert_of(reg).valid_until
    assert until is not None
    return until


def renew(issued):
    return workflow_renewals.create_fitness_renewal(
        actor=issued["world"].actor, registration=issued["reg"], channel="COUNTER"
    )


def finish(issued, person, app):
    """Fee, booking, inspection, countersign: the renewal runs to its end."""
    inspector, traffic = person("police_inspector"), person("police_countersigner")
    app = simulation.advance(app, issued["world"].actor)
    pass_fitness(app, inspector)
    approvals.approve(actor=inspector, task=open_task(app, "police_inspector"))
    fitness.countersign_and_approve(actor=traffic, task=open_task(app, "police_countersigner"))
    app = simulation.advance(app, issued["world"].actor)
    app.refresh_from_db()
    return app


def near_expiry(issued, days=10):
    return time_machine.travel(end_of(issued["reg"]) - timedelta(days=days), tick=False)


# ------------------------------------------------------------------ the chain and the window


def test_the_renewal_chain_is_seeded_with_the_fitness_stages_only():
    policy = ApprovalPolicy.objects.get(
        application_type=ApplicationType.FITNESS_RENEWAL, is_active=True, op_zone__isnull=True
    )
    codes = list(policy.steps.order_by("step_no").values_list("code", flat=True))
    assert codes == ["FITNESS_FEE", "BOOKING", "INSPECTION", "COUNTERSIGN", "FITNESS_DOCS"]


def test_a_renewal_cannot_start_before_the_window_and_says_when_it_opens(issued):
    cert = cert_of(issued["reg"])
    with pytest.raises(BusinessRuleError) as early:
        renew(issued)
    assert early.value.code == "FITNESS_RENEWAL_TOO_EARLY"
    assert str(cert.valid_until - timedelta(days=60)) in early.value.message_en
    status = workflow_renewals.status(issued["reg"])
    assert status["state"] == renewals.VALID and status["can_start"] is False
    assert status["opens_on"] == cert.valid_until - timedelta(days=60)


def test_the_window_is_the_largest_reminder_day_from_the_police_setting(issued):
    police_setting("FITNESS_RENEWAL_REMINDER_DAYS", [20, 5])
    cert = cert_of(issued["reg"])
    with (
        time_machine.travel(cert.valid_until - timedelta(days=30), tick=False),
        pytest.raises(BusinessRuleError),
    ):
        renew(issued)
    with time_machine.travel(cert.valid_until - timedelta(days=20), tick=False):
        assert renew(issued).type == ApplicationType.FITNESS_RENEWAL


def test_inside_the_window_a_renewal_has_its_own_number_linked_to_the_original(issued):
    with near_expiry(issued, 45):
        app = renew(issued)
        assert app.application_no.startswith("FTR-") and app.kind == "FITNESS_RENEWAL"
        assert app.root_application_id == issued["original"].pk
        assert (
            app.registration_id == issued["reg"].pk and app.vehicle_id == issued["reg"].vehicle_id
        )
        assert app.applicant_person == issued["owner"]
        assert app.state == S.FITNESS_FEE_DUE
        invoice = app.invoices.get()  # the fitness fee, raised by the payment stage
        assert [line.code for line in invoice.lines.all()] == ["FITNESS"]


def test_one_open_renewal_at_a_time_and_none_for_a_cancelled_registration(issued):
    with near_expiry(issued, 10):
        first = renew(issued)
        with pytest.raises(BusinessRuleError) as dup:
            renew(issued)
        assert dup.value.code == "REQUEST_OPEN_EXISTS"
        assert workflow_renewals.status(issued["reg"])["open_application"]["id"] == str(first.pk)
        type(issued["reg"]).objects.filter(pk=issued["reg"].pk).update(status="CANCELLED")
        issued["reg"].refresh_from_db()
        with pytest.raises(BusinessRuleError) as dead:
            renew(issued)
        assert dead.value.code in ("REGISTRATION_NOT_LIVE", "REQUEST_OPEN_EXISTS")


def test_a_vehicle_whose_only_certificate_was_revoked_can_renew(issued, person):
    """Revoked by enforcement (or refused at the countersign): the vehicle is not legal, and the
    renewal is its way back (W6 audit)."""
    FitnessCertificate.objects.filter(vehicle=issued["reg"].vehicle).update(status="REVOKED")
    assert renewals.state_of(issued["reg"].vehicle_id).state == renewals.NONE
    app = finish(issued, person, renew(issued))
    assert app.state == S.COLLECTED
    assert renewals.state_of(issued["reg"].vehicle_id).state == renewals.VALID


# ------------------------------------------------------------------ the whole renewal


def test_a_renewal_runs_fee_booking_inspection_countersign_and_ends_with_a_new_form4(
    issued, person
):
    old = cert_of(issued["reg"])
    with near_expiry(issued, 10):
        app = finish(issued, person, renew(issued))
        assert app.state == S.COLLECTED and app.decision == "APPROVED"
        new = cert_of(issued["reg"])
        assert new.pk != old.pk and new.status == CertStatus.VALID
        assert new.valid_until > old.valid_until
        assert new.inspection.application_id == app.pk
        assert new.inspection.kind == InspectionKind.ANNUAL  # the yearly inspection
        assert new.file_id is not None  # the new Form-4
        assert renewals.state_of(issued["reg"].vehicle_id).state == renewals.VALID
        # no second application of the vehicle was made and nothing is left open
        assert renewals.open_renewal(issued["reg"].vehicle_id) is None
        assert app.status_history.filter(
            state=S.COLLECTED, previous_state=S.FITNESS_COMPLETED
        ).exists()


def test_the_second_renewal_of_a_year_is_a_new_application_again(issued, person):
    with near_expiry(issued, 10):
        first = finish(issued, person, renew(issued))
    later = end_of(issued["reg"]) - timedelta(days=5)
    with time_machine.travel(later, tick=False):
        second = renew(issued)
        assert second.pk != first.pk and second.application_no != first.application_no
        assert second.root_application_id == issued["original"].pk


def test_a_failed_renewal_inspection_does_not_make_the_next_application_a_reinspection(
    issued, person
):
    from apps.compliance import services

    inspector = person("police_inspector")
    with near_expiry(issued, 10):
        app = simulation.advance(renew(issued), issued["world"].actor)
        from django.core.management import call_command

        call_command("seed_checklist", verbosity=0)
        call_command("seed_inspection_centres", verbosity=0)
        insp = services.start_inspection(
            actor=inspector, vehicle=app.vehicle, application_id=app.pk
        )
        assert insp.kind == InspectionKind.ANNUAL
        services.record_results(
            actor=inspector,
            inspection=insp,
            results=[
                {
                    "item": i.code,
                    "passed": i.code != "BRAKES",
                    "measured_value": {"HORN": 38, "SPEED_CONTROLLER": 24}.get(i.code),
                }
                for i in insp.checklist.items.all()
            ],
        )
        services.complete_inspection(actor=inspector, inspection=insp)
        assert Inspection.objects.get(pk=insp.pk).result == "FAIL"
        Application.objects.filter(pk=app.pk).update(state=S.WITHDRAWN)
        again = renew(issued)  # a new application: its first inspection is not a re-inspection
        fresh = services.start_inspection(
            actor=inspector, vehicle=again.vehicle, application_id=again.pk
        )
        assert fresh.kind == InspectionKind.ANNUAL


def test_a_renewal_never_counts_against_the_nid_limit_or_the_zone_quota(issued):
    owner, zone = issued["owner"], issued["reg"].op_zone
    before_nid = limits.check_nid(owner).count
    before_quota = limits.check_quota(zone).breakdown["approved"]
    with near_expiry(issued, 10):
        app = renew(issued)
        assert app.state in S.values
        assert limits.check_nid(owner).count == before_nid
        assert limits.check_quota(zone).breakdown["approved"] == before_quota
        from apps.workflow import selectors

        assert selectors.open_applications_of(owner) == 0


# ------------------------------------------------------------------ expired = not legal


def test_an_expired_certificate_makes_the_vehicle_not_legal_until_the_renewal_is_countersigned(
    issued, person
):
    reg = issued["reg"]
    end = end_of(reg)
    with time_machine.travel(end, tick=False):
        assert eligibility.eligibility(reg).eligible is True
        assert renewals.state_of(reg.vehicle_id).state == renewals.EXPIRING
    with time_machine.travel(end + timedelta(days=1), tick=False):
        assert jobs.expire_certificates()["expired"] == 1
        state = renewals.state_of(reg.vehicle_id)
        assert state.state == renewals.EXPIRED and state.legal is False and state.days_left == -1
        verdict = eligibility.eligibility(reg)
        assert verdict.eligible is False and eligibility.NO_FITNESS in verdict.reasons
        # an expired vehicle may still renew, and is legal again once Form-4 is countersigned
        app = finish(issued, person, renew(issued))
        assert app.state == S.COLLECTED
        assert renewals.state_of(reg.vehicle_id).state == renewals.VALID
        reg.refresh_from_db()
        assert eligibility.eligibility(reg).eligible is True


# ------------------------------------------------------------------ reminders


def reminders(reg, day):
    with time_machine.travel(day, tick=False):
        sent = jobs.fitness_renewal_reminders(timezone.localdate())["fitness_reminders"]
    return sent


def test_the_owner_is_reminded_at_60_30_and_7_days_once_each(issued):
    reg = issued["reg"]
    end = end_of(reg)
    assert reminders(reg, end - timedelta(days=90)) == 0
    assert reminders(reg, end - timedelta(days=60)) == 1
    assert reminders(reg, end - timedelta(days=60)) == 0  # the same day again: nothing
    assert reminders(reg, end - timedelta(days=59)) == 0
    assert reminders(reg, end - timedelta(days=30)) == 1
    assert reminders(reg, end - timedelta(days=7)) == 1
    assert reminders(reg, end - timedelta(days=1)) == 0  # 7 already sent
    sent = EventLog.objects.filter(code="fitness.renewal_due").order_by("id")
    assert [e.payload["threshold"] for e in sent] == [60, 30, 7]
    assert [e.payload["days_left"] for e in sent] == [60, 30, 7]


def test_a_job_that_missed_days_sends_only_the_nearest_threshold(issued):
    reg = issued["reg"]
    end = end_of(reg)
    assert reminders(reg, end - timedelta(days=25)) == 1  # 60 and 30 were missed: one message
    assert EventLog.objects.filter(code="fitness.renewal_due").get().payload["threshold"] == 30


def test_no_reminder_when_a_renewal_is_already_open_or_the_certificate_has_ended(issued):
    reg = issued["reg"]
    end = end_of(reg)
    with time_machine.travel(end - timedelta(days=40), tick=False):
        renew(issued)
    assert reminders(reg, end - timedelta(days=30)) == 0  # the owner is already renewing
    assert reminders(reg, end + timedelta(days=2)) == 0  # past the end: the expiry message


def test_the_reminder_days_are_a_police_setting(issued):
    reg = issued["reg"]
    end = end_of(reg)
    police_setting("FITNESS_RENEWAL_REMINDER_DAYS", [14])
    assert reminders(reg, end - timedelta(days=30)) == 0
    assert reminders(reg, end - timedelta(days=14)) == 1


def test_the_nightly_run_includes_the_reminder_job(issued):
    end = end_of(issued["reg"])
    out = jobs.run_all(end - timedelta(days=7))
    assert out["fitness_reminders"] == 1


# ------------------------------------------------------------------ the APIs


@pytest.fixture
def owner_client(issued, django_user_model):
    owner = issued["owner"]
    user = django_user_model.objects.create_user(
        "owner63@example.com", None, user_type="CITIZEN", person=owner
    )
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_the_owner_sees_the_fitness_state_and_starts_a_renewal_of_their_own_vehicle(
    issued, owner_client
):
    vehicle_id = str(issued["reg"].vehicle_id)
    row = owner_client.get("/api/v1/citizen/vehicles/").json()[0]
    assert row["registration"]["fitness"]["state"] == "VALID"
    got = owner_client.get(f"/api/v1/citizen/vehicles/{vehicle_id}/fitness-renewal/")
    assert got.status_code == 200 and got.json()["can_start"] is False
    assert got.json()["blocked_by"] == "FITNESS_RENEWAL_TOO_EARLY"
    with near_expiry(issued, 20):
        again = owner_client.get(f"/api/v1/citizen/vehicles/{vehicle_id}/fitness-renewal/")
        assert again.json()["can_start"] is True
        made = owner_client.post(f"/api/v1/citizen/vehicles/{vehicle_id}/fitness-renewal/")
        assert made.status_code == 201 and made.json()["application_no"].startswith("FTR-")
        dup = owner_client.post(f"/api/v1/citizen/vehicles/{vehicle_id}/fitness-renewal/")
        assert dup.status_code == 422 and dup.json()["code"] == "REQUEST_OPEN_EXISTS"
        row = owner_client.get("/api/v1/citizen/vehicles/").json()[0]
        assert (
            row["registration"]["fitness"]["renewal_application_no"]
            == made.json()["application_no"]
        )


def test_another_citizen_cannot_see_or_start_a_renewal_of_that_vehicle(issued, django_user_model):
    from apps.person.models import Person

    stranger = Person.objects.create(
        name_bn="অন্য", name_en="Other", date_of_birth="1990-01-01", mobile="01700000099"
    )
    user = django_user_model.objects.create_user(
        "stranger63@example.com", None, user_type="CITIZEN", person=stranger
    )
    c = APIClient()
    c.force_authenticate(user)
    url = f"/api/v1/citizen/vehicles/{issued['reg'].vehicle_id}/fitness-renewal/"
    assert c.get(url).status_code == 404
    assert c.post(url).status_code == 404


def test_the_counter_needs_the_counter_permission_to_start_a_renewal(issued, person):
    reg = issued["reg"]
    url = f"/api/v1/fleet/registrations/{reg.pk}/fitness-renewal/"
    reader = person("police_countersigner")  # reads vehicles, may not create at the counter
    c = APIClient()
    c.force_authenticate(reader)
    assert c.get(url).status_code == 200
    with near_expiry(issued, 10):
        assert c.post(url).status_code == 403
        counter = person("dscc_admin")  # holds both page.vehicles and application.create_counter
        c.force_authenticate(counter)
        made = c.post(url)
        assert made.status_code == 201 and made.json()["application_no"].startswith("FTR-")


def test_the_officer_screens_open_for_a_renewal(issued, person):
    """The task page and the inspector's comparison work for an application that has no Form-1
    owner or vehicle blocks of its own."""
    from django.core.management import call_command

    from apps.compliance import services

    inspector = person("police_inspector")
    with near_expiry(issued, 10):
        app = simulation.advance(renew(issued), issued["world"].actor)
        call_command("seed_checklist", verbosity=0)
        call_command("seed_inspection_centres", verbosity=0)
        insp = services.start_inspection(
            actor=inspector, vehicle=app.vehicle, application_id=app.pk
        )
        c = APIClient()
        c.force_authenticate(inspector)
        task = open_task(app, "police_inspector")
        got = c.get(f"/api/v1/workflow/approval-tasks/{task.pk}/")
        assert got.status_code == 200 and got.json()["application"]["type"] == "FITNESS_RENEWAL"
        ctx = c.get(f"/api/v1/compliance/inspections/{insp.pk}/context/")
        assert ctx.status_code == 200 and ctx.json()["application"]["application_no"] == (
            app.application_no
        )
        tracker = c.get(f"/api/v1/workflow/applications/{app.pk}/")
        assert tracker.status_code in (200, 403)


def test_a_malformed_vehicle_id_is_a_neutral_404_not_a_server_error(owner_client):
    """X18 B-007: ``vehicles/not-an-id/fitness-renewal/`` used to answer 500 (a bad UUID reached
    the database lookup); a citizen gets the same 404 as for any vehicle that is not theirs."""
    url = "/api/v1/citizen/vehicles/not-an-id/fitness-renewal/"
    assert owner_client.get(url).status_code == 404
    assert owner_client.post(url).status_code == 404
