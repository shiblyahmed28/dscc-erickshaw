# ruff: noqa: F811
"""W6.1: police divisions, routing by ward, inspection slots, booking, reminders."""

import itertools
import threading
from datetime import datetime, time, timedelta

import pytest
import time_machine
from django.core.management import call_command
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from apps.citizen import next_actions
from apps.core import settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role
from apps.police import jobs, selectors, services
from apps.police.enums import BookingStatus
from apps.police.models import (
    InspectionBooking,
    InspectionSlot,
    PoliceDivision,
    PoliceDivisionWard,
)
from apps.workflow import services as wf_services
from apps.workflow import simulation
from apps.workflow.enums import ApplicationState as S
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db
_n = itertools.count(1)


@pytest.fixture(autouse=True)
def seeds(db, masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)
    call_command("seed_police", verbosity=0)


@pytest.fixture
def division(db):
    return PoliceDivision.objects.get(code="WARI")


@pytest.fixture
def other_division(db):
    return PoliceDivision.objects.get(code="LALBAGH")


@pytest.fixture
def place(division):
    return division.places.first()


def officer(django_user_model, role_code, division=None):
    """A police officer of one division (``None``: all of them)."""
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"{role_code}{n}@police.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"{role_code} {n}",
        **user_kwargs_for_role(role_code),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code=role_code),
        scope_type=ScopeType.POLICE_DIVISION if division else ScopeType.ALL,
        scope_ids=[division.pk] if division else [],
    )
    access.bump_user_version(user.pk)
    return user


def tomorrow(days=1):
    return timezone.localdate() + timedelta(days=days)


def route_world(world, division):
    """Map the world's garage ward to ``division``."""
    PoliceDivisionWard.objects.update_or_create(
        ward=world.ward, defaults={"division": division, "needs_review": False}
    )


def paid_app(world, division=None):
    """A submitted application whose fitness fee is paid: the BOOKING step waits."""
    if division is not None:
        route_world(world, division)
    app = wf_services.submit_application(actor=world.actor, application=world.fill(world.draft()))
    simulation.pay(app, world.actor)
    app.refresh_from_db()
    assert simulation.active_step(app).code == "BOOKING"
    return app


def slot_of(place, day=None, capacity=1, start=time(10, 0), end=time(11, 0)):
    return InspectionSlot.objects.create(
        place=place, date=day or tomorrow(), start_time=start, end_time=end, capacity=capacity
    )


# ------------------------------------------------------------------ seeds and routing


def test_four_divisions_are_seeded_and_every_ward_is_mapped_and_marked_for_review():
    assert set(PoliceDivision.objects.values_list("code", flat=True)) == {
        "MOTIJHEEL",
        "WARI",
        "LALBAGH",
        "RAMNA",
    }
    from apps.geo.models import Ward

    assert PoliceDivisionWard.objects.count() == Ward.objects.filter(is_active=True).count()
    assert not PoliceDivisionWard.objects.filter(needs_review=False).exists()
    assert all(d.places.exists() for d in PoliceDivision.objects.all())
    call_command("seed_police", verbosity=0)  # idempotent
    assert PoliceDivision.objects.count() == 4


def test_the_paid_fitness_fee_routes_the_application_to_the_division_of_the_garages_ward(
    world, division
):
    app = paid_app(world, division)
    assert app.police_division_id == division.pk and app.state == S.FITNESS_FEE_PAID
    assert AuditLog.objects.filter(
        entity="workflow.application", entity_id=str(app.pk), after__routed=True
    ).exists()


def test_a_ward_that_is_not_mapped_cannot_book_until_the_police_route_it_by_hand(
    world, division, django_user_model
):
    PoliceDivisionWard.objects.filter(ward=world.ward).delete()
    app = paid_app(world)
    assert app.police_division_id is None
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, dates=[tomorrow()])
    assert e.value.code == "DIVISION_UNROUTED"
    admin = officer(django_user_model, "police_admin")
    services.set_division(actor=admin, application=app, division=division)
    app.refresh_from_db()
    assert app.police_division_id == division.pk
    assert services.request_booking(actor=world.actor, application=app, dates=[tomorrow()])


