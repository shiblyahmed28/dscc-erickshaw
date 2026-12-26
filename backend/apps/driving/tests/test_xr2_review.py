"""XR-2: the review of X6.1, X6.2 and X6.3 — one regression test for every bug it fixed and for
every rule it found untested (docs/reports/review-XR-2.md).

Each bug test fails without its fix: the counter entry that left an application behind, the
under-age place, the exam booking that blocked the retake, the retake that stayed EXAM_FAILED,
the exam date taken on trust, the examiner scoped by one permission only, and the mapped old
driver card that gained four years.
"""

# ruff: noqa: F811 (the fixtures are imported from the other driving tests)
import json
from datetime import date, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.licensing.enums import AppointmentStatus
from apps.licensing.models import Licence
from apps.workflow import approvals, licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType

from .test_x61_api import applicant_body, form_body
from .test_x61_driving_licence import (  # noqa: F401
    applicant,
    officer,
    open_task,
    pay_learner_fee,
    submitted,
)
from .test_x62_exam import (  # noqa: F401
    centre,
    examiner,
    failing_run,
    passing_run,
    slot_of,
    with_permit,
)

pytestmark = pytest.mark.django_db
S = ApplicationState
T = ApplicationType
D = "/api/v1/driving/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def seeded(examiner):
    for cmd in ("seed_permissions", "seed_roles"):
        call_command(cmd, verbosity=0)
    return examiner


# ================================================================== X6.1


def test_a_refused_counter_form_leaves_nothing_behind(seeded):
    """X6.1 ★ review H1: the counter entry was three commits, not one.

    A bad blood group was refused (422) after the person and a FORM_OPEN application had been
    committed; the application held the person's DRIVING place, so the operator's corrected retry
    was refused by the per-NID limit."""
    from apps.person.models import Person
    from apps.workflow.models import Application

    c = api(seeded)
    who = applicant_body()
    bad = form_body()
    bad["personal"]["blood_group"] = "Z-"
    people = Person.objects.count()
    refused = c.post(
        D + "counter/applications/", {"applicant": who, "sections": bad}, format="json"
    )
    assert refused.status_code == 422, refused.content
    assert not Application.objects.filter(type=T.DRIVING_LICENCE).exists()
    assert Person.objects.count() == people

    retry = c.post(
        D + "counter/applications/", {"applicant": who, "sections": form_body()}, format="json"
    )
    assert retry.status_code == 201, retry.content


