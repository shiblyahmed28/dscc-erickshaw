# ruff: noqa: F811
"""P3.5: per-NID limit (WARN/BLOCK), zone quota, locks at issuance."""

import threading
from datetime import date

import pytest
from django.db import connection

from apps.core import events, pii, rules
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog, RegulatoryRule
from apps.fleet.enums import RegistrationStatus
from apps.fleet.models import Registration, VehicleOwnership, open_period
from apps.fleet.tests.factories import make_row_vehicle
from apps.person import nid_limits
from apps.person import selectors as person_selectors
from apps.person.models import OwnerProfile, Person
from apps.workflow import approvals, gates, issuance, limits, services
from apps.workflow.models import Application
from apps.workflow.tests.factories import approve_garage
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    submitted,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from integrations.intercc import mock as intercc

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _intercc_clean():
    intercc.reset()
    yield
    intercc.reset()


def set_mode(mode: str, limit: int = 5) -> None:
    RegulatoryRule.objects.filter(code="MAX_REG_PER_NID", effective_to__isnull=True).update(
        value={"limit": limit, "mode": mode}
    )
    rules.bump_version()


def owner_of(world, nid_suffix="1"):
    owner = Person.objects.create(
        name_bn="মালিক", name_en="OWNER", date_of_birth=date(1985, 1, 1), gender="MALE",
        nid_hash=f"hash-{nid_suffix}", nid_last4="4417",
        nid_encrypted=pii.encrypt("1987654324417"),
    )  # fmt: skip
    OwnerProfile.objects.create(person=owner, owner_no=f"OWN-T-{nid_suffix}")
    return owner


_serial = iter(range(1, 10_000))


def register(owner, zone, *, status=RegistrationStatus.ACTIVE):
    """A live registration of a vehicle the person owns (set up directly, no application)."""
    n = next(_serial)
    vehicle = make_row_vehicle(op_zone=zone)
    VehicleOwnership.objects.create(
        vehicle=vehicle, person=owner, period=open_period(), acquired_by="NEW",
    )  # fmt: skip
    return Registration.objects.create(
        registration_no=f"DSCC-ER-T-{n:06d}", vehicle=vehicle, owner_person=owner, op_zone=zone,
        area_code_bn=f"T{n}", area_code_en=f"T{n}", plate_serial=n,
        plate_no_bn=f"bn-{n}", plate_no_en=f"en-{n}", first_registered_on=date.today(),
        valid_from=date.today(), valid_until=date(2038, 1, 1), economic_life_end=date(2038, 1, 1),
        status=status,
    )  # fmt: skip


def app_row(owner, zone, state):
    n = next(_serial)
    return Application.objects.create(
        application_no=f"APP-T-{n:06d}", type="NEW", state=state, applicant_person=owner,
        op_zone=zone,
    )  # fmt: skip


# ------------------------------------------------------------------ the count


def test_every_component_of_the_count_is_reported(world):
    owner = owner_of(world)
    register(owner, world.zone)
    register(owner, world.zone, status=RegistrationStatus.SUSPENDED)
    register(owner, world.zone, status=RegistrationStatus.CANCELLED)  # does not count
    app_row(owner, world.zone, "REGISTERED")
    app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    app_row(owner, world.zone, "RETURNED")
    app_row(owner, world.zone, "REJECTED")  # does not count
    app_row(owner, world.zone, "READY_FOR_COLLECTION")  # counted through its registration, not here
    owner.owner_profile.declared_regs_other_cc = 1
    owner.owner_profile.save()
    intercc.set_count(nid_limits.national_hash(owner), 2)  # X2.6: the hub knows the national hash
    check = limits.check_nid(owner)
    assert check.breakdown == {
        "registered": 2,
        "approved": 1,
        "open": 2,
        "declared": 1,
        "other_cc": 2,
    }
    assert check.count == 8 and check.limit == 5 and check.exceeds
    # the meter shown on profiles uses the same definition
    assert person_selectors.nid_registration_count(owner) == check.count


def test_the_application_being_checked_is_not_counted_against_itself(world):
    owner = owner_of(world)
    mine = app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    assert limits.check_nid(owner).breakdown["open"] == 1
    assert limits.check_nid(owner, exclude_application=mine).breakdown["open"] == 0


