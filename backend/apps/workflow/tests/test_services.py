import json
from datetime import date, timedelta

import pytest
import time_machine
from django.utils import timezone

from apps.core import calendar, pii
from apps.core.calendar_services import set_working_day
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.fleet.models import DriverAssignment, Vehicle, VehicleGarage, VehicleOwnership
from apps.geo.models import Garage
from apps.person import selectors as person_selectors
from apps.person.models import Person
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow import services, steps
from apps.workflow.enums import ApplicationState, EventType, Flag
from apps.workflow.models import Application, ApplicationDocument, ApplicationEvent
from apps.workflow.tests.factories import (
    World,
    app_file,
    documents_full,
    drivers_two,
    owner_new,
    person_input,
    vehicle_new,
    zone_garage,
)

pytestmark = pytest.mark.django_db

#: The day the workflow writes its deadlines in. The service computes a deadline on **the day it
#: runs**, so a test that ran across midnight would compare a deadline with yesterday's date and
#: fail. The clock is held on the day this module was imported, so the day the module knows and
#: the day the service sees are always the same one.
TODAY = timezone.localdate()
#: The moment the clock is held at — the import time of this module.
FROZEN_NOW = timezone.now()


@pytest.fixture(autouse=True)
def _the_same_day():
    """Hold the clock on the day this module was imported.

    The clock is **not** frozen: it still ticks, so the events of a timeline keep their order (the
    timeline is sorted by the time, and a frozen clock would leave every event with the same time
    and the order would come out of the UUIDs instead). Only the **day** is held, so a test that
    runs across midnight still sees the day it was written for.
    """
    with time_machine.travel(FROZEN_NOW, tick=True):
        yield


@pytest.fixture
def world(actor):
    return World(actor)


def codes(result):
    return [e["code"] for e in result.errors]


def flags(result):
    return [w["flag"] for w in result.warnings]


def save(actor, app, step, data):
    return services.save_step(actor=actor, application=app, step=step, data=data)


# ---------------------------------------------------------------- drafts


def test_a_draft_has_no_number_until_the_form_fee_is_paid(actor, world):
    from django.core.management import call_command

    from apps.workflow.tests.factories import BASIC

    call_command("seed_fees", verbosity=0)  # with no form fee active the number is issued at once

    app = world.unbought()
    assert app.application_no == "" and app.state == "DRAFT" and app.channel == "COUNTER"
    assert app.assisted_by == actor and app.created_by == actor
    assert [e.event for e in app.events.all()] == [EventType.CREATED]
    bought = world.draft()  # paid: the number is issued and Form-1 opens
    assert bought.application_no == f"APP-{TODAY.year}-000001" and bought.state == "FORM_BOUGHT"
    assert [e.event for e in bought.events.all()] == [
        EventType.CREATED,
        EventType.FORM_BOUGHT,
    ]
    assert world.draft().application_no.endswith("000002")
    with pytest.raises(BusinessRuleError) as e:
        services.start_draft(actor=actor, type="TRANSFER", basic=BASIC)
    assert e.value.code == "APPLICATION_TYPE_INVALID"


def test_a_draft_creates_no_people_vehicles_or_garages(actor, world):
    people, garages = Person.objects.count(), Garage.objects.count()
    app = world.fill(world.draft())
    assert app.form_data["valid"] == {s: True for s in steps.STEPS}
    assert (Person.objects.count(), Vehicle.objects.count(), Garage.objects.count()) == (
        people,
        0,
        garages,
    )
    assert (
        not VehicleOwnership.objects.exists()
        and app.applicant_person is None
        and app.vehicle is None
    )
    assert app.op_zone == world.zone  # the requested zone is known as soon as it is chosen


def test_a_half_filled_draft_is_saved_and_can_be_resumed(actor, world):
    app = world.draft()
    app, r = save(actor, app, "owner", owner_new())
    assert r.valid
    app, r = save(actor, app, "vehicle", {"mode": "new"})  # no chassis picked yet
    assert not r.valid and app.form_data["valid"] == {"owner": True, "vehicle": False}
    again = Application.objects.get(pk=app.pk)
    assert again.form_data["vehicle"]["mode"] == "new"
    assert again.form_data["owner"]["summary"]["name_bn"] == "রহিম উদ্দিন"