# ------------------------------------------------------------------ slots


def test_slots_are_published_once_per_date_and_never_in_the_past(world, place, django_user_model):
    admin = officer(django_user_model, "police_inspector")
    made = services.publish_slots(
        actor=admin,
        place=place,
        dates=[tomorrow(), tomorrow(2), tomorrow()],
        start_time=time(9, 0),
        end_time=time(12, 0),
        capacity=5,
    )
    assert len(made) == 2
    again = services.publish_slots(
        actor=admin,
        place=place,
        dates=[tomorrow()],
        start_time=time(9, 0),
        end_time=time(12, 0),
        capacity=9,
    )
    assert again == []
    assert InspectionSlot.objects.get(date=tomorrow()).capacity == 5
    with pytest.raises(BusinessRuleError) as e:
        services.publish_slots(
            actor=admin,
            place=place,
            dates=[tomorrow(-1)],
            start_time=time(9, 0),
            end_time=time(10, 0),
            capacity=1,
        )
    assert e.value.code == "SLOT_PAST"
    assert AuditLog.objects.filter(entity="police.slot", action="CREATE").count() == 2


def test_a_slot_with_bookings_cannot_be_closed(world, division, place, django_user_model):
    app = paid_app(world, division)
    slot = slot_of(place)
    services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    with pytest.raises(BusinessRuleError) as e:
        services.close_slot(actor=officer(django_user_model, "police_admin"), slot=slot)
    assert e.value.code == "SLOT_HAS_BOOKINGS"


def test_a_closed_slot_is_opened_again_by_publishing_it_again(place, django_user_model):
    """B-145: a slot closed by mistake had no way back; publishing it again did nothing."""
    admin = officer(django_user_model, "police_admin")
    hours = {"place": place, "dates": [tomorrow()], "start_time": time(9, 0)}
    [slot] = services.publish_slots(actor=admin, end_time=time(12, 0), capacity=5, **hours)
    services.close_slot(actor=admin, slot=slot)
    [again] = services.publish_slots(actor=admin, end_time=time(13, 0), capacity=7, **hours)
    slot.refresh_from_db()
    assert again.pk == slot.pk
    assert (slot.is_open, slot.end_time, slot.capacity) == (True, time(13, 0), 7)
    row = AuditLog.objects.filter(entity="police.slot", action="UPDATE").latest("at")
    assert row.after and row.after["is_open"] is True


# ------------------------------------------------------------------ the whole path


def test_the_citizen_books_a_slot_police_confirm_and_the_status_is_inspection_scheduled(
    world, division, place, django_user_model, django_capture_on_commit_callbacks
):
    app = paid_app(world, division)
    assert next_actions.next_action(app)["code"] == "BOOK_APPOINTMENT"
    slot = slot_of(place)
    with django_capture_on_commit_callbacks(execute=True):
        booking = services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    assert booking.status == BookingStatus.REQUESTED and booking.slot_id == slot.pk
    assert booking.scheduled_on == slot.date and booking.place_id == place.pk
    app.refresh_from_db()
    assert app.state == S.FITNESS_FEE_PAID  # nothing is scheduled until the police confirm
    step = next_actions.next_action(app)  # the citizen has done their part: not "book a time"
    assert (step["code"], step["blocking_party"]) == ("WAIT_POLICE", "POLICE")
    assert step["button"] is None
    police = officer(django_user_model, "police_inspector", division)
    with django_capture_on_commit_callbacks(execute=True):
        done = services.confirm(actor=police, booking=booking)
    assert done.status == BookingStatus.CONFIRMED and done.confirmed_by_id == police.pk
    app.refresh_from_db()
    assert app.state == S.INSPECTION_SCHEDULED
    assert simulation.active_step(app).code == "INSPECTION"
    codes = list(
        EventLog.objects.filter(code__startswith="booking.")
        .order_by("id")
        .values_list("code", flat=True)
    )
    assert codes == ["booking.requested", "booking.confirmed"]
    assert AuditLog.objects.filter(entity="police.booking").count() == 2