def test_the_boundary_is_count_plus_one_above_the_limit(world):
    owner = owner_of(world)
    for _ in range(4):
        register(owner, world.zone)
    four = limits.check_nid(owner)
    assert four.count == 4 and not four.exceeds  # a fifth is allowed
    register(owner, world.zone)
    five = limits.check_nid(owner)
    assert five.count == 5 and five.exceeds  # a sixth is not


def test_registered_only_ignores_applications(world):
    owner = owner_of(world)
    register(owner, world.zone)
    app_row(owner, world.zone, "REGISTERED")
    app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    assert limits.check_nid(owner, registered_only=True).count == 1
    assert limits.check_nid(owner).count == 3


def test_warn_and_block_follow_the_rule_at_the_time_of_the_check(world):
    owner = owner_of(world)
    for _ in range(5):
        register(owner, world.zone)
    assert limits.check_nid(owner).warns and not limits.check_nid(owner).blocks
    set_mode("BLOCK")
    assert limits.check_nid(owner).blocks and not limits.check_nid(owner).warns
    set_mode("BLOCK", limit=6)  # a changed limit applies at once
    assert not limits.check_nid(owner).exceeds


def test_quota_counts_registrations_and_approved_applications_and_none_means_unlimited(world):
    owner = owner_of(world)
    register(owner, world.zone)
    app_row(owner, world.zone, "REGISTERED")
    app_row(
        owner, world.zone, "UNDER_DSCC_VERIFICATION"
    )  # open but not approved: not part of the quota
    assert limits.check_quota(world.zone).full is False  # no quota set
    world.zone.quota = 2
    world.zone.save()
    quota = limits.check_quota(world.zone)
    assert (quota.used, quota.quota, quota.full) == (2, 2, True)
    assert limits.check_quota(world.zone, registered_only=True).full is False  # 1 + 1 <= 2


# ------------------------------------------------------------------ submission


def full_owner(world, n=5):
    owner = owner_of(world, "full")
    for _ in range(n):
        register(owner, world.zone)
    return owner


def submit_for(world, owner):
    filled = world.fill(world.draft(), owner={"mode": "existing", "person_id": str(owner.pk)})
    return services.submit_application(actor=world.actor, application=filled)


def test_warn_submits_with_a_flag_and_an_event(world):
    owner = full_owner(world)
    app = submit_for(world, owner)
    # submitted, not refused: no fee is seeded here, so the fitness-fee stage had nothing to take
    # and the application waits for the booking
    assert app.state == "FITNESS_FEE_PAID" and "OVER_NID_LIMIT" in app.flags
    event = EventLog.objects.filter(code="nid_limit.flagged").latest("id")
    assert event.payload["count"] == 5 and event.payload["limit"] == 5
    assert event.payload["breakdown"]["registered"] == 5


def test_block_refuses_the_submission_with_the_breakdown(world):
    owner = full_owner(world)
    set_mode("BLOCK")
    with pytest.raises(BusinessRuleError) as e:
        submit_for(world, owner)
    # the owner step already shows the problem, so the submission fails as an invalid step
    assert e.value.code in {"STEP_INVALID", "NID_LIMIT_EXCEEDED"}
    assert not Application.objects.filter(state="SUBMITTED", applicant_person=owner).exists()


def test_block_is_also_enforced_under_the_lock_at_submit_when_the_step_looked_fine(
    world, monkeypatch
):
    """A concurrent submission may fill the last place after the steps were validated: the check
    inside the transaction still refuses."""
    owner = full_owner(world)
    set_mode("BLOCK")
    filled = world.fill(world.draft(), owner={"mode": "existing", "person_id": str(owner.pk)})
    from types import SimpleNamespace

    stale = limits.NidCheck(0, 5, "BLOCK", {}, False)  # what the step saw before the race
    monkeypatch.setattr(
        "apps.workflow.steps.limits", SimpleNamespace(check_nid=lambda *a, **k: stale)
    )
    with pytest.raises(BusinessRuleError) as e:
        services.submit_application(actor=world.actor, application=filled)
    assert e.value.code == "NID_LIMIT_EXCEEDED" and e.value.data["breakdown"]["registered"] == 5
    assert "৫" in e.value.message_bn or "5/5" in e.value.message_en


