# ruff: noqa: F811
"""Audit of Phase W6: a regression test for every bug the audit found (W6.1, W6.2, W6.3)."""

from datetime import time, timedelta
from unittest import mock

import pytest
import time_machine
from django.core.management import call_command
from django.db import IntegrityError
from rest_framework.test import APIClient

from apps.citizen import next_actions
from apps.compliance import jobs, renewals
from apps.compliance import services as fitness_services
from apps.compliance.models import Inspection
from apps.core import settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.police import selectors, services
from apps.police.models import InspectionBooking
from apps.police.tests.test_booking import (  # noqa: F401  (fixtures and helpers)
    division,
    officer,
    other_division,
    paid_app,
    place,
    seeds,
    slot_of,
    tomorrow,
)
from apps.workflow import approvals, simulation
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import Application, ApprovalTask
from apps.workflow.tests.test_engine import masters, open_task, pass_fitness, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w63 import end_of, fees, finish, issued, near_expiry, renew  # noqa: F401

pytestmark = pytest.mark.django_db


def confirmed(world, division, place, police, *, day=3):
    app = paid_app(world, division)
    slot = slot_of(place, day=tomorrow(day))
    booking = services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    services.confirm(actor=police, booking=booking)
    return app, booking, slot


def allow_reinspection():
    for key, value in (("REINSPECTION_ALLOWED", True), ("REINSPECTION_MAX", 3)):
        definition = settings_registry.get_def(key)
        assert definition is not None
        settings_store.save_current(key, value, group=definition.group)


# ------------------------------------------------------------------ W6.1


def test_the_day_reminder_is_not_late_for_an_early_morning_booking(
    world, division, place, django_user_model
):
    """The prefilter compared a UTC date with a Dhaka date: a booking at 01:00 Dhaka the next
    day was skipped until the UTC date rolled over."""
    police = officer(django_user_model, "police_inspector", division)
    _app, booking, _ = confirmed(world, division, place, police)
    # 01:00 on the 3rd day (Dhaka) is the previous evening in UTC
    InspectionBooking.objects.filter(pk=booking.pk).update(start_time=time(1, 0))
    booking.refresh_from_db()
    start = selectors.when(booking.scheduled_on, booking.start_time)
    now = start - timedelta(hours=23)  # 02:00 Dhaka the day before: inside the 24 h window
    assert booking in selectors.due_for_reminder(now, day_hours=24, soon_hours=2)


def test_a_second_booking_is_refused_while_the_inspection_is_under_way(
    world, division, place, django_user_model
):
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    police = officer(django_user_model, "police_inspector", division)
    app, booking, _ = confirmed(world, division, place, police)
    app.refresh_from_db()
    assert next_actions.next_action(app)["code"] == "ATTEND_APPOINTMENT"
    fitness_services.start_inspection(actor=police, vehicle=app.vehicle, application_id=app.pk)
    booking.refresh_from_db()
    assert booking.status == "DONE"
    step = next_actions.next_action(app)  # the citizen has come: not "come on the booked day"
    assert (step["code"], step["blocking_party"]) == ("WAIT_POLICE", "POLICE")
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(
            actor=world.actor, application=app, slot_id=slot_of(place, day=tomorrow(5)).pk
        )
    assert e.value.code == "BOOKING_NOT_OPEN"


def test_a_booking_whose_held_slot_has_begun_cannot_be_confirmed(
    world, division, place, django_user_model
):
    police = officer(django_user_model, "police_inspector", division)
    app = paid_app(world, division)
    slot = slot_of(place, day=tomorrow(1))
    booking = services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    later = selectors.when(slot.date, slot.start_time) + timedelta(minutes=5)
    with time_machine.travel(later, tick=False), pytest.raises(BusinessRuleError) as e:
        services.confirm(actor=police, booking=booking)
    assert e.value.code == "SLOT_PAST"


def test_two_publishers_at_once_are_not_an_error(world, division, place, django_user_model):
    police = officer(django_user_model, "police_admin")
    with mock.patch(
        "apps.police.services.InspectionSlot.objects.get_or_create", side_effect=IntegrityError
    ):
        made = services.publish_slots(
            actor=police,
            place=place,
            dates=[tomorrow(2)],
            start_time=time(10, 0),
            end_time=time(11, 0),
            capacity=2,
        )
    assert made == []  # the other publisher made it first