def test_a_new_persons_nid_is_never_stored_in_plain_text(actor, world):
    nid = fake_nid()
    app, _ = save(actor, world.draft(), "owner", owner_new(nid=nid))
    stored = json.dumps(app.form_data)
    assert nid not in stored and app.form_data["owner"]["person"]["nid_last4"] == nid[-4:]
    assert (
        pii.decrypt(
            __import__("base64").b64decode(app.form_data["owner"]["person"]["nid_encrypted"])
        )
        == nid
    )
    assert not any(nid in json.dumps([r.before, r.after]) for r in AuditLog.objects.all())


def test_unknown_step_and_non_draft_are_refused(actor, world):
    app = world.draft()
    with pytest.raises(BusinessRuleError) as e:
        save(actor, app, "nope", {})
    assert e.value.code == "STEP_UNKNOWN"
    services.withdraw_draft(actor=actor, application=app, reason="Applicant left")
    with pytest.raises(BusinessRuleError) as e:
        save(actor, app, "owner", owner_new())
    assert e.value.code == "APPLICATION_NOT_DRAFT"


def test_withdraw_needs_a_reason_and_keeps_the_row(actor, world):
    app = world.draft()
    with pytest.raises(BusinessRuleError):
        services.withdraw_draft(actor=actor, application=app, reason=" ")
    out = services.withdraw_draft(actor=actor, application=app, reason="Applicant left")
    assert (
        out.state == ApplicationState.WITHDRAWN and Application.objects.filter(pk=app.pk).exists()
    )
    assert out.events.latest("at").event == EventType.WITHDRAWN


# ---------------------------------------------------------------- owner step


def test_owner_age_is_a_blocking_error(actor, world):
    young = date(TODAY.year - 17, TODAY.month, 1)
    _, r = save(actor, world.draft(), "owner", owner_new(date_of_birth=young.isoformat()))
    assert "PERSON_TOO_YOUNG_OWNER" in codes(r) and not r.valid
    err = next(e for e in r.errors if e["code"] == "PERSON_TOO_YOUNG_OWNER")
    assert (err["message_bn"] and "18" in err["message_en"]) or "১৮" in err["message_bn"]
    adult = date(TODAY.year - 18, TODAY.month, 1)
    assert save(actor, world.draft(), "owner", owner_new(date_of_birth=adult.isoformat()))[1].valid