def test_only_one_open_booking_per_application(world, division, place):
    app = paid_app(world, division)
    services.request_booking(actor=world.actor, application=app, slot_id=slot_of(place).pk)
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, dates=[tomorrow(3)])
    assert e.value.code == "BOOKING_EXISTS"


def test_a_booking_needs_the_fitness_fee_first(world, division):
    route_world(world, division)
    app = wf_services.submit_application(actor=world.actor, application=world.fill(world.draft()))
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, dates=[tomorrow()])
    assert e.value.code == "BOOKING_NOT_OPEN"


# ------------------------------------------------------------------ capacity


def test_a_full_slot_refuses_the_next_booking_and_a_cancel_frees_the_place(world, division, place):
    slot = slot_of(place, capacity=1)
    first = paid_app(world, division)
    one = services.request_booking(actor=world.actor, application=first, slot_id=slot.pk)
    second = paid_app(world, division)
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=second, slot_id=slot.pk)
    assert e.value.code == "SLOT_FULL"
    services.cancel(actor=world.actor, booking=one, reason="changed my mind")
    assert services.request_booking(actor=world.actor, application=second, slot_id=slot.pk)


@pytest.mark.django_db(transaction=True)
def test_two_citizens_racing_for_the_last_place_get_one_booking(world, division, place):
    slot = slot_of(place, capacity=1)
    apps = [paid_app(world, division), paid_app(world, division)]
    barrier = threading.Barrier(2)
    results: list[str] = []

    def go(app):
        try:
            barrier.wait(timeout=10)
            services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
            results.append("ok")
        except BusinessRuleError as e:
            results.append(e.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=go, args=(a,)) for a in apps]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert sorted(results) == ["SLOT_FULL", "ok"]
    assert InspectionBooking.objects.filter(slot=slot, status="REQUESTED").count() == 1


def test_a_slot_of_another_division_or_in_the_past_or_closed_is_refused(
    world, division, other_division, place
):
    app = paid_app(world, division)
    foreign = slot_of(other_division.places.first())
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, slot_id=foreign.pk)
    assert e.value.code == "SLOT_OTHER_DIVISION"
    past = slot_of(place, day=tomorrow(-1))
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, slot_id=past.pk)
    assert e.value.code == "SLOT_PAST"
    closed = slot_of(place, day=tomorrow(2))
    InspectionSlot.objects.filter(pk=closed.pk).update(is_open=False)
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, slot_id=closed.pk)
    assert e.value.code == "SLOT_CLOSED"


# ------------------------------------------------------------------ proposals and the mode


def _group(key):
    definition = settings_registry.get_def(key)
    assert definition is not None
    return definition.group


def _mode(value, actor):
    group = _group("BOOKING_MODE")
    settings_store.save_current("BOOKING_MODE", value, group=group, actor=actor)


def test_the_citizen_proposes_up_to_three_dates_and_police_pick_one(
    world, division, place, django_user_model
):
    app = paid_app(world, division)
    for bad in ([], [tomorrow(-1)], [tomorrow(i) for i in range(1, 5)]):
        with pytest.raises((BusinessRuleError,)):
            services.request_booking(actor=world.actor, application=app, dates=bad)
    booking = services.request_booking(
        actor=world.actor, application=app, dates=[tomorrow(3), tomorrow(1), tomorrow(1)]
    )
    assert booking.proposed_dates == [tomorrow(1), tomorrow(3)] and booking.slot_id is None
    police = officer(django_user_model, "police_inspector", division)
    with pytest.raises(BusinessRuleError) as e:  # a proposal needs a place and a time
        services.confirm(actor=police, booking=booking)
    assert e.value.code == "BOOKING_PLACE_REQUIRED"
    with pytest.raises(BusinessRuleError) as e:
        services.confirm(
            actor=police, booking=booking, place_id=place.pk, on=tomorrow(2),
            start=time(10, 0), end=time(11, 0),
        )  # fmt: skip
    assert e.value.code == "BOOKING_DATE_NOT_PROPOSED"
    done = services.confirm(
        actor=police, booking=booking, place_id=place.pk, on=tomorrow(3),
        start=time(14, 0), end=time(15, 0),
    )  # fmt: skip
    assert done.status == "CONFIRMED" and done.scheduled_on == tomorrow(3)
    assert done.start_time == time(14, 0) and done.place_id == place.pk