# ------------------------------------------------------------------ final approval


def test_final_approval_needs_the_acknowledgement_under_warn_and_refuses_under_block(
    world, person, django_capture_on_commit_callbacks
):
    owner = owner_of(world, "ack")
    for _ in range(4):
        register(owner, world.zone)
    app, _ = approved_up_to_final(world, person, django_capture_on_commit_callbacks, owner)
    register(owner, world.zone)  # a fifth registration appears meanwhile: the sixth now exceeds
    approver = person("cro")
    task = open_task(app, "cro")
    with pytest.raises(BusinessRuleError) as e:  # WARN: no acknowledgement
        approvals.approve(actor=approver, task=task)
    assert e.value.code == "NID_LIMIT_ACK_REQUIRED"
    with pytest.raises(BusinessRuleError):  # acknowledged but no comment
        approvals.approve(actor=approver, task=task, limit_acknowledged=True)
    set_mode("BLOCK")
    with pytest.raises(BusinessRuleError) as blocked:
        approvals.approve(actor=approver, task=task, comment="ok", limit_acknowledged=True)
    assert blocked.value.code == "GATE_FAILED" and "NID_LIMIT_OK" in blocked.value.data["gates"]
    set_mode("WARN")
    done = approvals.approve(actor=approver, task=task, comment="reviewed", limit_acknowledged=True)
    assert done.status == "APPROVED" and done.limit_warning_acknowledged is True


def approved_up_to_final(world, person, callbacks, owner):
    """A NEW application of ``owner`` that has passed every step before the final one (W5.1:
    fees and booking, inspection, countersign, registration fee, DSCC verification)."""
    from apps.workflow import fitness, simulation
    from apps.workflow.tests.test_engine import pass_fitness

    r, i, t = (
        person("verification_officer"),
        person("police_inspector"),
        person("police_countersigner"),
    )
    with callbacks(execute=True):
        filled = world.fill(world.draft(), owner={"mode": "existing", "person_id": str(owner.pk)})
        app = approve_garage(services.submit_application(actor=world.actor, application=filled))
        app = simulation.advance(app, world.actor)
    verify_docs(app)
    with callbacks(execute=True):
        pass_fitness(app, i)
        approvals.approve(actor=i, task=open_task(app, "police_inspector"))
        fitness.countersign_and_approve(actor=t, task=open_task(app, "police_countersigner"))
        app = simulation.advance(app, world.actor)
        approvals.approve(actor=r, task=open_task(app, "verification_officer"))
    return app, owner


def test_a_full_zone_refuses_the_final_approval(world, person, django_capture_on_commit_callbacks):
    owner = owner_of(world, "q")
    app, _ = approved_up_to_final(world, person, django_capture_on_commit_callbacks, owner)
    register(owner_of(world, "other"), world.zone)
    world.zone.quota = 1
    world.zone.save()
    assert gates.quota_available(Application.objects.get(pk=app.pk)) is False
    with pytest.raises(BusinessRuleError) as e:
        approvals.approve(actor=person("cro"), task=open_task(app, "cro"))
    assert e.value.code == "GATE_FAILED" and "QUOTA_AVAILABLE" in e.value.data["gates"]
    world.zone.quota = 5
    world.zone.save()
    assert approvals.approve(actor=person("cro"), task=open_task(app, "cro")).status == "APPROVED"


# ------------------------------------------------------------------ issuance under locks


