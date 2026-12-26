"""X3.3: appointment places, slots (no overbooking), appointments and their history."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from typing import Any

import pytest
import time_machine
from django.db import IntegrityError, connections, transaction
from django.utils import timezone

from apps.core import demo, settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog, WorkingDay
from apps.licensing import appointments
from apps.licensing.enums import AppointmentStatus
from apps.licensing.models import Appointment, AppointmentSlot
from apps.person.tests.factories import make_person
from apps.workflow import transitions
from apps.workflow.enums import ApplicationState, ApplicationType
from apps.workflow.models import Application

pytestmark = pytest.mark.django_db
S = ApplicationState
KINDS = {
    ApplicationType.DRIVING_LICENCE: "DRIVING",
    ApplicationType.GARAGE_LICENCE: "GARAGE",
    ApplicationType.MANUFACTURER_LICENCE: "MANUFACTURER",
}


def make_app(
    actor: Any,
    type_: ApplicationType = ApplicationType.GARAGE_LICENCE,
    state: str = S.UNDER_VERIFICATION,
) -> Application:
    n = Application.objects.count() + 1
    return Application.objects.create(
        application_no=f"T-{n:06d}",
        type=type_,
        state=state,
        applicant_person=make_person(actor, name_bn="শিরিন আক্তার", name_en=f"SHIRIN {n}"),
        form_data={"licence": {"kind": KINDS[type_]}},
    )


@pytest.fixture
def boss(django_user_model):
    return django_user_model.objects.create_user(
        "boss@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def centre(boss):
    return appointments.save_place(
        actor=boss,
        name_bn="পরীক্ষা কেন্দ্র",
        name_en="Exam Centre",
        purposes=["DL_EXAM", "SITE_VISIT"],
    )


def tomorrow(days: int = 1):
    return timezone.localdate() + timedelta(days=days)


def slot_of(boss, place, *, day=None, capacity=2, start=time(10, 0)) -> AppointmentSlot:
    day = day or tomorrow()
    return AppointmentSlot.objects.create(
        place=place, date=day, start_time=start, end_time=time(start.hour + 1, 0), capacity=capacity
    )


# ------------------------------------------------------------------ places and bulk slots


def test_a_place_needs_names_and_a_known_purpose(boss):
    changes: list[dict[str, Any]] = [
        {"purposes": []},
        {"purposes": ["PARTY"]},
        {"name_en": " "},
    ]
    for bad in changes:
        fields: dict[str, Any] = {"name_bn": "ক", "name_en": "A", "purposes": ["DL_EXAM"], **bad}
        with pytest.raises(BusinessRuleError) as exc:
            appointments.save_place(actor=boss, **fields)
        assert exc.value.code == "PLACE_INVALID"


def test_bulk_slots_follow_weekdays_times_and_holidays(boss, centre):
    start = tomorrow()
    days = [start + timedelta(days=i) for i in range(14)]
    holiday = next(d for d in days if d.weekday() == 0)  # a Monday inside the range
    WorkingDay.objects.create(date=holiday, is_working_day=False)
    from apps.core import calendar

    calendar.bump_version()
    made = appointments.publish_slots(
        actor=boss,
        place=centre,
        date_from=start,
        date_to=days[-1],
        weekdays=[0, 2],  # Monday and Wednesday
        times=[(time(10, 0), time(11, 0)), (time(11, 0), time(12, 0))],
        capacity=3,
    )
    wanted = [d for d in days if d.weekday() in (0, 2) and d != holiday]
    assert len(made) == 2 * len(wanted)
    assert {s.date for s in made} == set(wanted)
    again = appointments.publish_slots(
        actor=boss,
        place=centre,
        date_from=start,
        date_to=days[-1],
        weekdays=[0, 2],
        times=[(time(10, 0), time(11, 0))],
        capacity=3,
    )
    assert again == []  # what exists is left as it is
    assert AuditLog.objects.filter(entity="licensing.appointment_slot").count() == 2


@pytest.mark.parametrize(
    "change",
    [
        {"weekdays": []},
        {"weekdays": [7]},
        {"capacity": 0},
        {"times": [(time(11, 0), time(10, 0))]},
        {"date_from": timezone.localdate() - timedelta(days=1)},
        {"date_to": timezone.localdate()},
    ],
)
def test_bad_bulk_requests_are_refused(boss, centre, change):
    values = {
        "date_from": tomorrow(),
        "date_to": tomorrow(10),
        "weekdays": [0, 1, 2, 3, 4, 5, 6],
        "times": [(time(10, 0), time(11, 0))],
        "capacity": 1,
        **change,
    }
    with pytest.raises(BusinessRuleError) as exc:
        appointments.publish_slots(actor=boss, place=centre, **values)
    assert exc.value.code == "SLOT_RANGE_INVALID"


# ------------------------------------------------------------------ scheduling


def test_a_slot_takes_no_more_than_its_capacity(boss, centre):
    slot = slot_of(boss, centre, capacity=1)
    appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=slot.pk
    )
    with pytest.raises(BusinessRuleError) as exc:
        appointments.schedule(
            actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=slot.pk
        )
    assert exc.value.code == "SLOT_FULL"
    slot.refresh_from_db()
    assert slot.booked == 1
    with pytest.raises(IntegrityError), transaction.atomic():
        AppointmentSlot.objects.filter(pk=slot.pk).update(booked=2)  # the database refuses too


@pytest.mark.django_db(transaction=True)
def test_a_slot_cannot_be_overbooked_under_parallel_booking(django_user_model):
    boss = django_user_model.objects.create_user("p@dscc.local", "pw", user_type="STAFF")
    centre = appointments.save_place(
        actor=boss, name_bn="কেন্দ্র", name_en="Centre", purposes=["SITE_VISIT"]
    )
    slot = slot_of(boss, centre, capacity=3)
    apps_ = [make_app(boss) for _ in range(12)]
    start = threading.Barrier(12)

    def worker(app) -> str:
        try:
            start.wait()
            appointments.schedule(
                actor=boss, application=app, purpose="SITE_VISIT", slot_id=slot.pk
            )
            return "OK"
        except BusinessRuleError as exc:
            return exc.code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(worker, apps_))
    assert results.count("OK") == 3 and results.count("SLOT_FULL") == 9
    slot.refresh_from_db()
    assert slot.booked == 3 == Appointment.objects.filter(slot=slot).count()


def test_an_exam_needs_a_slot_a_visit_may_take_a_date(boss, centre):
    driver = make_app(boss, ApplicationType.DRIVING_LICENCE)
    with pytest.raises(BusinessRuleError) as exc:
        appointments.schedule(actor=boss, application=driver, purpose="DL_EXAM", day=tomorrow())
    assert exc.value.code == "APPOINTMENT_SLOT_REQUIRED"
    visit = appointments.schedule(
        actor=boss,
        application=make_app(boss),
        purpose="SITE_VISIT",
        day=tomorrow(3),
        start_time=time(15, 0),
        location="ধানমন্ডি ২৭",
    )
    assert visit.slot is None and visit.location == "ধানমন্ডি ২৭"


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"day": None}, "APPOINTMENT_TIME_REQUIRED"),
        ({"day": timezone.localdate() - timedelta(days=1)}, "APPOINTMENT_DATE_INVALID"),
        ({"day": tomorrow(), "end_time": time(9, 0)}, "APPOINTMENT_DATE_INVALID"),
        (
            {"day": tomorrow(), "start_time": time(11, 0), "end_time": time(10, 0)},
            "APPOINTMENT_DATE_INVALID",
        ),
    ],
)
def test_bad_free_dates_are_refused(boss, kwargs, code):
    with pytest.raises(BusinessRuleError) as exc:
        appointments.schedule(
            actor=boss, application=make_app(boss), purpose="SITE_VISIT", **kwargs
        )
    assert exc.value.code == code


def test_a_visit_without_a_place_goes_to_the_address_on_the_form(boss):
    """B-151: the applicant was told "at 11:00, at ."."""
    from apps.notify.catalogue import _appointment_context

    app = make_app(boss)
    app.form_data = {"sections": {"premises": {"address": "১২ শেখ সাহেব বাজার রোড"}}}
    app.save(update_fields=["form_data"])
    appt = appointments.schedule(
        actor=boss, application=app, purpose="SITE_VISIT", day=tomorrow(), start_time=time(11, 0)
    )
    assert appt.location == "১২ শেখ সাহেব বাজার রোড"
    # an older appointment, saved without one
    Appointment.objects.filter(pk=appt.pk).update(location="")
    context = _appointment_context({"appointment": str(appt.pk)})
    assert context is not None
    assert context.values["place_name"]["bn"] == "আবেদনে দেওয়া ঠিকানা"


def test_purpose_state_duplicates_and_slot_rules(boss, centre):
    garage = make_app(boss)
    with pytest.raises(BusinessRuleError) as wrong:
        appointments.schedule(actor=boss, application=garage, purpose="DL_EXAM", day=tomorrow())
    assert wrong.value.code == "APPOINTMENT_PURPOSE_INVALID"
    for state in (S.FORM_OPEN, S.REJECTED, S.ISSUED, S.APP_FEE_DUE):
        with pytest.raises(BusinessRuleError) as closed:
            appointments.schedule(
                actor=boss,
                application=make_app(boss, state=state),
                purpose="SITE_VISIT",
                day=tomorrow(),
            )
        assert closed.value.code == "APPOINTMENT_APPLICATION_NOT_OPEN"
    appointments.schedule(actor=boss, application=garage, purpose="SITE_VISIT", day=tomorrow())
    with pytest.raises(BusinessRuleError) as twice:
        appointments.schedule(actor=boss, application=garage, purpose="SITE_VISIT", day=tomorrow(2))
    assert twice.value.code == "APPOINTMENT_EXISTS"
    # a slot of a place that is not used for this purpose, a closed one, and one in the past
    factory = make_app(boss, ApplicationType.MANUFACTURER_LICENCE)
    with pytest.raises(BusinessRuleError) as purpose:
        appointments.schedule(
            actor=boss,
            application=factory,
            purpose="FACTORY_VISIT",
            slot_id=slot_of(boss, centre).pk,
        )
    assert purpose.value.code == "SLOT_OTHER_PURPOSE"
    gone = slot_of(boss, centre, day=timezone.localdate() - timedelta(days=1))
    with pytest.raises(BusinessRuleError) as past:
        appointments.schedule(
            actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=gone.pk
        )
    assert past.value.code == "SLOT_PAST"
    shut = appointments.close_slot(actor=boss, slot=slot_of(boss, centre, day=tomorrow(5)))
    with pytest.raises(BusinessRuleError) as closed_slot:
        appointments.schedule(
            actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=shut.pk
        )
    assert closed_slot.value.code == "SLOT_CLOSED"


def test_reschedule_moves_the_place_and_keeps_the_history(boss, centre):
    first, second = slot_of(boss, centre), slot_of(boss, centre, day=tomorrow(2))
    appt = appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=first.pk
    )
    appt = appointments.reschedule(
        actor=boss, appointment=appt, slot_id=second.pk, reason="officer ill"
    )
    first.refresh_from_db()
    second.refresh_from_db()
    assert (first.booked, second.booked, appt.reschedule_count) == (0, 1, 1)
    history = list(appt.history.values_list("action", flat=True))
    assert history == ["SCHEDULED", "RESCHEDULED"]
    change = appt.history.last()
    assert change is not None
    assert change.reason == "officer ill"
    assert change.data["from"]["slot"] == str(first.pk)
    assert change.data["to"]["slot"] == str(second.pk)
    # to a free date and back: the slot place is given back
    appt = appointments.reschedule(actor=boss, appointment=appt, day=tomorrow(4))
    second.refresh_from_db()
    assert second.booked == 0 and appt.slot is None and appt.date == tomorrow(4)


def test_a_refused_move_keeps_the_old_place(boss, centre):
    mine = slot_of(boss, centre)
    full = slot_of(boss, centre, day=tomorrow(2), capacity=1)
    appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=full.pk
    )
    appt = appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=mine.pk
    )
    with pytest.raises(BusinessRuleError) as exc:
        appointments.reschedule(actor=boss, appointment=appt, slot_id=full.pk)
    assert exc.value.code == "SLOT_FULL"
    mine.refresh_from_db()
    assert mine.booked == 1


def test_cancel_needs_a_reason_and_frees_the_slot(boss, centre):
    slot = slot_of(boss, centre)
    appt = appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=slot.pk
    )
    with pytest.raises(BusinessRuleError) as no_reason:
        appointments.cancel(actor=boss, appointment=appt, reason=" ")
    assert no_reason.value.code == "REASON_REQUIRED"
    appt = appointments.cancel(actor=boss, appointment=appt, reason="holiday")
    slot.refresh_from_db()
    assert appt.status == AppointmentStatus.CANCELLED and slot.booked == 0
    with pytest.raises(BusinessRuleError) as done:
        appointments.cancel(actor=boss, appointment=appt, reason="again")
    assert done.value.code == "APPOINTMENT_NOT_OPEN"
    appointments.close_slot(actor=boss, slot=slot)  # nothing scheduled on it any more


def test_a_slot_with_appointments_cannot_be_closed(boss, centre):
    slot = slot_of(boss, centre)
    appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", slot_id=slot.pk
    )
    with pytest.raises(BusinessRuleError) as exc:
        appointments.close_slot(actor=boss, slot=slot)
    assert exc.value.code == "SLOT_HAS_BOOKINGS"


def test_done_or_missed_only_from_the_day(boss):
    appt = appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", day=tomorrow()
    )
    with pytest.raises(BusinessRuleError) as early:
        appointments.record_outcome(actor=boss, appointment=appt, status="DONE")
    assert early.value.code == "APPOINTMENT_TOO_EARLY"
    Appointment.objects.filter(pk=appt.pk).update(date=timezone.localdate())
    appt = appointments.record_outcome(actor=boss, appointment=appt, status="MISSED")
    assert appt.status == AppointmentStatus.MISSED
    assert list(appt.history.values_list("action", flat=True))[-1] == "MISSED"


def test_a_withdrawn_application_cancels_its_appointment_and_frees_the_slot(boss, centre):
    slot = slot_of(boss, centre)
    app = make_app(boss)
    appt = appointments.schedule(actor=boss, application=app, purpose="SITE_VISIT", slot_id=slot.pk)
    with transaction.atomic():
        locked = Application.objects.select_for_update().get(pk=app.pk)
        transitions.set_state(locked, S.WITHDRAWN, actor=boss)
    appt.refresh_from_db()
    slot.refresh_from_db()
    assert appt.status == AppointmentStatus.CANCELLED and slot.booked == 0
    assert appt.reason == "APPLICATION_WITHDRAWN"  # a code the screens translate
    assert EventLog.objects.filter(code="appointment.cancelled").exists()


def test_events_go_out_for_set_moved_and_cancelled_only(boss, centre):
    appt = appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", day=tomorrow()
    )
    appt = appointments.reschedule(actor=boss, appointment=appt, reason="same time")
    assert not EventLog.objects.filter(code="appointment.changed").exists()  # nothing moved
    appt = appointments.reschedule(actor=boss, appointment=appt, day=tomorrow(2))
    appointments.cancel(actor=boss, appointment=appt, reason="no longer needed")
    codes = list(
        EventLog.objects.filter(code__startswith="appointment.")
        .order_by("id")
        .values_list("code", flat=True)
    )
    assert codes == ["appointment.scheduled", "appointment.changed", "appointment.cancelled"]


def test_the_message_reaches_the_applicant_and_the_assigned_officers(boss, grant, centre):
    from apps.notify import audiences, catalogue, rendering

    grant(boss, "page.appointments")
    appt = appointments.schedule(
        actor=boss,
        application=make_app(boss),
        purpose="SITE_VISIT",
        slot_id=slot_of(boss, centre).pk,
        officer_ids=[boss.pk],
    )
    ctx = catalogue.build("appointment.scheduled", {"appointment": str(appt.pk)})
    assert ctx is not None and ctx.applicant == appt.application.applicant_person
    # the time is written in the reader's language (B-064)
    assert rendering.render("{{ start_time }}", ctx.values, "bn") == "১০:০০"  # noqa: RUF001
    assert rendering.render("{{ start_time }}", ctx.values, "en") == "10:00"
    assert ctx.values["place_name"] == {"bn": "পরীক্ষা কেন্দ্র", "en": "Exam Centre"}
    assert [r.user for r in audiences.resolve("ASSIGNED_OFFICERS", ctx)] == [boss]


def test_only_a_holder_of_appointments_can_be_assigned(boss, django_user_model):
    outsider = django_user_model.objects.create_user("out@dscc.local", "pw", user_type="STAFF")
    with pytest.raises(BusinessRuleError) as exc:
        appointments.schedule(
            actor=boss,
            application=make_app(boss),
            purpose="SITE_VISIT",
            day=tomorrow(),
            officer_ids=[outsider.pk],
        )
    assert exc.value.code == "APPOINTMENT_OFFICER_INVALID"


def test_the_purge_removes_appointments_and_runs_and_keeps_places_and_templates(
    boss, centre, settings
):
    from django.core.management import call_command

    from apps.licensing import checklists
    from apps.licensing.models import AppointmentPlace, ChecklistRun, ChecklistTemplate

    call_command("seed_checklist_templates", verbosity=0)
    app = make_app(boss)
    appointments.schedule(
        actor=boss, application=app, purpose="SITE_VISIT", slot_id=slot_of(boss, centre).pk
    )
    checklists.start_run(actor=boss, application=app, kind="GARAGE_SITE")
    settings.DEBUG = True
    settings.ALLOW_PURGE = True
    call_command("purge_demo_data", "--yes", verbosity=0)
    assert not Appointment.objects.exists() and not AppointmentSlot.objects.exists()
    assert not ChecklistRun.objects.exists()
    assert AppointmentPlace.objects.filter(pk=centre.pk).exists()
    assert ChecklistTemplate.objects.count() == 5


# ------------------------------------------------------------------ review fixes (X3.3 ★)


def test_new_officers_and_a_new_end_time_are_told(boss, grant, django_user_model):
    from apps.notify import audiences, catalogue

    grant(boss, "page.appointments")
    second = django_user_model.objects.create_user("two@dscc.local", "pw", user_type="STAFF")
    grant(second, "page.appointments")
    appt = appointments.schedule(
        actor=boss,
        application=make_app(boss),
        purpose="SITE_VISIT",
        day=tomorrow(),
        start_time=time(10, 0),
        officer_ids=[boss.pk],
    )
    appointments.reschedule(actor=boss, appointment=appt, officer_ids=[boss.pk, second.pk])
    row = EventLog.objects.filter(code="appointment.scheduled").order_by("id").last()
    assert row is not None and row.payload["only_officers"] == [str(second.pk)]
    ctx = catalogue.build("appointment.scheduled", row.payload)
    assert ctx is not None and ctx.applicant is None  # only the new officer
    assert [r.user for r in audiences.resolve("ASSIGNED_OFFICERS", ctx)] == [second]
    assert not EventLog.objects.filter(code="appointment.changed").exists()
    appt.refresh_from_db()
    appointments.reschedule(
        actor=boss, appointment=appt, day=appt.date, start_time=time(10, 0), end_time=time(12, 0)
    )
    assert EventLog.objects.filter(code="appointment.changed").count() == 1


def test_a_new_place_needs_its_time(boss, centre):
    appt = appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", day=tomorrow()
    )
    with pytest.raises(BusinessRuleError) as exc:
        appointments.reschedule(actor=boss, appointment=appt, location="elsewhere")
    assert exc.value.code == "APPOINTMENT_TIME_REQUIRED"


def test_the_reason_of_a_move_or_cancel_is_audited(boss):
    appt = appointments.schedule(
        actor=boss, application=make_app(boss), purpose="SITE_VISIT", day=tomorrow()
    )
    appointments.reschedule(actor=boss, appointment=appt, day=tomorrow(2), reason="officer ill")
    appointments.cancel(actor=boss, appointment=appt, reason="not needed")
    rows = AuditLog.objects.filter(entity="licensing.appointment", entity_id=str(appt.pk))
    assert [(r.after or {})["reason"] for r in rows.order_by("id")] == [
        "",
        "officer ill",
        "not needed",
    ]


def test_only_dscc_and_police_users_can_be_assigned(boss, grant, django_user_model):
    from apps.iam.models import Permission, Role, RolePermission, UserRole
    from apps.iam.services import organisations

    org = organisations.create_manufacturer_organisation(
        actor=boss, code="X33A", name_bn="ক", name_en="Maker"
    )
    outsider = django_user_model.objects.create_user(
        "assign@mfr.local", "pw", user_type="STAFF", organisation=org
    )
    role = Role.objects.create(
        code="mfr_assign", name_bn="প", name_en="P", organisation_kind="MANUFACTURER"
    )
    perm, _ = Permission.objects.get_or_create(
        code="page.appointments",
        defaults={"module": "licensing", "kind": "PAGE", "name_bn": "অ", "name_en": "A"},
    )
    RolePermission.objects.create(role=role, permission=perm)
    UserRole.objects.create(user=outsider, role=role)
    assert outsider not in appointments.assignable_officers()


def test_the_officer_list_tells_two_people_of_one_name_apart(boss, grant):
    from apps.iam.models import UserRole

    grant(boss, "page.appointments")
    row = next(o for o in appointments.officer_options() if o["id"] == str(boss.pk))
    held = [r.role for r in UserRole.objects.filter(user=boss).select_related("role")]
    assert held and row["role_bn"] == ", ".join(r.name_bn for r in held)
    assert row["role_en"] == ", ".join(r.name_en for r in held)


def test_a_started_slot_of_today_is_not_offered(boss, centre, grant):
    from rest_framework.test import APIClient

    grant(boss, "page.appointments")
    slot_of(boss, centre, day=timezone.localdate(), start=time(0, 0))
    later = slot_of(boss, centre, day=tomorrow())
    api = APIClient()
    api.force_authenticate(boss)
    rows = api.get("/api/v1/licensing/appointment-slots/?open=1").json()["results"]
    assert [r["id"] for r in rows] == [str(later.pk)]
    # TEMPORARY (ADR-X93): the demonstration aid also offers times that have begun or passed
    definition = settings_registry.get_def(demo.SETTING)
    assert definition is not None
    settings_store.save_current(demo.SETTING, True, group=definition.group)
    past = slot_of(boss, centre, day=timezone.localdate() - timedelta(days=2))
    url = f"/api/v1/licensing/appointment-slots/?open=1&from={timezone.localdate()}"
    rows = api.get(url).json()["results"]
    assert str(past.pk) in [r["id"] for r in rows] and len(rows) == 3


# ------------------------------------------------------------------ audit Phase X3


def test_moving_a_dated_visit_keeps_the_place_and_times_left_empty(boss):
    appt = appointments.schedule(
        actor=boss,
        application=make_app(boss),
        purpose="SITE_VISIT",
        day=tomorrow(),
        start_time=time(10, 0),
        end_time=time(11, 0),
        location="১২ নম্বর গ্যারেজ, লালবাগ",
    )
    moved = appointments.reschedule(actor=boss, appointment=appt, day=tomorrow(2))
    assert (moved.date, moved.start_time, moved.end_time, moved.location) == (
        tomorrow(2),
        time(10, 0),
        time(11, 0),
        "১২ নম্বর গ্যারেজ, লালবাগ",
    )


def test_a_start_time_already_past_today_is_refused(boss):
    with (
        time_machine.travel("2026-12-02 15:00+06:00", tick=False),
        pytest.raises(BusinessRuleError) as exc,
    ):
        appointments.schedule(
            actor=boss,
            application=make_app(boss),
            purpose="SITE_VISIT",
            day=timezone.localdate(),
            start_time=time(9, 0),
        )
    assert exc.value.code == "APPOINTMENT_DATE_INVALID"


def test_the_demonstration_aid_allows_past_dates_and_early_completion(boss, settings):
    """TEMPORARY (ADR-X93): a whole workflow can be shown in one sitting; never in production."""
    definition = settings_registry.get_def(demo.SETTING)
    assert definition is not None
    settings_store.save_current(demo.SETTING, True, group=definition.group)

    def book(day):
        return appointments.schedule(
            actor=boss, application=make_app(boss), purpose="SITE_VISIT", day=day
        )

    past = book(timezone.localdate() - timedelta(days=2))
    assert past.date < timezone.localdate()
    early = appointments.record_outcome(actor=boss, appointment=book(tomorrow()), status="DONE")
    assert early.status == AppointmentStatus.DONE
    settings.DEMO_DATES_POSSIBLE = False  # the production settings
    with pytest.raises(BusinessRuleError) as refused:
        book(timezone.localdate() - timedelta(days=2))
    assert refused.value.code == "APPOINTMENT_DATE_INVALID"