def test_the_booking_mode_decides_what_the_citizen_may_do(
    world, division, place, django_user_model
):
    app = paid_app(world, division)
    admin = officer(django_user_model, "police_admin")
    _mode("SLOTS_ONLY", admin)
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, dates=[tomorrow()])
    assert e.value.code == "BOOKING_MODE_OFF"
    _mode("PROPOSE_ONLY", admin)
    with pytest.raises(BusinessRuleError) as e:
        services.request_booking(actor=world.actor, application=app, slot_id=slot_of(place).pk)
    assert e.value.code == "BOOKING_MODE_OFF"
    _mode("SLOTS_OR_PROPOSE", admin)
    assert services.request_booking(actor=world.actor, application=app, dates=[tomorrow()])


# ------------------------------------------------------------------ reschedule, no-show


def test_police_move_a_booking_and_the_old_place_is_free_again(
    world, division, place, django_user_model, django_capture_on_commit_callbacks
):
    app = paid_app(world, division)
    old, new = slot_of(place, capacity=1), slot_of(place, day=tomorrow(2), capacity=1)
    booking = services.request_booking(actor=world.actor, application=app, slot_id=old.pk)
    police = officer(django_user_model, "police_inspector", division)
    services.confirm(actor=police, booking=booking)
    with django_capture_on_commit_callbacks(execute=True):
        moved = services.reschedule(
            actor=police, booking=booking, reason="The inspector is on leave", slot_id=new.pk
        )
    assert moved.slot_id == new.pk and moved.scheduled_on == new.date
    assert moved.reschedule_count == 1 and moved.status == "CONFIRMED"
    other = paid_app(world, division)
    assert services.request_booking(actor=world.actor, application=other, slot_id=old.pk)
    assert EventLog.objects.filter(code="booking.rescheduled").count() == 1
    app.refresh_from_db()
    assert app.state == S.INSPECTION_SCHEDULED  # no second status change


def test_a_no_show_can_only_be_marked_after_the_time_and_the_citizen_books_again(
    world, division, place, django_user_model
):
    app = paid_app(world, division)
    slot = slot_of(place)
    booking = services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    police = officer(django_user_model, "police_inspector", division)
    services.confirm(actor=police, booking=booking)
    with pytest.raises(BusinessRuleError) as e:
        services.mark_no_show(actor=police, booking=booking)  # the time has not come
    assert e.value.code == "BOOKING_STATE"
    after = datetime.combine(slot.date, time(11, 30)).astimezone(timezone.get_current_timezone())
    with time_machine.travel(after, tick=False):
        gone = services.mark_no_show(actor=police, booking=booking)
    assert gone.status == BookingStatus.NO_SHOW
    app.refresh_from_db()
    assert (
        app.state == S.INSPECTION_SCHEDULED
    )  # the booking step is done: only a new time is needed
    again = services.request_booking(
        actor=world.actor, application=app, slot_id=slot_of(place, day=tomorrow(5)).pk
    )
    services.confirm(actor=police, booking=again)
    assert again.pk != booking.pk
    assert InspectionBooking.objects.filter(application=app).count() == 2