def test_the_verification_is_refused_to_a_role_that_is_not_the_verification_officer(
    officer, applicant, django_user_model, grant
):
    """X6.1: approve / return / reject belong to ``licence_verification_officer``; an officer
    without that role (even with the approval pages) gets ``TASK_NOT_ELIGIBLE``."""
    app = pay_learner_fee(submitted(officer, applicant), officer)
    other = django_user_model.objects.create_user(
        "x@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(other, "page.applications", "page.approvals")
    task = open_task(app)
    for act in (
        lambda: approvals.approve(actor=other, task=task, comment="ok"),
        lambda: approvals.reject(
            actor=other,
            task=task,
            reason_bn="কাগজপত্র অসম্পূর্ণ, আবেদন গ্রহণযোগ্য নয়",
            reason_en="The papers are incomplete; the application cannot be accepted",
        ),
        lambda: approvals.return_for_correction(actor=other, task=task, reason="no"),
    ):
        with pytest.raises(BusinessRuleError) as caught:
            act()
        assert caught.value.code == "TASK_NOT_ELIGIBLE"
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION


def test_a_resubmit_after_a_return_raises_no_second_learner_fee_and_checks_the_age_again(
    officer, applicant
):
    """X6.1 ★ review M2: the return → resubmit path keeps the one learner invoice, and the
    resubmit runs the age check again (the minimum age is raised in between)."""
    app = pay_learner_fee(submitted(officer, applicant), officer)
    approvals.return_for_correction(actor=officer, task=open_task(app), reason="unreadable")
    app.refresh_from_db()
    assert app.state == S.RETURNED

    from apps.person.models import Person

    born = applicant.date_of_birth
    # the register's date of birth is corrected to a child's while the application is returned
    Person.objects.filter(pk=applicant.pk).update(date_of_birth=date(2015, 5, 1))
    with pytest.raises(BusinessRuleError) as caught:
        approvals.resubmit(actor=officer, application=app)
    assert caught.value.code == "DL_TOO_YOUNG"

    Person.objects.filter(pk=applicant.pk).update(date_of_birth=born)
    approvals.resubmit(actor=officer, application=app)
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION
    learner = [inv for inv in app.invoices.all() if inv.lines.filter(code="DL_LEARNER").exists()]
    assert len(learner) == 1, [inv.pk for inv in learner]


def test_the_driving_limit_refusal_to_a_citizen_is_neutral(officer, django_user_model):
    """X6.1: the per-NID DRIVING limit refuses a citizen's second application, and the refusal
    names no count, no limit and no other application (REVISION_X §3)."""
    from apps.person.tests.factories import make_person

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    person = make_person(officer, date_of_birth=date(1990, 5, 1))
    citizen = django_user_model.objects.create_user(
        "dl-citizen@example.com", None, user_type="CITIZEN", person=person
    )
    licence_apps.create(actor=citizen, type=T.DRIVING_LICENCE, applicant=person)
    c = api(citizen)
    refused = c.post(
        "/api/v1/citizen/licence-applications/", {"type": T.DRIVING_LICENCE}, format="json"
    )
    assert refused.status_code in (409, 422), refused.content
    text = json.dumps(refused.json(), ensure_ascii=False)
    for leak in ("NID_LIMIT_EXCEEDED", "nid_count", "limit", "DLA-"):
        assert leak not in text, (leak, text)


# ================================================================== X6.2


def _fail_once(examiner, app, centre):
    """Book the exam for today, sit it and fail it.

    The slot starts at 10:00, so the clock is held at 08:00 of today: the sitting is booked
    whatever the hour the suite runs at (a slot in the past cannot be booked)."""
    from zoneinfo import ZoneInfo

    import time_machine

    from apps.driving import exam

    morning = timezone.datetime.combine(
        timezone.localdate(), timezone.datetime.min.time().replace(hour=8)
    ).replace(tzinfo=ZoneInfo("Asia/Dhaka"))
    with time_machine.travel(morning, tick=True):
        slot = slot_of(examiner, centre, day=timezone.localdate())
        booked = exam.book(actor=examiner, app=app, slot_id=slot.pk)
        run = failing_run(examiner, app, appointment=booked)
        exam.record_attempt(actor=examiner, app=app, run=run)
        booked.refresh_from_db()
    return booked


def test_a_retake_can_be_booked_after_a_failed_sitting(examiner, applicant, centre):
    """X6.2 review B1/B2: the failed sitting left its booking SCHEDULED, so the retake's booking
    was refused with ``APPOINTMENT_EXISTS``; and a retake booking left the application in
    EXAM_FAILED. The sitting's booking is now DONE and the retake is EXAM_SCHEDULED."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    first = _fail_once(examiner, app, centre)
    assert first.status == AppointmentStatus.DONE
    app.refresh_from_db()
    assert app.state == S.EXAM_FAILED

    setting.change_setting(actor=examiner, key="DL_RETAKE_WAIT_DAYS", value=0)
    again = exam.book(actor=examiner, app=app, slot_id=slot_of(examiner, centre).pk)
    app.refresh_from_db()
    assert again.status == AppointmentStatus.SCHEDULED
    assert app.state == S.EXAM_SCHEDULED
    assert exam.summary(app)["appointment"]["id"] == str(again.pk)


def test_a_cancelled_retake_puts_the_application_back_to_exam_failed(examiner, applicant, centre):
    """X6.2 review B2: a retake booking that is cancelled leaves no EXAM_SCHEDULED without a
    booking behind it."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    _fail_once(examiner, app, centre)
    setting.change_setting(actor=examiner, key="DL_RETAKE_WAIT_DAYS", value=0)
    exam.book(actor=examiner, app=app, slot_id=slot_of(examiner, centre).pk)
    exam.cancel_booking(actor=examiner, app=app, reason="the centre is closed")
    app.refresh_from_db()
    assert app.state == S.EXAM_FAILED


def test_the_exam_date_cannot_be_in_the_future_or_before_the_permit(examiner, applicant):
    """X6.2 review B5: the examiner's exam date was taken on trust; a future date pushed the
    retake wait out and an early one shortened it."""
    from apps.driving import exam

    app = with_permit(examiner, applicant)
    permit = exam.permit_of(app)
    for day in (timezone.localdate() + timedelta(days=1), permit.valid_from - timedelta(days=1)):
        run = passing_run(examiner, app)
        with pytest.raises(BusinessRuleError) as caught:
            exam.record_attempt(actor=examiner, app=app, run=run, exam_date=day)
        assert caught.value.code == "DL_EXAM_DATE_INVALID"
    assert exam.attempts_made(app) == 0


@pytest.mark.django_db(transaction=True)
def test_two_score_sheets_posted_at_once_cannot_pass_the_cap(examiner, applicant):
    """X6.2 review B4: ``record_attempt`` locked nothing that two new score sheets share; both
    passed the cap and collided on the attempt number. The application row is locked first now:
    one is recorded, the other is refused cleanly."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections

    from apps.driving import exam

    setting.change_setting(actor=examiner, key="DL_MAX_ATTEMPTS", value=1)
    app = with_permit(examiner, applicant)
    runs = [failing_run(examiner, app), failing_run(examiner, app)]
    gate = threading.Barrier(2)

    def record(run) -> str:
        try:
            gate.wait()
            exam.record_attempt(actor=examiner, app=app, run=run)
            return "OK"
        except BusinessRuleError as exc:
            return exc.code
        except Exception as exc:  # an IntegrityError is the bug
            return type(exc).__name__
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(record, runs))

    assert results.count("OK") == 1, results
    # the other is a clean refusal, not an IntegrityError on the attempt number. Which one depends
    # on who got the lock: the newer sheet, first in, is told the older one waits (B-153)
    refused = [r for r in results if r != "OK"]
    assert refused in (["DL_EXAM_ATTEMPTS_EXHAUSTED"], ["DL_EXAM_SHEET_WAITS"]), results
    assert exam.attempts_made(app) == 1


# ---- the exam API: permissions, scope, citizens


def test_the_exam_api_refuses_a_role_without_the_exam_permissions(
    seeded, applicant, django_user_model, grant
):
    app = with_permit(seeded, applicant)
    user = django_user_model.objects.create_user("n@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(user, "page.applications")
    c = api(user)
    assert c.get(D + f"exam/applications/{app.pk}/").status_code == 403
    assert c.post(D + f"exam/applications/{app.pk}/book/", {}, format="json").status_code == 403
    assert c.post(D + f"exam/applications/{app.pk}/attempt/", {}, format="json").status_code == 403


def test_the_exam_api_refuses_a_citizen(seeded, applicant, django_user_model):
    app = with_permit(seeded, applicant)
    citizen = django_user_model.objects.create_user(
        "exam-citizen@example.com", None, user_type="CITIZEN", person=applicant
    )
    c = api(citizen)
    assert c.get(D + f"exam/applications/{app.pk}/").status_code == 403
    assert c.post(D + f"exam/applications/{app.pk}/attempt/", {}, format="json").status_code == 403


def test_the_exam_api_hides_an_application_outside_the_examiners_zone(
    seeded, applicant, django_user_model, grant
):
    from apps.fleet.tests.factories import make_zone
    from apps.iam.enums import ScopeType

    app = with_permit(seeded, applicant)
    zone = make_zone("Z8", "খ", "KHA")
    user = django_user_model.objects.create_user("z@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(
        user,
        "page.checklists",
        "checklist.fill",
        "appointment.schedule",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[zone.pk],
    )
    assert api(user).get(D + f"exam/applications/{app.pk}/").status_code == 404


def test_an_examiner_with_only_the_schedule_permission_reaches_the_exam(
    seeded, applicant, django_user_model, grant
):
    """X6.2 review B7: the exam was scoped by ``page.checklists`` alone; a custom role holding
    only ``appointment.schedule`` (all of DSCC) fell back to its own records and got a 404."""
    app = with_permit(seeded, applicant)
    user = django_user_model.objects.create_user("s@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(user, "appointment.schedule")
    seen = api(user).get(D + f"exam/applications/{app.pk}/")
    assert seen.status_code == 200, seen.content
    assert seen.json()["application_id"] == str(app.pk)


def test_a_score_sheet_of_another_application_is_not_found(seeded, applicant):
    from apps.person.tests.factories import make_person

    app = with_permit(seeded, applicant)
    other = with_permit(seeded, make_person(seeded, name_bn="অন্য জন", name_en="OTHER ONE"))
    run = passing_run(seeded, other)
    resp = api(seeded).post(
        D + f"exam/applications/{app.pk}/attempt/", {"run": str(run.pk)}, format="json"
    )
    assert resp.status_code == 404


# ================================================================== X6.3


def test_a_mapped_old_card_keeps_its_own_last_day_and_an_expired_one_is_expired(officer, applicant):
    """X6.3 review H1: ``licensing/0008`` gave a mapped card the five years of a new DRIVING
    licence and copied ACTIVE; a twelve-month card that ended in 2025 was valid until 2029.
    ``licensing/0009`` corrects it."""
    import importlib

    from django.apps import apps as django_apps

    from apps.licensing.selectors import is_valid
    from apps.person.models import DriverLicence, DriverProfile

    profile = DriverProfile.objects.create(person=applicant, driver_no="OLD-DRV-XR2")
    old = DriverLicence.objects.create(
        driver_profile=profile,
        licence_no="OLD-DL-XR2",
        issue_date=date(2024, 1, 1),
        expiry_date=date(2025, 1, 1),
        status="ACTIVE",
    )
    for name in ("0008_x63_map_legacy_driver_licences", "0009_xr2_legacy_card_validity"):
        importlib.import_module(f"apps.licensing.migrations.{name}").forward(django_apps, None)

    mapped = Licence.objects.get(legacy_reference=f"DRIVER_CARD:{old.pk}")
    assert mapped.valid_until == old.expiry_date
    assert mapped.status == "EXPIRED"
    assert not is_valid(mapped, timezone.localdate())


def test_the_driving_validity_is_the_setting(examiner, applicant):
    """X6.3: the five years are ``LICENCE_VALIDITY_DRIVING``; changing it changes the licence."""
    from .test_x63_driving_licence import licensed

    setting.change_setting(actor=examiner, key="LICENCE_VALIDITY_DRIVING", value="36M")
    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    start = licence.valid_from
    assert licence.valid_until == date(start.year + 3, start.month, start.day) - timedelta(days=1)


@pytest.mark.parametrize("how", ["expired", "suspended"])
def test_the_assignment_rule_refuses_an_expired_or_suspended_licence(
    examiner, applicant, officer, how
):
    """X6.3: with ``DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`` on, a licence that is out of date or
    suspended is not a valid licence."""
    from apps.fleet import services as fleet_services
    from apps.fleet.enums import Shift
    from apps.licensing import services as licensing_services
    from apps.person.models import DriverProfile

    from .test_x63_driving_licence import licensed

    app = licensed(examiner, applicant)
    licence = Licence.objects.get(source_application=app, kind="DRIVING")
    if how == "expired":
        today = timezone.localdate()
        Licence.objects.filter(pk=licence.pk).update(
            valid_from=today - timedelta(days=400), valid_until=today - timedelta(days=1)
        )
    else:
        licensing_services.suspend(actor=officer, licence=licence, reason="under inquiry")
    DriverProfile.objects.get_or_create(person=applicant, defaults={"driver_no": "DRV-XR2"})
    vehicle = fleet_services.create_vehicle(
        actor=officer,
        owner_person_id=applicant.pk,
        chassis_no="CHXR2001",
        motor_no="MTXR2001",
        passenger_capacity=4,
    )
    setting.change_setting(actor=officer, key="DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT", value=True)
    with pytest.raises(BusinessRuleError) as caught:
        fleet_services.assign_driver(
            actor=officer, vehicle=vehicle, driver_person_id=applicant.pk, shift=Shift.DAY
        )
    assert caught.value.code == "DRIVER_LICENCE_REQUIRED"