def test_a_division_scoped_administrator_cannot_edit_or_add_places_of_another_division(
    django_user_model, division, other_division
):
    admin = officer(django_user_model, "police_admin", division)
    c = APIClient()
    c.force_authenticate(admin)
    mine, theirs = division.places.first(), other_division.places.first()
    assert (
        c.patch(f"/api/v1/police/places/{mine.pk}/", {"address_en": "x"}, format="json").status_code
        == 200
    )
    assert (
        c.patch(
            f"/api/v1/police/places/{theirs.pk}/", {"address_en": "x"}, format="json"
        ).status_code
        == 404
    )
    body = {"division": str(other_division.pk), "name_bn": "ক", "name_en": "K"}
    assert c.post("/api/v1/police/places/", body, format="json").status_code == 403
    body["division"] = str(division.pk)
    assert c.post("/api/v1/police/places/", body, format="json").status_code == 201


# ------------------------------------------------------------------ W6.2


def fail_inspection(app, inspector):
    """The inspector inspects (the booking is done), fails the horn, and rejects the step."""
    insp = fitness_services.start_inspection(
        actor=inspector, vehicle=app.vehicle, application_id=app.pk
    )
    fitness_services.record_results(
        actor=inspector,
        inspection=insp,
        results=[
            {
                "item": i.code,
                "passed": i.code != "HORN",
                "measured_value": {"HORN": 45, "SPEED_CONTROLLER": 24}.get(i.code),
            }
            for i in insp.checklist.items.all()
        ],
    )
    fitness_services.complete_inspection(actor=inspector, inspection=insp)
    task = ApprovalTask.objects.get(application=app, status="PENDING", step__code="INSPECTION")
    approvals.reject(
        actor=inspector,
        task=task,
        reason_bn="হর্ন সীমার বেশি " * 2,
        reason_en="The horn is louder than the limit allows.",
    )
    app.refresh_from_db()
    assert app.state == S.FITNESS_FAILED


def test_after_a_failure_a_new_inspection_needs_a_new_confirmed_booking(
    world, division, place, django_user_model, person
):
    """The full path: fail, the citizen books again, the police confirm, the inspection step
    reopens, the inspector passes, the Traffic Division countersigns. Starting an inspection
    before that (the old ``reinspect`` shortcut) is refused: it never reopened the chain."""
    from apps.workflow import fitness

    allow_reinspection()
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    inspector = officer(django_user_model, "police_inspector", division)
    app, _booking, _ = confirmed(world, division, place, inspector)
    fail_inspection(app, inspector)
    with pytest.raises(BusinessRuleError) as early:
        fitness_services.start_inspection(
            actor=inspector, vehicle=app.vehicle, application_id=app.pk
        )
    assert early.value.code == "REINSPECTION_BOOKING_REQUIRED"

    again = services.request_booking(
        actor=world.actor, application=app, slot_id=slot_of(place, day=tomorrow(6)).pk
    )
    services.confirm(actor=inspector, booking=again)
    app.refresh_from_db()
    assert app.state == S.INSPECTION_SCHEDULED
    assert open_task(app, "police_inspector") is not None  # the step is open again

    traffic = officer(django_user_model, "police_countersigner", division)
    pass_fitness(app, inspector)
    approvals.approve(actor=inspector, task=open_task(app, "police_inspector"))
    fitness.countersign_and_approve(actor=traffic, task=open_task(app, "police_countersigner"))
    app = simulation.advance(app, world.actor)
    # on to the registration fee and DSCC verification: the chain was reopened and finished
    assert app.state not in (S.INSPECTION_SCHEDULED, S.FITNESS_FAILED, S.AWAITING_COUNTERSIGN)


def test_a_form4_that_cannot_be_drawn_never_undoes_the_countersign(
    world, division, place, django_user_model
):
    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    inspector = officer(django_user_model, "police_inspector", division)
    traffic = officer(django_user_model, "police_countersigner", division)
    app, _, _ = confirmed(world, division, place, inspector)
    cert = pass_fitness(app, inspector)
    with mock.patch("apps.compliance.documents.render_certificate", side_effect=RuntimeError):
        done = fitness_services.countersign_certificate(actor=traffic, certificate=cert)
    assert done.status == "VALID" and done.valid_until is not None