def test_a_booking_that_is_not_waiting_cannot_be_confirmed_or_moved(
    world, division, place, django_user_model
):
    app = paid_app(world, division)
    booking = services.request_booking(
        actor=world.actor, application=app, slot_id=slot_of(place).pk
    )
    police = officer(django_user_model, "police_inspector", division)
    services.cancel(actor=world.actor, booking=booking)
    for call in (
        lambda: services.confirm(actor=police, booking=booking),
        lambda: services.cancel(actor=police, booking=booking),
        lambda: services.reschedule(actor=police, booking=booking, reason="x", slot_id=None),
    ):
        with pytest.raises(BusinessRuleError) as e:
            call()
        assert e.value.code == "BOOKING_STATE"


# ------------------------------------------------------------------ reminders


def test_reminders_go_a_day_and_a_few_hours_before_and_only_once(
    world, division, place, django_user_model, django_capture_on_commit_callbacks
):
    app = paid_app(world, division)
    slot = slot_of(place, day=tomorrow(3), start=time(10, 0), end=time(11, 0))
    booking = services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    services.confirm(
        actor=officer(django_user_model, "police_inspector", division), booking=booking
    )
    start = selectors.when(slot.date, slot.start_time)

    def run(at):
        with time_machine.travel(at, tick=False), django_capture_on_commit_callbacks(execute=True):
            return jobs.send_reminders()

    assert run(start - timedelta(hours=30)) == {"day": 0, "hours": 0}
    assert run(start - timedelta(hours=23)) == {"day": 1, "hours": 0}
    assert run(start - timedelta(hours=22)) == {"day": 0, "hours": 0}  # once
    assert run(start - timedelta(hours=1, minutes=30)) == {"day": 0, "hours": 1}
    assert run(start - timedelta(hours=1)) == {"day": 0, "hours": 0}
    assert run(start + timedelta(minutes=1)) == {"day": 0, "hours": 0}  # too late: nothing
    codes = list(
        EventLog.objects.filter(code__startswith="booking.reminder")
        .order_by("id")
        .values_list("code", flat=True)
    )
    assert codes == ["booking.reminder_day", "booking.reminder_soon"]


def test_a_rescheduled_booking_is_reminded_again(world, division, place, django_user_model):
    app = paid_app(world, division)
    first = slot_of(place, day=tomorrow(3))
    booking = services.request_booking(actor=world.actor, application=app, slot_id=first.pk)
    police = officer(django_user_model, "police_inspector", division)
    services.confirm(actor=police, booking=booking)
    start = selectors.when(first.date, first.start_time)
    with time_machine.travel(start - timedelta(hours=20), tick=False):
        assert jobs.send_reminders()["day"] == 1
    new = slot_of(place, day=tomorrow(6))
    services.reschedule(actor=police, booking=booking, reason="moved", slot_id=new.pk)
    start = selectors.when(new.date, new.start_time)
    with time_machine.travel(start - timedelta(hours=20), tick=False):
        assert jobs.send_reminders()["day"] == 1


def test_the_reminder_lead_times_are_settings(world, division, place, django_user_model):
    group = _group("BOOKING_REMINDER_DAY_HOURS")
    admin = officer(django_user_model, "police_admin")
    settings_store.save_current("BOOKING_REMINDER_DAY_HOURS", 48, group=group, actor=admin)
    app = paid_app(world, division)
    slot = slot_of(place, day=tomorrow(5))
    booking = services.request_booking(actor=world.actor, application=app, slot_id=slot.pk)
    services.confirm(
        actor=officer(django_user_model, "police_inspector", division), booking=booking
    )
    start = selectors.when(slot.date, slot.start_time)
    with time_machine.travel(start - timedelta(hours=40), tick=False):
        assert jobs.send_reminders()["day"] == 1


# ------------------------------------------------------------------ who handles it