def test_issuance_rechecks_the_limit_and_the_quota_and_fails_safely(
    world, person, django_capture_on_commit_callbacks
):
    owner = owner_of(world, "iss")
    app, _ = approved(world, person, django_capture_on_commit_callbacks, owner=owner)
    for _ in range(5):
        register(owner, world.zone)  # five registrations appeared after the approval
    set_mode("BLOCK")
    with pytest.raises(BusinessRuleError) as e:
        issuance.issue_registration(application_id=app.pk)
    assert e.value.code == "NID_LIMIT_EXCEEDED"
    app.refresh_from_db()
    assert app.state == "REGISTERED" and app.registration_id is None
    assert issuance.issue_for_application(app.pk) is None
    failed = EventLog.objects.filter(code="issuance.failed").latest("id")
    assert failed.payload["error"] == "NID_LIMIT_EXCEEDED"
    set_mode("WARN")  # WARN lets issuance through (it was flagged and acknowledged earlier)
    assert issuance.issue_registration(application_id=app.pk) is not None


def test_issuance_refuses_when_the_zone_quota_is_used_up(
    world, person, django_capture_on_commit_callbacks
):
    owner = owner_of(world, "iq")
    app, _ = approved(world, person, django_capture_on_commit_callbacks, owner=owner)
    register(owner_of(world, "x"), world.zone)
    world.zone.quota = 1
    world.zone.save()
    with pytest.raises(BusinessRuleError) as e:
        issuance.issue_registration(application_id=app.pk)
    assert e.value.code == "QUOTA_FULL"
    app.refresh_from_db()
    assert app.state == "REGISTERED"


@pytest.mark.django_db(transaction=True)
def test_two_parallel_issuances_from_four_to_six_only_one_wins(
    world, person, django_capture_on_commit_callbacks
):
    owner = owner_of(world, "par")
    for _ in range(3):
        register(owner, world.zone)  # three registrations; two applications make five and six
    first, _ = approved(world, person, django_capture_on_commit_callbacks, owner=owner)
    second, _ = approved(world, person, django_capture_on_commit_callbacks, owner=owner)
    register(owner, world.zone)  # now four registered
    set_mode("BLOCK")
    events.unregister("registration.issued", issuance.on_registration_issued)
    outcome: list[str] = []

    def go(app_id):
        try:
            issuance.issue_registration(application_id=app_id)
            outcome.append("issued")
        except BusinessRuleError as exc:
            outcome.append(exc.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=go, args=(a.pk,)) for a in (first, second)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    events.subscriber("registration.issued", asynchronous=True)(issuance.on_registration_issued)
    assert sorted(outcome) == ["NID_LIMIT_EXCEEDED", "issued"]
    assert limits.check_nid(owner, registered_only=True).count == 5


# ------------------------------------------------------------------ nightly scan


def test_the_nightly_scan_flags_and_clears_owners_and_emits_one_event(world):
    from apps.person.selectors import search_persons
    from apps.workflow.tasks import nid_limit_scan

    owner = owner_of(world, "scan")
    for _ in range(6):
        register(owner, world.zone)
    quiet = owner_of(world, "quiet")
    register(quiet, world.zone)
    # X2.6 review: + "skipped" (owners not decided while the hub is down)
    assert nid_limit_scan() == {"checked": 2, "flagged": 1, "cleared": 0, "skipped": 0}
    owner.owner_profile.refresh_from_db()
    assert owner.owner_profile.over_limit_flag and owner.owner_profile.over_limit_flagged_at
    assert [p.pk for p in search_persons(over_limit=True)] == [owner.pk]
    first = EventLog.objects.filter(code="nid_limit.owner_flagged").count()
    assert first == 1
    assert nid_limit_scan() == {"checked": 2, "flagged": 0, "cleared": 0, "skipped": 0}
    assert EventLog.objects.filter(code="nid_limit.owner_flagged").count() == 1
    Registration.objects.filter(owner_person=owner).update(status="CANCELLED")
    assert nid_limit_scan()["cleared"] == 1
    owner.owner_profile.refresh_from_db()
    assert (
        not owner.owner_profile.over_limit_flag
        and owner.owner_profile.over_limit_flagged_at is None
    )
    assert list(search_persons(over_limit=True)) == []


def test_the_scan_is_on_the_beat_schedule_at_two_in_the_morning():
    from django.conf import settings

    entry = settings.CELERY_BEAT_SCHEDULE["workflow-nid-limit-scan"]
    assert entry["task"] == "workflow.nid_limit_scan"
    assert str(entry["schedule"].hour) == "{2}" and str(entry["schedule"].minute) == "{0}"