# ------------------------------------------------------------------ W6.3


def test_an_early_renewal_leaves_no_stale_reminder_or_expired_message(issued, person):
    old_end = end_of(issued["reg"])
    with near_expiry(issued, 10):
        finish(issued, person, renew(issued))
    assert end_of(issued["reg"]) > old_end  # the new certificate ends later
    # the old one, still VALID, reaches the 7-day mark: nobody is nagged
    with time_machine.travel(old_end - timedelta(days=7), tick=False):
        assert jobs.fitness_renewal_reminders()["fitness_reminders"] == 0
    with time_machine.travel(old_end + timedelta(days=1), tick=False):
        assert jobs.expire_certificates()["expired"] == 1  # it is marked, quietly
    assert not EventLog.objects.filter(code="fitness.expired").exists()
    with time_machine.travel(old_end + timedelta(days=1), tick=False):
        assert renewals.state_of(issued["reg"].vehicle_id).state == renewals.VALID


def test_a_renewal_whose_countersign_was_refused_can_be_withdrawn_by_the_owner(
    issued, person, django_user_model
):
    from apps.citizen import services as citizen_services

    inspector, traffic = person("police_inspector"), person("police_countersigner")
    owner_user = django_user_model.objects.create_user(
        "owner-w6@example.com", None, user_type="CITIZEN", person=issued["owner"]
    )
    with near_expiry(issued, 10):
        app = simulation.advance(renew(issued), issued["world"].actor)
        cert = pass_fitness(app, inspector)
        approvals.approve(actor=inspector, task=open_task(app, "police_inspector"))
        app.refresh_from_db()
        assert not citizen_services.can_withdraw(
            app
        )  # a certificate waits for the Traffic Division
        fitness_services.refuse_countersign(actor=traffic, certificate=cert, reason="brakes")
        app.refresh_from_db()
        assert app.state == S.AWAITING_COUNTERSIGN and citizen_services.can_withdraw(app)
        c = APIClient()
        c.force_authenticate(owner_user)
        out = c.post(f"/api/v1/citizen/applications/{app.pk}/withdraw/", {"reason": "give up"})
        assert out.status_code == 200
        app.refresh_from_db()
        assert app.state == S.WITHDRAWN
        assert renew(issued).state == S.FITNESS_FEE_DUE  # and a new renewal can be started


def test_the_citizen_booking_page_reads_the_division_and_never_saves_it(
    world, division, place, django_user_model
):
    """A GET must not write: the division is worked out for the screen only; the booking request
    and the booking stage save it. It also says how many re-inspections are left after a failure."""
    app = paid_app(world, division)
    Application.objects.filter(pk=app.pk).update(police_division=None)
    owner = django_user_model.objects.create_user(
        "owner-book@example.com", None, user_type="CITIZEN", person=app.applicant_person
    )
    c = APIClient()
    c.force_authenticate(owner)
    got = c.get(f"/api/v1/citizen/applications/{app.pk}/booking/").json()
    assert got["division"]["id"] == str(division.pk)  # shown, from the garage's ward
    assert got["reinspection_left"] is None  # no inspection has failed
    app.refresh_from_db()
    assert app.police_division_id is None  # not written by the read

    allow_reinspection()
    Application.objects.filter(pk=app.pk).update(state=S.FITNESS_FAILED)
    got = c.get(f"/api/v1/citizen/applications/{app.pk}/booking/").json()
    assert got["reinspection_left"] == 3  # REINSPECTION_MAX of the test setting