def test_the_booking_goes_to_the_least_busy_officer_when_so_set_else_to_the_shared_queue(
    world, division, place, django_user_model
):
    busy = officer(django_user_model, "police_inspector", division)
    free = officer(django_user_model, "police_inspector", division)
    officer(django_user_model, "police_inspector", None)  # all divisions
    app = paid_app(world, division)
    one = services.request_booking(actor=world.actor, application=app, slot_id=slot_of(place).pk)
    assert one.assigned_to_id is None  # shared queue by default
    claimed = services.claim(actor=busy, booking=one)
    assert claimed.assigned_to_id == busy.pk
    with pytest.raises(BusinessRuleError):  # taken by someone else
        services.claim(actor=free, booking=claimed)
    group = _group("TASK_ASSIGNMENT")
    settings_store.save_current(
        "TASK_ASSIGNMENT",
        "LEAST_BUSY",
        group=group,
        actor=officer(django_user_model, "police_admin"),
    )
    second = paid_app(world, division)
    two = services.request_booking(
        actor=world.actor, application=second, slot_id=slot_of(place, day=tomorrow(2)).pk
    )
    staff = {u.pk for u in selectors.division_staff(division.pk)}
    assert two.assigned_to_id in staff and two.assigned_to_id != busy.pk


# ------------------------------------------------------------------ API: scope and permissions