def test_owner_validation_errors_are_per_field(actor, world):
    _, r = save(
        actor, world.draft(), "owner", {"mode": "new", "person": {"nid": "12", "name_bn": ""}}
    )
    fields = {e["field"] for e in r.errors}
    assert {"person.nid", "person.name_bn", "person.date_of_birth", "person.gender"} <= fields
    _, r = save(actor, world.draft(), "owner", {})
    assert codes(r) == ["OWNER_REQUIRED"]
    _, r = save(
        actor,
        world.draft(),
        "owner",
        {"mode": "existing", "person_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert codes(r) == ["PERSON_NOT_FOUND"]


def test_a_known_nid_offers_the_existing_person(actor, world):
    known = make_person(actor, nid="9991234567")
    _, r = save(actor, world.draft(), "owner", owner_new(nid="৯৯৯১২৩৪৫৬৭"))
    err = next(e for e in r.errors if e["code"] == "PERSON_EXISTS")
    assert err["data"]["person_id"] == str(known.pk)
    app, r = save(actor, world.draft(), "owner", {"mode": "existing", "person_id": str(known.pk)})
    summary = app.form_data["owner"]["summary"]
    assert r.valid and "9991234567" not in str(summary)  # stored sealed in form_data
    assert pii.unseal(summary["nid_sealed"]) == "9991234567"
    assert Flag.NID_UNVERIFIED in flags(r)


def test_over_the_nid_limit_is_a_warning_not_an_error(actor, world):
    owner = make_person(actor, date_of_birth=date(1980, 1, 1))
    for _ in range(5):
        Application.objects.create(
            application_no=f"APP-T-{Application.objects.count()}",
            type="NEW",
            state="UNDER_DSCC_VERIFICATION",
            applicant_person=owner,
        )
    assert person_selectors.nid_registration_count(owner) == 5
    app, r = save(actor, world.draft(), "owner", {"mode": "existing", "person_id": str(owner.pk)})
    assert r.valid and Flag.OVER_NID_LIMIT in flags(r) and Flag.OVER_NID_LIMIT in app.flags
    warn = next(w for w in r.warnings if w["flag"] == Flag.OVER_NID_LIMIT)
    assert "5" in warn["message_en"] or "৫" in warn["message_bn"]
    # four open applications leave room for one more
    Application.objects.filter(applicant_person=owner).first().delete()
    assert Flag.OVER_NID_LIMIT not in flags(
        save(actor, world.draft(), "owner", {"mode": "existing", "person_id": str(owner.pk)})[1]
    )


def test_declared_registrations_elsewhere_count_too(actor, world):
    owner = make_person(actor, date_of_birth=date(1980, 1, 1), as_owner=True)
    owner.owner_profile.declared_regs_other_cc = 5
    owner.owner_profile.save()
    owner.refresh_from_db()
    assert person_selectors.nid_registration_count(owner) == 5
    assert Flag.OVER_NID_LIMIT in flags(
        save(actor, world.draft(), "owner", {"mode": "existing", "person_id": str(owner.pk)})[1]
    )


# ---------------------------------------------------------------- vehicle step


def test_a_new_or_regularised_vehicle_is_picked_from_the_master_never_typed(actor, world):
    typed = {
        "mode": "new",
        "vehicle": {"chassis_no": "A1", "motor_no": "B1", "passenger_capacity": 2},
    }
    for kind in ("NEW", "REGULARISE"):
        _, r = save(actor, world.draft(kind), "vehicle", typed)
        assert codes(r) == ["CHASSIS_MASTER_REQUIRED"], kind
    reg = world.draft("REGULARISE")
    app, r = save(
        actor, reg, "vehicle", {**vehicle_new(world.model.pk), "condition_notes": "Old but sound"}
    )
    assert r.valid and app.form_data["vehicle"]["condition_notes"] == "Old but sound"
    _, r = save(
        actor,
        world.draft("NEW"),
        "vehicle",
        {**vehicle_new(world.model.pk), "condition_notes": "x"},
    )
    assert r.valid and r.data["condition_notes"] == ""  # kept only for REGULARISE


def test_capacity_comes_from_the_chassis_and_a_withdrawn_model_is_not_a_default(actor, world):
    app, r = save(
        actor, world.draft(), "vehicle", vehicle_new(world.model.pk, passenger_capacity=2)
    )
    assert r.valid and app.form_data["vehicle"]["vehicle"]["passenger_capacity"] == 4
    assert app.form_data["vehicle"]["vehicle"]["model"] == str(world.model.pk)
    from apps.fleet import services as fs

    fs.withdraw_model(actor=actor, model=world.model, reason="Withdrawn")
    _, r = save(actor, world.draft(), "vehicle", vehicle_new(world.model.pk))
    assert r.valid and "model" not in r.data["vehicle"]  # the chassis stays, the model is gone


def test_duplicate_chassis_and_motor_are_flagged_not_blocked(actor, world):
    """A vehicle left by an earlier, rejected application holds the numbers of a picked chassis."""
    from apps.fleet import chassis_services
    from apps.fleet.tests.factories import make_row_vehicle

    chassis = chassis_services.create_chassis(
        actor=actor,
        manufacturer_id=world.maker.pk,
        chassis_no="DUP-1",
        motor_no="DUP-M1",
        seat_capacity=4,
    )
    existing = make_row_vehicle(chassis_no=chassis.chassis_no, motor_no=chassis.motor_no)
    pick = {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": {}}
    app, r = save(actor, world.draft(), "vehicle", pick)
    assert r.valid and set(flags(r)) == {Flag.DUPLICATE_CHASSIS, Flag.DUPLICATE_MOTOR}
    assert app.form_data["vehicle"]["duplicate_vehicle_ids"] == [str(existing.pk)]
    assert set(app.flags) >= {Flag.DUPLICATE_CHASSIS, Flag.DUPLICATE_MOTOR}


def test_vehicle_photos_must_be_vehicle_photos(actor, world):
    good = app_file("VEHICLE_PHOTO")
    app, r = save(
        actor,
        world.draft(),
        "vehicle",
        {**vehicle_new(world.model.pk), "photos": {"FRONT": str(good.pk)}},
    )
    assert r.valid and app.form_data["vehicle"]["photos"] == {"FRONT": str(good.pk)}
    _, r = save(
        actor,
        world.draft(),
        "vehicle",
        {
            **vehicle_new(world.model.pk),
            "photos": {"FRONT": str(app_file().pk), "TOP": str(good.pk)},
        },
    )
    assert [e["field"] for e in r.errors] == ["photos.FRONT", "photos.TOP"]


def test_an_existing_vehicle_can_be_chosen(actor, world):
    owner = make_person(actor, date_of_birth=date(1980, 1, 1))
    from apps.fleet import services as fs

    v = fs.create_vehicle(
        actor=actor,
        owner_person_id=owner.pk,
        chassis_no="EX-1",
        motor_no="EX-M1",
        passenger_capacity=2,
    )
    app, r = save(actor, world.draft(), "vehicle", {"mode": "existing", "vehicle_id": str(v.pk)})
    assert r.valid and app.form_data["vehicle"]["summary"]["chassis_no"] == "EX1"
    _, r = save(
        actor,
        world.draft(),
        "vehicle",
        {"mode": "existing", "vehicle_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert codes(r) == ["VEHICLE_NOT_FOUND"]
    assert codes(save(actor, world.draft(), "vehicle", {})[1]) == ["VEHICLE_REQUIRED"]


# ------------------------------------------------------- zone, drivers, documents, declaration


def test_zone_garage_step(actor, world):
    app, r = save(actor, world.draft(), "zone_garage", zone_garage(world.zone))
    assert r.valid and app.op_zone == world.zone and r.data["zone_summary"]["code"] == "Z9"
    _, r = save(actor, world.draft(), "zone_garage", {})
    assert {"ZONE_REQUIRED", "GARAGE_REQUIRED"} <= set(codes(r))
    typed = zone_garage(world.zone, garage={"mode": "new", "garage": {"name_bn": "ক", "lon": 90.4}})
    assert codes(save(actor, world.draft(), "zone_garage", typed)[1]) == ["GARAGE_REQUIRED"]
    existing = zone_garage(
        world.zone, garage={"mode": "existing", "garage_id": str(world.garage.pk)}
    )
    assert save(actor, world.draft(), "zone_garage", existing)[1].valid
    world.garage.status = "CLOSED"
    world.garage.save()
    assert "GARAGE_NOT_USABLE" in codes(save(actor, world.draft(), "zone_garage", existing)[1])


def test_zone_quota_full_is_a_warning(actor, world):
    world.zone.quota = 2
    world.zone.save()
    for i in range(2):
        Application.objects.create(
            application_no=f"APP-Q-{i}",
            type="NEW",
            state="UNDER_DSCC_VERIFICATION",
            op_zone=world.zone,
        )
    _, r = save(actor, world.draft(), "zone_garage", zone_garage(world.zone))
    assert r.valid and flags(r) == [Flag.QUOTA_FULL]
    assert "2/2" in r.warnings[0]["message_en"]
    world.zone.quota = None
    world.zone.save()
    assert flags(save(actor, world.draft(), "zone_garage", zone_garage(world.zone))[1]) == []


def test_driver_rules(actor, world):
    app = world.draft()
    _, r = save(actor, app, "drivers", drivers_two())
    assert r.valid
    _, r = save(actor, app, "drivers", {"drivers": []})
    assert r.valid  # X2.2: a driver is optional
    one = {"shift": "DAY", "who": "owner"}
    assert save(actor, app, "drivers", {"drivers": [one]})[1].valid
    assert save(actor, app, "drivers", {"drivers": [{"shift": "FULL", "who": "owner"}]})[1].valid
    full_plus = {
        "drivers": [
            {"shift": "FULL", "who": "owner"},
            {"shift": "DAY", "who": "new", "person": person_input()},
        ]
    }
    assert "DRIVER_SHIFTS_INVALID" in codes(save(actor, app, "drivers", full_plus)[1])
    same_shift = {
        "drivers": [
            {"shift": "DAY", "who": "owner"},
            {"shift": "DAY", "who": "new", "person": person_input()},
        ]
    }
    assert "DRIVER_SHIFTS_INVALID" in codes(save(actor, app, "drivers", same_shift)[1])
    three = {"drivers": [{"shift": s, "who": "owner"} for s in ("DAY", "NIGHT", "FULL")]}
    assert "DRIVER_SHIFTS_INVALID" in codes(save(actor, app, "drivers", three)[1])
    young = person_input(date_of_birth=date(TODAY.year - 15, 1, 1).isoformat())
    assert "PERSON_TOO_YOUNG_DRIVER" in codes(
        save(actor, app, "drivers", {"drivers": [{"shift": "DAY", "who": "new", "person": young}]})[
            1
        ]
    )
    p = make_person(actor, date_of_birth=date(1990, 1, 1))
    twice = {
        "drivers": [
            {"shift": "DAY", "who": "existing", "person_id": str(p.pk)},
            {"shift": "NIGHT", "who": "existing", "person_id": str(p.pk)},
        ]
    }
    assert "DRIVER_DUPLICATE" in codes(save(actor, app, "drivers", twice)[1])


def test_documents_checklist(actor, world):
    app = world.draft()
    _, r = save(actor, app, "documents", {})
    missing = {e["field"] for e in r.errors}
    # the fee receipt is no longer asked for: the form fee was recorded when the form was sold
    assert missing == {"items.nid_copy", "items.photo", "items.signature", "items.signed_form"}
    assert flags(r) == [Flag.MISSING_FITNESS]
    one_photo = documents_full()
    one_photo["items"].remove(next(i for i in one_photo["items"] if i["key"] == "photo"))
    assert "items.photo" in {e["field"] for e in save(actor, app, "documents", one_photo)[1].errors}
    _, r = save(actor, app, "documents", documents_full())
    assert r.valid and flags(r) == [Flag.MISSING_FITNESS]
    with_fitness = documents_full()
    with_fitness["items"].append({"key": "fitness_cert", "file_id": str(app_file().pk)})
    assert flags(save(actor, app, "documents", with_fitness)[1]) == []
    bad = documents_full()
    bad["items"].append({"key": "nope", "file_id": str(app_file().pk)})
    bad["items"].append({"key": "insurance", "file_id": str(app_file("OTHER").pk)})
    assert [e["code"] for e in save(actor, app, "documents", bad)[1].errors] == [
        "FIELD_INVALID",
        "DOCUMENT_FILE_INVALID",
    ]


def test_declaration_must_be_signed(actor, world):
    app = world.draft()
    assert codes(save(actor, app, "declaration", {})[1]) == ["DECLARATION_REQUIRED"]
    assert save(actor, app, "declaration", {"signed": True})[1].valid


# ---------------------------------------------------------------- submit


def test_submit_creates_exactly_the_expected_records(actor, world):
    app = world.fill(world.draft())
    done = services.submit_application(actor=actor, application=app)
    assert (
        done.state == ApplicationState.UNDER_DSCC_VERIFICATION
        and done.submitted_at
        and done.channel == "COUNTER"
    )
    owner = done.applicant_person
    assert owner and owner.owner_profile.owner_no.startswith("OWN-")
    v = done.vehicle
    assert v and v.status == "DRAFT" and v.op_zone == world.zone and v.passenger_capacity == 4
    assert VehicleOwnership.objects.get(vehicle=v).person == owner
    assert VehicleGarage.objects.filter(vehicle=v, is_primary=True).count() == 1
    garage = VehicleGarage.objects.get(vehicle=v).garage
    assert garage == world.garage and garage.ward == world.ward  # picked, never created (X2.2)
    assigns = DriverAssignment.objects.filter(vehicle=v)
    assert sorted(a.shift for a in assigns) == ["DAY", "NIGHT"] and all(
        a.period.lower == TODAY for a in assigns
    )
    # ADR-X89: naming a driver on a registration makes no driver profile
    assert not any(hasattr(a.driver_person, "driver_profile") for a in assigns)
    # X7.3: the submit creates the owner and the two drivers — three people. The world's garage
    # owner is a fourth, made by the fixture (a garage licence needs a person as its holder).
    assert Person.objects.count() == 4 and Garage.objects.filter(pk=garage.pk).exists()
    docs = list(done.documents.values_list("doc_type", "subtype", "reference"))
    assert sorted(d[0] for d in docs) == [
        "FEE_RECEIPT",
        "NID_COPY",
        "OTHER",
        "OTHER",
        "PHOTO",
        "PHOTO",
    ]
    assert (
        ("OTHER", "SIGNATURE", "") in docs
        and ("OTHER", "SIGNED_FORM", "") in docs
        and any(d[2] == "R-1001" for d in docs)
    )
    assert done.flags == [Flag.NID_UNVERIFIED, Flag.MISSING_FITNESS]
    assert [e.event for e in done.events.all()] == [
        EventType.CREATED,
        EventType.FORM_BOUGHT,
        EventType.SUBMITTED,
    ]
    row = AuditLog.objects.get(action=AuditAction.SUBMIT)
    assert (
        row.entity_id == str(done.pk)
        and row.after["state"] == ApplicationState.UNDER_DSCC_VERIFICATION
    )
    # the saved encrypted NIDs are dropped once the people exist
    assert "nid_encrypted" not in json.dumps(done.form_data)
    assert done.form_data["owner"]["mode"] == "existing" and done.form_data["owner"][
        "person_id"
    ] == str(owner.pk)


def test_the_sla_date_is_30_working_days_and_respects_holidays(actor, world):
    first = services.submit_application(actor=actor, application=world.fill(world.draft()))
    assert first.sla_due_on == calendar.add_working_days(TODAY, 30)
    tomorrow_working = calendar.next_working_day(TODAY)
    set_working_day(actor=actor, day=tomorrow_working, is_working_day=False, reason="Test holiday")
    second = services.submit_application(actor=actor, application=world.fill(world.draft()))
    assert second.sla_due_on > first.sla_due_on
    assert second.sla_due_on == calendar.add_working_days(TODAY, 30)


def test_submit_with_errors_names_the_failing_steps(actor, world):
    app = world.fill(world.draft(), declaration={"signed": False})
    with pytest.raises(BusinessRuleError) as e:
        services.submit_application(actor=actor, application=app)
    assert e.value.code == "STEP_INVALID" and list(e.value.data["steps"]) == ["declaration"]
    assert e.value.data["steps"]["declaration"][0]["message_bn"]
    bare = world.draft()
    with pytest.raises(BusinessRuleError) as e:
        services.submit_application(actor=actor, application=bare)
    assert set(e.value.data["steps"]) == set(steps.STEPS) - {"drivers"}  # a driver is optional


def test_an_underage_owner_blocks_submit(actor, world):
    young = date(TODAY.year - 17, TODAY.month, 1).isoformat()
    app = world.fill(world.draft(), owner=owner_new(date_of_birth=young))
    with pytest.raises(BusinessRuleError) as e:
        services.submit_application(actor=actor, application=app)
    assert "PERSON_TOO_YOUNG_OWNER" in [x["code"] for x in e.value.data["steps"]["owner"]]


def test_a_failure_in_the_last_step_leaves_no_partial_records(actor, world, monkeypatch):
    app = world.fill(world.draft())
    before = (Person.objects.count(), Vehicle.objects.count(), Garage.objects.count())
    real = services.fleet_services.assign_driver
    calls = {"n": 0}

    def explode(**kw):
        calls["n"] += 1
        if calls["n"] == 2:
            raise (
                BusinessRuleError.from_code("ASSIGNMENT_VEHICLE_SHIFT_TAKEN", shift="night")
                if False
                else BusinessRuleError("BOOM", "ব্যর্থ", "boom")
            )
        return real(**kw)

    monkeypatch.setattr(services.fleet_services, "assign_driver", explode)
    with pytest.raises(BusinessRuleError) as e:
        services.submit_application(actor=actor, application=app)
    assert e.value.code == "BOOM" and e.value.data["step"] == "drivers"
    assert (Person.objects.count(), Vehicle.objects.count(), Garage.objects.count()) == before
    assert (
        not VehicleOwnership.objects.exists()
        and not DriverAssignment.objects.exists()
        and not ApplicationDocument.objects.exists()
    )
    again = Application.objects.get(pk=app.pk)
    assert again.state == "FORM_BOUGHT" and again.applicant_person is None
    assert again.submitted_at is None
    assert [e.event for e in again.events.all()] == [EventType.CREATED, EventType.FORM_BOUGHT]
    assert not AuditLog.objects.filter(action=AuditAction.SUBMIT).exists()
    monkeypatch.undo()
    assert (
        services.submit_application(actor=actor, application=again).state
        == ApplicationState.UNDER_DSCC_VERIFICATION
    )  # the draft is intact


def test_a_duplicate_vehicle_is_flagged_and_no_second_vehicle_is_created(actor, world):
    from apps.fleet import chassis_services
    from apps.fleet.tests.factories import make_row_vehicle

    chassis = chassis_services.create_chassis(
        actor=actor,
        manufacturer_id=world.maker.pk,
        chassis_no="DUP-9",
        motor_no="DUP-M9",
        seat_capacity=4,
    )
    existing = make_row_vehicle(chassis_no=chassis.chassis_no, motor_no=chassis.motor_no)
    pick = {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": {}}
    app = world.fill(world.draft(), vehicle=pick)
    done = services.submit_application(actor=actor, application=app)
    assert (
        done.state == ApplicationState.UNDER_DSCC_VERIFICATION
        and done.vehicle is None
        and Flag.DUPLICATE_CHASSIS in done.flags
    )
    assert Vehicle.objects.count() == 1 and Vehicle.objects.get().pk == existing.pk
    assert not DriverAssignment.objects.exists()  # nothing to assign them to yet
    event = done.events.get(event=EventType.SUBMITTED)
    assert (
        event.data["duplicate_vehicle_ids"] == [str(existing.pk)]
        and event.data["vehicle_id"] is None
    )
    assert done.applicant_person is not None and done.documents.count() >= 4


def test_existing_person_vehicle_and_garage_are_reused(actor, world):
    owner = make_person(actor, date_of_birth=date(1980, 1, 1), as_owner=True)
    driver = make_person(actor, date_of_birth=date(1990, 1, 1))
    from apps.fleet import services as fs

    v = fs.create_vehicle(
        actor=actor,
        owner_person_id=owner.pk,
        chassis_no="RE-1",
        motor_no="RE-M1",
        passenger_capacity=4,
    )
    people, vehicles, garages = (
        Person.objects.count(),
        Vehicle.objects.count(),
        Garage.objects.count(),
    )
    app = world.fill(
        world.draft("REGULARISE"),
        owner={"mode": "existing", "person_id": str(owner.pk)},
        vehicle={
            "mode": "existing",
            "vehicle_id": str(v.pk),
            "condition_notes": "On the road since 2024",
        },
        zone_garage=zone_garage(
            world.zone, garage={"mode": "existing", "garage_id": str(world.garage.pk)}
        ),
        drivers={"drivers": [{"shift": "FULL", "who": "existing", "person_id": str(driver.pk)}]},
    )
    done = services.submit_application(actor=actor, application=app)
    assert (done.applicant_person, done.vehicle) == (owner, v)
    assert (Person.objects.count(), Vehicle.objects.count(), Garage.objects.count()) == (
        people,
        vehicles,
        garages,
    )
    assert VehicleGarage.objects.get(vehicle=v).garage == world.garage
    assert DriverAssignment.objects.get(vehicle=v).driver_person == driver
    assert (
        done.type == "REGULARISE"
        and done.form_data["vehicle"]["condition_notes"] == "On the road since 2024"
    )


def test_the_owner_can_be_the_driver_and_a_picked_garage_keeps_its_own_owner(actor, world):
    app = world.fill(
        world.draft(),
        drivers={"drivers": [{"shift": "FULL", "who": "owner"}]},
        zone_garage=zone_garage(world.zone, owner_is_garage_owner=False),
    )
    done = services.submit_application(actor=actor, application=app)
    owner = done.applicant_person
    assert not hasattr(owner, "driver_profile")  # ADR-X89
    assert DriverAssignment.objects.get().driver_person == owner
    # X7.3: the world's garage has an owner of its own (a garage licence needs a holder), and
    # the submit does not make the applicant that owner — the garage keeps its own.
    garage_owner = VehicleGarage.objects.get().garage.owner_person
    assert garage_owner is not None and garage_owner != owner


def test_submitting_twice_is_refused(actor, world):
    done = services.submit_application(actor=actor, application=world.fill(world.draft()))
    with pytest.raises(BusinessRuleError) as e:
        services.submit_application(actor=actor, application=done)
    assert e.value.code == "APPLICATION_NOT_DRAFT"


def test_nid_count_includes_the_submitted_application(actor, world):
    done = services.submit_application(actor=actor, application=world.fill(world.draft()))
    assert person_selectors.nid_registration_count(done.applicant_person) == 1
    done.state = "WITHDRAWN"
    done.save()
    assert person_selectors.nid_registration_count(done.applicant_person) == 0
    assert (
        ApplicationEvent.objects.filter(application=done).count() == 3
        and set(range(1))
        and timedelta(days=0) == timedelta()
    )


def test_resaving_an_unchanged_new_person_keeps_the_stored_nid(actor, world):
    nid = fake_nid()
    app, _ = save(actor, world.draft(), "owner", owner_new(nid=nid))
    block = json.loads(json.dumps(app.form_data["owner"]))
    for key in ("nid_encrypted", "nid_hash"):
        block["person"].pop(key)  # what the browser holds
    again, r = save(actor, app, "owner", block)
    assert (
        r.valid
        and pii.decrypt(
            __import__("base64").b64decode(again.form_data["owner"]["person"]["nid_encrypted"])
        )
        == nid
    )
    # a different last four digits is not trusted: no NID is kept (it cannot be forged), and the
    # person is treated as entered without one (flagged NID_MISSING)
    block["person"]["nid_last4"] = "0000"
    forged_app, forged = save(actor, app, "owner", block)
    stored = forged_app.form_data["owner"]["person"]
    assert "nid_hash" not in stored and "nid_encrypted" not in stored
    assert [w["flag"] for w in forged.warnings] == ["NID_MISSING"]
    drivers = {
        "drivers": [
            {
                "shift": "DAY",
                "who": "new",
                # a NID of its own: ``fake_nid`` is a counter, so ``nid`` with its last digit
                # changed can be the very number the next fixture person gets (a failure that
                # depended on the worker the test ran on, seen in the X9.1 ``make ci``)
                "person": person_input(nid=fake_nid()),
            }
        ]
    }
    app, r = save(actor, app, "drivers", drivers)
    sent = json.loads(json.dumps(app.form_data["drivers"]))
    for entry in sent["drivers"]:
        entry["person"].pop("nid_encrypted")
        entry["person"].pop("nid_hash")
    assert save(actor, app, "drivers", sent)[1].valid