def test_a_failed_application_says_why_a_reinspection_cannot_start(
    world, division, place, django_user_model, person
):
    """FX2 (2026-11-30): with re-inspection off (the default) the API answered "book a new
    inspection first" and the screen offered a button, though booking was refused too."""
    from apps.compliance.serializers import InspectionSerializer
    from apps.workflow import fitness

    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    inspector = officer(django_user_model, "police_inspector", division)
    app, _booking, _ = confirmed(world, division, place, inspector)
    fail_inspection(app, inspector)
    failed = Inspection.objects.get(application_id=app.pk)

    def reason() -> str:
        block = InspectionSerializer().get_reinspection_block(failed)
        assert block is not None and block["message_bn"] and block["message_en"]
        with pytest.raises(BusinessRuleError) as refused:
            fitness_services.start_inspection(
                actor=inspector, vehicle=app.vehicle, application_id=app.pk
            )
        assert refused.value.code == block["code"]
        return str(block["code"])

    def on_the_task() -> str:  # the task screen gives the same reason (B-066)
        shown = fitness.summary(app, inspector)
        assert shown is not None
        return str(shown["inspection"]["reinspection_block"]["code"])

    assert reason() == on_the_task() == "REINSPECTION_NOT_ALLOWED"
    # B-069: the citizen is not sent to a booking that would be refused
    step = next_actions.next_action(app)
    assert (step["code"], step["button"]) == ("WAIT_POLICE", None)
    assert "প্রত্যাহার করে আবার আবেদন" in step["text_bn"]  # what is left to do
    allow_reinspection()
    assert reason() == on_the_task() == "REINSPECTION_BOOKING_REQUIRED"
    step = next_actions.next_action(app)
    assert step["code"] == "BOOK_APPOINTMENT" and step["button"] is not None

    # B-070: the timeline says what happened and who did it, never "application rejected"
    from apps.citizen.selectors import citizen_timeline

    last = citizen_timeline(app, world.actor)[-1]
    assert last["event"] == "REJECTED" and last["by"] == "police"
    assert last["title_bn"] == "ফিটনেস পরিদর্শনে উত্তীর্ণ হয়নি"


def test_the_booking_names_the_officer_in_both_languages(world, division, place, django_user_model):
    from apps.police.serializers import BookingSerializer

    inspector = officer(django_user_model, "police_inspector", division)
    type(inspector).objects.filter(pk=inspector.pk).update(
        full_name_bn="তারেক আলম", full_name_en="Tareq Alam"
    )
    inspector.refresh_from_db()
    _app, booking, _ = confirmed(world, division, place, inspector)
    booking.assigned_to = inspector
    data = BookingSerializer(booking).data
    assert data["assigned_to_name"] == "Tareq Alam"
    assert data["assigned_to_name_bn"] == "তারেক আলম"


def test_the_demonstration_aid_allows_a_past_inspection_time(
    world, division, place, django_user_model
):
    """TEMPORARY (ADR-X93)."""
    police = officer(django_user_model, "police_inspector", division)
    app = paid_app(world, division)
    slot = slot_of(place, day=tomorrow(1))
    booking = services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    later = selectors.when(slot.date, slot.start_time) + timedelta(minutes=5)
    definition = settings_registry.get_def("DEMO_ANY_INSPECTION_DATE")
    assert definition is not None
    settings_store.save_current("DEMO_ANY_INSPECTION_DATE", True, group=definition.group)
    with time_machine.travel(later, tick=False):
        services.confirm(actor=police, booking=booking)
    booking.refresh_from_db()
    assert booking.status == "CONFIRMED"


def test_a_slot_that_has_started_today_is_not_offered(division, place):
    """B-051: it was listed, and booking it answered SLOT_PAST."""
    slot = slot_of(place, day=tomorrow(1))
    start = selectors.when(slot.date, slot.start_time)
    with time_machine.travel(start - timedelta(minutes=1), tick=False):
        assert slot in selectors.slots_with_room(division)
    with time_machine.travel(start + timedelta(minutes=1), tick=False):
        assert slot not in selectors.slots_with_room(division)


def test_the_demonstration_aid_lists_earlier_inspection_slots(division, place):
    """TEMPORARY (ADR-X93)."""
    past = slot_of(place, day=tomorrow(-2))
    assert past not in selectors.slots_with_room(division)
    definition = settings_registry.get_def("DEMO_ANY_INSPECTION_DATE")
    assert definition is not None
    settings_store.save_current("DEMO_ANY_INSPECTION_DATE", True, group=definition.group)
    assert past in selectors.slots_with_room(division)