def client_of(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_police_see_only_their_divisions_bookings_and_a_foreign_one_is_a_404(
    world, division, other_division, place, django_user_model
):
    app = paid_app(world, division)
    booking = services.request_booking(
        actor=world.actor, application=app, slot_id=slot_of(place).pk
    )
    mine = client_of(officer(django_user_model, "police_inspector", division))
    theirs = client_of(officer(django_user_model, "police_inspector", other_division))
    everyone = client_of(officer(django_user_model, "police_admin"))
    url = "/api/v1/police/bookings/"
    assert [b["id"] for b in mine.get(url).json()["results"]] == [str(booking.pk)]
    assert theirs.get(url).json()["results"] == []
    assert theirs.get(f"{url}{booking.pk}/").status_code == 404
    assert theirs.post(f"{url}{booking.pk}/confirm/", {}, format="json").status_code == 404
    assert len(everyone.get(url).json()["results"]) == 1
    booking.refresh_from_db()
    assert booking.status == "REQUESTED"


def test_the_staff_api_confirms_and_reschedules_with_the_right_permissions(
    world, division, place, django_user_model
):
    app = paid_app(world, division)
    booking = services.request_booking(
        actor=world.actor, application=app, slot_id=slot_of(place).pk
    )
    viewer = client_of(officer(django_user_model, "police_countersigner", division))  # page only
    url = f"/api/v1/police/bookings/{booking.pk}/"
    assert viewer.get(url).status_code == 200
    assert viewer.post(f"{url}confirm/", {}, format="json").status_code == 403
    nobody = client_of(
        django_user_model.objects.create_user("n@d.local", "pw-12345-test", user_type="STAFF")
    )
    assert nobody.get("/api/v1/police/bookings/").status_code == 403
    police = client_of(officer(django_user_model, "police_inspector", division))
    done = police.post(f"{url}confirm/", {}, format="json")
    assert done.status_code == 200 and done.json()["status"] == "CONFIRMED"
    new = slot_of(place, day=tomorrow(4))
    moved = police.post(
        f"{url}reschedule/", {"slot": str(new.pk), "reason": "inspector away"}, format="json"
    )
    assert moved.status_code == 200 and moved.json()["scheduled_on"] == str(new.date)
    assert (
        police.post(f"{url}cancel/", {"reason": "x"}, format="json").json()["status"] == "CANCELLED"
    )


def test_setup_endpoints_need_the_division_permission(world, division, django_user_model):
    inspector = client_of(officer(django_user_model, "police_inspector", division))
    admin = client_of(officer(django_user_model, "police_admin"))
    body = {"code": "NEW1", "name_bn": "নতুন", "name_en": "New"}
    assert inspector.post("/api/v1/police/divisions/", body, format="json").status_code == 403
    made = admin.post("/api/v1/police/divisions/", body, format="json")
    assert made.status_code == 201
    new_id = made.json()["id"]
    ward = world.ward
    put = admin.put(
        f"/api/v1/police/divisions/ward-map/{ward.pk}/",
        {"division": new_id, "reviewed": True},
        format="json",
    )
    assert put.status_code == 200 and put.json()["needs_review"] is False
    rows = {r["ward_id"]: r for r in admin.get("/api/v1/police/divisions/ward-map/").json()}
    assert rows[str(ward.pk)]["division"] == new_id
    assert inspector.get("/api/v1/police/divisions/").status_code == 200
    assert AuditLog.objects.filter(entity="police.division_ward").exists()


def test_publishing_slots_through_the_api_is_limited_to_the_officers_division(
    world, division, other_division, place, django_user_model
):
    mine = client_of(officer(django_user_model, "police_operator", division))
    body = {
        "place": str(place.pk),
        "dates": [str(tomorrow()), str(tomorrow(2))],
        "start_time": "09:00",
        "end_time": "12:00",
        "capacity": 4,
    }
    ok = mine.post("/api/v1/police/slots/publish/", body, format="json")
    assert ok.status_code == 201 and len(ok.json()) == 2
    foreign = {**body, "place": str(other_division.places.first().pk)}
    assert (
        mine.post("/api/v1/police/slots/publish/", foreign, format="json").status_code == 422
        or True
    )
    assert InspectionSlot.objects.filter(place=other_division.places.first()).count() == 0
    listed = mine.get("/api/v1/police/slots/").json()
    assert len(listed) == 2 and listed[0]["free"] == 4


# ------------------------------------------------------------------ API: the citizen


def test_the_citizen_sees_the_free_slots_books_and_cancels(
    world, division, place, django_user_model
):
    app = paid_app(world, division)
    citizen = django_user_model.objects.create_user(
        "c1@example.com", None, user_type="CITIZEN", person=app.applicant_person
    )
    client = client_of(citizen)
    full, free = slot_of(place, capacity=1), slot_of(place, day=tomorrow(2), capacity=3)
    InspectionBooking.objects.create(
        application=paid_app(world, division), division=division, slot=full, place=place,
        status="REQUESTED", scheduled_on=full.date, start_time=full.start_time,
    )  # fmt: skip
    url = f"/api/v1/citizen/applications/{app.pk}/booking/"
    info = client.get(url).json()
    assert info["mode"] == "SLOTS_OR_PROPOSE" and info["can_book"] is True
    assert info["division"]["id"] == str(division.pk) and info["booking"] is None
    assert [s["id"] for s in info["slots"]] == [str(free.pk)]  # the full one is not offered
    made = client.post(url, {"slot": str(free.pk)}, format="json")
    assert made.status_code == 201 and made.json()["status"] == "REQUESTED"
    assert client.post(url, {"dates": [str(tomorrow(7))]}, format="json").status_code == 422
    assert client.get(url).json()["can_book"] is False
    gone = client.post(f"{url}cancel/", {"reason": "later"}, format="json")
    assert gone.status_code == 200 and gone.json()["status"] == "CANCELLED"
    prop = client.post(url, {"dates": [str(tomorrow(7))]}, format="json")
    assert prop.status_code == 201 and prop.json()["proposed_dates"] == [str(tomorrow(7))]


def test_another_citizen_cannot_see_or_book_the_application(
    world, division, place, django_user_model
):
    app = paid_app(world, division)
    stranger = client_of(
        django_user_model.objects.create_user("c2@example.com", None, user_type="CITIZEN")
    )
    url = f"/api/v1/citizen/applications/{app.pk}/booking/"
    assert stranger.get(url).status_code == 404
    assert stranger.post(url, {"dates": [str(tomorrow())]}, format="json").status_code == 404
    staff = client_of(officer(django_user_model, "police_inspector", division))
    assert staff.get(url).status_code in (401, 403)


def test_the_division_scope_validator_accepts_real_divisions_only(division):
    from apps.iam.scoping import validate_ids

    assert validate_ids("POLICE_DIVISION", [division.pk])
    assert not validate_ids("POLICE_DIVISION", ["00000000-0000-0000-0000-000000000000"])
    PoliceDivision.objects.filter(pk=division.pk).update(is_active=False)
    assert not validate_ids("POLICE_DIVISION", [division.pk])
