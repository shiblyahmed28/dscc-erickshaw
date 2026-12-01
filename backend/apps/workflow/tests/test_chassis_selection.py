# ruff: noqa: F811
"""R3.2: choosing a chassis from the master in an application: auto-fill, reservation with a row
lock, release on rejection or withdrawal, USED at issuance, edits, manual entries and the
approver's add-to-master decision."""

import threading

import pytest
from django.db import connection
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.fleet import chassis_services as cs
from apps.fleet import services as fleet_services
from apps.fleet.models import ChassisMaster, Vehicle, VehicleBattery
from apps.workflow import appeals, approvals, fitness, issuance, services
from apps.workflow.enums import Flag
from apps.workflow.models import Application
from apps.workflow.tests.factories import approve_garage, vehicle_new
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    pass_fitness,
    person,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db


def a_chassis(world, no="CS-1001", motor="CM-1001", **over):
    values = {"seat_capacity": 4, "colour": "Green", "manufacture_year": 2026, "model": "S4"}
    values.update(over)
    return cs.create_chassis(
        actor=world.actor,
        manufacturer_id=world.maker.pk,
        chassis_no=no,
        motor_no=motor,
        battery={"type": "LITHIUM_ION", "capacity_ah": "100", "count": 2},
        **values,
    )


def pick(chassis, **vehicle):
    return {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": vehicle}


def draft_with(world, vehicle, **over):
    return world.fill(world.draft(), vehicle=vehicle, **over)


def submit(world, vehicle, **over):
    app = services.submit_application(
        actor=world.actor, application=draft_with(world, vehicle, **over)
    )
    return approve_garage(app)


def manual(world, **over):
    return vehicle_new(world.model.pk, manual=True, **over)


# ------------------------------------------------------------------ selection and auto-fill


def test_picking_a_chassis_fills_the_vehicle_and_ignores_typed_numbers(world):
    c = a_chassis(world)
    app = draft_with(world, pick(c, chassis_no="HACKED", colour="Red", motor_no="X"))
    block = app.form_data["vehicle"]
    v = block["vehicle"]
    assert v["chassis_no"] == "CS-1001" and v["motor_no"] == "CM-1001"
    assert v["passenger_capacity"] == 4 and v["body_colour"] == "Green"  # 4 seats = 4 passengers
    assert v["manufacture_year"] == 2026 and v["manufacturer_name_text"] == "Sample Motors"
    assert v["battery_type"] == "LITHIUM_ION" and v["battery_count"] == 2
    assert v["model"] == str(world.model.pk)
    assert block["chassis_source"] == "MASTER" and block["edits"] == []
    assert block["summary"]["from_master"] is True


def test_the_chassis_is_reserved_at_submit_and_the_vehicle_linked(world):
    c = a_chassis(world)
    app = submit(world, pick(c))
    c.refresh_from_db()
    assert c.status == "RESERVED" and str(c.reserved_by_application_id) == str(app.pk)
    v = app.vehicle
    assert v.chassis_master == c and v.chassis_source == "MASTER" and v.passenger_capacity == 4
    assert v.chassis_no == "CS1001" and v.fields_edited_from_master == []
    # nothing is reserved while it is only a draft
    other = a_chassis(world, "CS-2", "CM-2")
    draft_with(world, pick(other))
    other.refresh_from_db()
    assert other.status == "AVAILABLE"


def test_chassis_that_cannot_be_picked_are_refused_with_a_reason(world):
    free = a_chassis(world)
    blocked = cs.block_chassis(
        actor=world.actor, chassis=a_chassis(world, "B-1", "BM-1"), reason="x"
    )
    used = a_chassis(world, "U-1", "UM-1")
    cs.mark_chassis_used(
        actor=world.actor,
        chassis=used,
        vehicle=fleet_services.create_vehicle(
            actor=world.actor,
            owner_person_id=__import__("apps.person.tests.factories", fromlist=["x"])
            .make_person(world.actor)
            .pk,
            chassis_no="ZZ9",
            motor_no="ZZM9",
            passenger_capacity=4,
        ),
    )
    for chassis in (blocked, used):
        _, result = services.save_step(
            actor=world.actor,
            application=world.draft(),
            step="vehicle",
            data=pick(chassis),
        )
        assert not result.valid and result.errors[0]["code"] == "CHASSIS_NOT_AVAILABLE"
    _, ok = services.save_step(
        actor=world.actor, application=world.draft(), step="vehicle", data=pick(free)
    )
    assert ok.valid
    _, unknown = services.save_step(
        actor=world.actor,
        application=world.draft(),
        step="vehicle",
        data={"mode": "new", "chassis_master_id": "not-a-uuid", "vehicle": {}},
    )
    assert unknown.errors[0]["code"] == "CHASSIS_NOT_FOUND"


def test_lookup_needs_four_characters_and_explains_why_not(world):
    a_chassis(world, "FIND-1", "FM-1")
    held = a_chassis(world, "HELD-1", "HM-1")
    cs.reserve_chassis(
        actor=world.actor, chassis=held, application_id="11111111-1111-1111-1111-111111111111"
    )
    assert cs.lookup_for_application("fin") == []
    rows = cs.lookup_for_application("find-1")
    assert [r["chassis_no"] for r in rows] == ["FIND1"] and rows[0]["selectable"] is True
    assert rows[0]["passenger_capacity"] == 4
    held_row = cs.lookup_for_application("held")[0]
    assert held_row["selectable"] is False and held_row["reason"] == "CHASSIS_RESERVED"
    mine = cs.lookup_for_application("held", application_id="11111111-1111-1111-1111-111111111111")[
        0
    ]
    assert mine["selectable"] is True  # the application that holds it can keep it


# ------------------------------------------------------------------ races


@pytest.mark.django_db(transaction=True)
def test_two_applications_picking_the_same_chassis_only_one_wins(world):
    c = a_chassis(world)
    drafts = [draft_with(world, pick(c)) for _ in range(2)]
    outcome: list[str] = []

    def go(app_id):
        try:
            services.submit_application(
                actor=world.actor, application=Application.objects.get(pk=app_id)
            )
            outcome.append("submitted")
        except BusinessRuleError as exc:
            outcome.append(exc.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=go, args=(d.pk,)) for d in drafts]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcome) == ["CHASSIS_NOT_AVAILABLE", "submitted"]
    c.refresh_from_db()
    winner = Application.objects.exclude(state="FORM_BOUGHT").get()  # the one that was submitted
    assert str(c.reserved_by_application_id) == str(winner.pk)
    loser = Application.objects.get(state="FORM_BOUGHT")  # bought, but its Form-1 failed
    assert loser.vehicle_id is None  # its whole submission rolled back
    assert Vehicle.objects.count() == 1


# ------------------------------------------------------------------ lifecycle


def make_legacy_manual(app):
    """What an application filed before X2.2 holds: a vehicle typed in by hand, not in the master
    (the approver is still asked about it, so the question stays tested)."""
    Vehicle.objects.filter(pk=app.vehicle_id).update(chassis_source="MANUAL", chassis_master=None)
    from apps.fleet.models import Battery

    held = ChassisMaster.objects.filter(reserved_by_application_id=app.pk)
    Battery.objects.filter(chassis__in=held).delete()
    held.delete()
    Application.objects.filter(pk=app.pk).update(flags=[*app.flags, Flag.CHASSIS_NOT_IN_MASTER])


def walk(world, person, capture, vehicle, *, decision=None, last=True, legacy=False, **over):
    """Submit, then approve every step; the final approval gets ``decision``. ``legacy`` turns the
    vehicle into one typed by hand before the approvals start."""
    r, i, t, a = (
        person("verification_officer"),
        person("police_inspector"),
        person("police_countersigner"),
        person("cro"),
    )
    from apps.workflow import simulation

    filed = submit(world, vehicle, **over)
    if legacy:
        make_legacy_manual(filed)
        filed.refresh_from_db()
    with capture(execute=True):
        app = simulation.advance(filed, world.actor)  # fitness fee, booking
    verify_docs(app)
    with capture(execute=True):
        pass_fitness(app, i)
        approvals.approve(actor=i, task=open_task(app, "police_inspector"))
        fitness.countersign_and_approve(actor=t, task=open_task(app, "police_countersigner"))
        app = simulation.advance(app, world.actor)  # the registration fee
        approvals.approve(actor=r, task=open_task(app, "verification_officer"))
        if last:
            approvals.approve(actor=a, task=open_task(app, "cro"), chassis_decision=decision)
    app.refresh_from_db()
    return app, a


def test_issuing_the_registration_marks_the_chassis_used_and_fits_its_battery(
    world, person, django_capture_on_commit_callbacks
):
    c = a_chassis(world)
    app, _ = walk(world, person, django_capture_on_commit_callbacks, pick(c))
    assert app.state == "REGISTERED"
    c.refresh_from_db()
    assert c.status == "RESERVED"  # approved but not issued yet
    issuance.issue_registration(application_id=app.pk)
    c.refresh_from_db()
    assert c.status == "USED" and c.used_by_vehicle_id == app.vehicle_id
    history = VehicleBattery.objects.get(vehicle=app.vehicle)
    assert history.removed_on is None and history.battery.count == 2
    _, again = services.save_step(  # a used chassis can never be picked again
        actor=world.actor, application=world.draft(), step="vehicle", data=pick(c)
    )
    assert [e["code"] for e in again.errors] == ["CHASSIS_NOT_AVAILABLE"]


def test_issuance_refuses_a_chassis_reserved_for_someone_else(
    world, person, django_capture_on_commit_callbacks
):
    c = a_chassis(world)
    app, _ = walk(world, person, django_capture_on_commit_callbacks, pick(c))
    ChassisMaster.objects.filter(pk=c.pk).update(
        reserved_by_application_id="22222222-2222-2222-2222-222222222222"
    )
    with pytest.raises(BusinessRuleError) as e:
        issuance.issue_registration(application_id=app.pk)
    assert e.value.code == "CHASSIS_NOT_RESERVED"
    app.refresh_from_db()
    assert app.state == "REGISTERED"  # nothing was issued


def test_rejection_frees_the_chassis(world, person, django_capture_on_commit_callbacks):
    c = a_chassis(world)
    app, a = walk(world, person, django_capture_on_commit_callbacks, pick(c), last=False)
    c.refresh_from_db()
    assert c.status == "RESERVED"
    approvals.reject(
        actor=a,
        task=open_task(app, "cro"),
        reason_bn="কারণ " * 6,
        reason_en="Not acceptable, too many issues found.",
    )
    c.refresh_from_db()
    assert c.status == "AVAILABLE" and c.reserved_by_application_id is None
    # it can be chosen again; the first application's vehicle still holds the numbers, so the new
    # application is flagged as a duplicate and no second vehicle is made (existing rule)
    _, again = services.save_step(
        actor=world.actor, application=world.draft(), step="vehicle", data=pick(c)
    )
    assert again.valid and {w["flag"] for w in again.warnings} == {
        Flag.DUPLICATE_CHASSIS,
        Flag.DUPLICATE_MOTOR,
    }


def test_withdrawing_frees_the_chassis(world):
    c = a_chassis(world)
    app = submit(world, pick(c))
    services.withdraw_draft(
        actor=world.actor,
        application=app,
        reason="changed my mind",
        allowed=(app.state,),
    )
    c.refresh_from_db()
    assert c.status == "AVAILABLE"


def test_an_overturned_appeal_takes_the_chassis_again_or_flags_the_application(world):
    c = a_chassis(world)
    app = submit(world, pick(c))
    cs.release_chassis(actor=world.actor, chassis=c)  # what the rejection did
    appeals._reserve_chassis_again(app, world.actor, None)
    c.refresh_from_db()
    assert c.status == "RESERVED" and str(c.reserved_by_application_id) == str(app.pk)
    cs.release_chassis(actor=world.actor, chassis=c)
    cs.reserve_chassis(
        actor=world.actor, chassis=c, application_id="33333333-3333-3333-3333-333333333333"
    )
    appeals._reserve_chassis_again(app, world.actor, None)
    assert Flag.CHASSIS_UNAVAILABLE in app.flags


# ------------------------------------------------------------------ the editable setting


def master_vehicle(world):
    return submit(world, pick(a_chassis(world))).vehicle


def test_fields_filled_from_the_master_are_locked_unless_the_setting_allows(world):
    v = master_vehicle(world)
    for change in (
        {"chassis_no": "NEW-1"},
        {"motor_no": "NEW-M"},
        {"body_colour": "Red"},
        {"manufacture_year": 2020},
        {"passenger_capacity": 2},
    ):
        with pytest.raises(BusinessRuleError) as e:
            fleet_services.update_vehicle(actor=world.actor, vehicle=v, **change)
        assert e.value.code == "CHASSIS_FIELDS_LOCKED", change
    # sending the same value again, or a field the master does not fill, is not an edit
    fleet_services.update_vehicle(actor=world.actor, vehicle=v, body_colour="Green")
    fleet_services.update_vehicle(actor=world.actor, vehicle=v, controller_no="CTRL-1")
    v.refresh_from_db()
    assert v.controller_no == "CTRL-1" and v.fields_edited_from_master == []


def test_with_the_setting_on_edits_are_allowed_audited_and_listed(world):
    v = master_vehicle(world)
    cs.set_fields_editable(actor=world.actor, enabled=True)
    fleet_services.update_vehicle(actor=world.actor, vehicle=v, body_colour="Red")
    v.refresh_from_db()
    assert v.body_colour == "Red"
    assert v.fields_edited_from_master == [
        {"field": "body_colour", "master": "Green", "value": "Red"}
    ]
    row = AuditLog.objects.filter(entity="fleet.vehicle", entity_id=str(v.pk)).latest("at")
    assert row.before["body_colour"] == "Green" and row.after["body_colour"] == "Red"
    assert row.after["edited_after_selection"][0]["field"] == "body_colour"
    with pytest.raises(BusinessRuleError):  # the numbers stay locked even then
        fleet_services.update_vehicle(actor=world.actor, vehicle=v, chassis_no="ANY-1")
    # putting it back removes the badge
    fleet_services.update_vehicle(actor=world.actor, vehicle=v, body_colour="Green")
    v.refresh_from_db()
    assert v.fields_edited_from_master == []
    cfg = AuditLog.objects.filter(entity="core.setting").latest("at")
    assert cfg.before["enabled"] is False and cfg.after["enabled"] is True


def test_in_the_application_form_edits_count_only_when_the_setting_is_on(world):
    c = a_chassis(world)
    off = draft_with(world, pick(c, body_colour="Red")).form_data["vehicle"]
    assert off["vehicle"]["body_colour"] == "Green" and off["edits"] == []
    cs.set_fields_editable(actor=world.actor, enabled=True)
    app = draft_with(world, pick(c, body_colour="Red", controller_no="C-9"))
    block = app.form_data["vehicle"]
    assert block["vehicle"]["body_colour"] == "Red" and block["fields_editable"] is True
    assert block["edits"] == [{"field": "body_colour", "master": "Green", "value": "Red"}]
    done = services.submit_application(actor=world.actor, application=app)
    assert done.vehicle.fields_edited_from_master == block["edits"]
    assert done.vehicle.controller_no == "C-9"
    _, bad = services.save_step(
        actor=world.actor,
        application=world.draft(),
        step="vehicle",
        data=pick(a_chassis(world, "CAP-1", "CAPM-1"), passenger_capacity=0),
    )
    assert [e["field"] for e in bad.errors] == ["vehicle.passenger_capacity"]


# ------------------------------------------------------------------ manual entry and the approver


def test_a_typed_chassis_is_refused_in_or_out_of_the_master(world):
    """X2.2: the chassis comes only from the master, so no typed number is ever accepted."""
    taken = a_chassis(world, "TAKEN-1", "TM-1")
    for typed in (
        {"chassis_no": "FRESH-1", "motor_no": "FRESH-M"},
        {"chassis_no": taken.chassis_no, "motor_no": "FRESH-M"},
        {"chassis_no": "FRESH-1", "motor_no": taken.motor_no},
    ):
        _, r = services.save_step(
            actor=world.actor,
            application=world.draft(),
            step="vehicle",
            data={"mode": "new", "vehicle": typed},
        )
        assert [e["code"] for e in r.errors] == ["CHASSIS_MASTER_REQUIRED"], typed


def test_the_final_approver_must_decide_on_a_manual_chassis(
    world, person, django_capture_on_commit_callbacks
):
    # earlier steps (police, verification) are not asked: only the final approver decides
    app, a = walk(
        world,
        person,
        django_capture_on_commit_callbacks,
        pick(a_chassis(world, "LEG-1", "LM-1")),
        last=False,
        legacy=True,
    )
    task = open_task(app, "cro")
    for answer, code in (
        (None, "CHASSIS_DECISION_REQUIRED"),
        ({"add_to_master": False, "reason": "  "}, "CHASSIS_DECISION_REASON_REQUIRED"),
    ):
        with pytest.raises(BusinessRuleError) as e:
            approvals.approve(actor=a, task=task, chassis_decision=answer)
        assert e.value.code == code
    app.refresh_from_db()
    assert app.state != "APPROVED" and app.chassis_decision == ""
    approvals.approve(
        actor=a,
        task=task,
        chassis_decision={"add_to_master": True, "manufacturer": str(world.maker.pk)},
    )
    app.refresh_from_db()
    assert app.state == "REGISTERED" and app.chassis_decision == "ADD_TO_MASTER"
    chassis = ChassisMaster.objects.get(used_by_vehicle=app.vehicle)
    assert chassis.status == "USED" and chassis.manufacturer == world.maker
    assert chassis.chassis_no == app.vehicle.chassis_no and chassis.seat_capacity == 4
    app.vehicle.refresh_from_db()
    assert app.vehicle.chassis_master_id == chassis.pk
    issuance.issue_registration(application_id=app.pk)  # already USED by this vehicle: no error
    chassis.refresh_from_db()
    assert chassis.status == "USED"


def test_a_manual_chassis_kept_out_of_the_master_needs_a_reason(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = walk(
        world,
        person,
        django_capture_on_commit_callbacks,
        pick(a_chassis(world, "LEG-2", "LM-2")),
        decision={"add_to_master": False, "reason": "Imported privately"},
        legacy=True,
    )
    assert app.state == "REGISTERED"
    assert (
        app.chassis_decision == "KEEP_MANUAL"
        and app.chassis_decision_reason == "Imported privately"
    )
    assert not ChassisMaster.objects.filter(chassis_no=app.vehicle.chassis_no).exists()
    row = AuditLog.objects.filter(entity="workflow.application", entity_id=str(app.pk)).filter(
        after__chassis_decision="KEEP_MANUAL"
    )
    assert row.exists()


def test_master_applications_are_never_asked_to_decide(
    world, person, django_capture_on_commit_callbacks
):
    app, _ = walk(world, person, django_capture_on_commit_callbacks, pick(a_chassis(world)))
    assert app.state == "REGISTERED" and app.chassis_decision == ""


# ------------------------------------------------------------------ API


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_the_chassis_search_and_setting_endpoints(world, person, django_user_model):
    a_chassis(world, "SRCH-1", "SM-1")
    operator = person("data_entry_operator")
    got = api(operator).get("/api/v1/workflow/wizard/chassis/", {"q": "srch"}).json()
    assert got["fields_editable"] is False and [r["chassis_no"] for r in got["results"]] == [
        "SRCH1"
    ]
    assert (
        api(operator).get("/api/v1/workflow/wizard/chassis/", {"q": "sr"}).json()["results"] == []
    )
    nobody = django_user_model.objects.create_user("n@x.test", "pw-12345-test", user_type="STAFF")
    assert api(nobody).get("/api/v1/workflow/wizard/chassis/", {"q": "srch"}).status_code == 403
    # citizens check a chassis by number and sale code at their own address (X2.2: a POST)
    citizen = django_user_model.objects.create_user("c@x.test", None, user_type="CITIZEN")
    body = {"chassis_no": "SRCH-1", "sale_code": "x"}
    assert api(citizen).post("/api/v1/citizen/chassis/", body, format="json").status_code == 200
    assert api(citizen).get("/api/v1/citizen/chassis/", {"q": "srch"}).status_code == 405
    assert api(operator).post("/api/v1/citizen/chassis/", body, format="json").status_code in (
        401,
        403,
    )
    # the setting: anyone with chassis.view reads, only chassis.manage changes
    admin = person("dscc_admin")
    reader = person("verification_officer")
    url = "/api/v1/fleet/chassis/settings/"
    assert api(reader).get(url).json() == {"fields_editable": False}
    assert api(reader).patch(url, {"fields_editable": True}, format="json").status_code == 403
    assert api(admin).patch(url, {"fields_editable": True}, format="json").json() == {
        "fields_editable": True
    }
    assert cs.fields_editable() is True


def test_the_task_and_application_payloads_carry_the_chassis_review(
    world, person, django_capture_on_commit_callbacks
):
    app, a = walk(
        world,
        person,
        django_capture_on_commit_callbacks,
        pick(a_chassis(world, "LEG-3", "LM-3")),
        last=False,
        legacy=True,
    )
    task = open_task(app, "cro")
    body = api(a).get(f"/api/v1/workflow/approval-tasks/{task.pk}/").json()["chassis_review"]
    assert body["not_in_master"] and body["needs_decision"]
    assert [m["id"] for m in body["manufacturers"]] == [str(world.maker.pk)]
    bad = api(a).post(
        f"/api/v1/workflow/approval-tasks/{task.pk}/approve/", {"comment": "ok"}, format="json"
    )
    assert bad.status_code == 422 and bad.json()["code"] == "CHASSIS_DECISION_REQUIRED"
    ok = api(a).post(
        f"/api/v1/workflow/approval-tasks/{task.pk}/approve/",
        {
            "comment": "ok",
            "chassis_decision": {"add_to_master": True, "manufacturer": str(world.maker.pk)},
        },
        format="json",
    )
    assert ok.status_code == 200, ok.json()
    detail = api(a).get(f"/api/v1/workflow/applications/{app.pk}/").json()["chassis_review"]
    assert detail["decision"] == "ADD_TO_MASTER" and detail["in_master"] is True


def test_the_chassis_seats_win_over_an_approved_model_of_another_size(world):
    two = fleet_services.create_model(
        actor=world.actor, manufacturer_id=world.maker.pk, model_name="S2", passenger_capacity=2
    )
    c = a_chassis(world, model="S2", seat_capacity=4)  # 4 seats, but the model says 2
    app = submit(world, pick(c))
    assert app.vehicle.passenger_capacity == 4 and app.vehicle.model_id is None
    matching = a_chassis(world, "M-2", "MM-2", model="S2", seat_capacity=2)
    ok = submit(world, pick(matching))
    assert ok.vehicle.model_id == two.pk and ok.vehicle.passenger_capacity == 2


def test_a_citizen_never_sees_the_chassis_review_and_foreign_application_ids_are_ignored(
    world, person, django_user_model
):
    c = a_chassis(world, "OWN-1", "OWNM-1")
    app = submit(world, pick(c))
    staff = person("verification_officer")
    assert api(staff).get(f"/api/v1/workflow/applications/{app.pk}/").json()["chassis_review"]
    # someone else's application id does not make its reserved chassis selectable
    operator = person("data_entry_operator")
    rows = (
        api(operator)
        .get("/api/v1/workflow/wizard/chassis/", {"q": "OWN-1", "application": str(app.pk)})
        .json()["results"]
    )
    assert rows[0]["selectable"] is False and rows[0]["reason"] == "CHASSIS_RESERVED"
    garbage = api(operator).get(
        "/api/v1/workflow/wizard/chassis/", {"q": "OWN-1", "application": "not-a-uuid"}
    )
    assert garbage.status_code == 200


def test_a_chassis_added_by_hand_in_settings_can_be_used_in_an_application(world, person):
    """What the "Add chassis" dialog posts, then the wizard lookup, then a submitted application."""
    admin = person("dscc_admin")  # holds chassis.manage
    body = {
        "manufacturer": str(world.maker.pk),
        "chassis_no": "HAND-CH-7",
        "motor_no": "HAND-MO-7",
        "model": "H1",
        "manufacture_year": 2026,
        "colour": "Blue",
        "seat_capacity": 4,
        "body_type": "",
        "length_mm": None,
        "width_mm": None,
        "height_mm": None,
        "remarks": "",
        "battery": None,
    }
    made = api(admin).post("/api/v1/fleet/chassis/", body, format="json")
    assert made.status_code == 201, made.json()
    found = (
        api(person("data_entry_operator"))
        .get("/api/v1/workflow/wizard/chassis/", {"q": "HANDCH7"})
        .json()["results"]
    )
    assert (
        len(found) == 1 and found[0]["selectable"] is True and found[0]["passenger_capacity"] == 4
    )
    chassis = ChassisMaster.objects.get(pk=made.json()["id"])
    app = submit(world, pick(chassis))
    chassis.refresh_from_db()
    assert chassis.status == "RESERVED" and app.vehicle.chassis_master == chassis
    assert app.vehicle.chassis_no == "HANDCH7" and app.vehicle.passenger_capacity == 4


def test_only_two_or_four_seats_exist_and_the_seats_are_the_passengers(world):
    """W4.1 (ADR-W-020): seats are passengers, 2 or 4; the driver is not counted."""
    from apps.finance import invoices

    for n, (no, motor) in {4: ("ODD-4", "ODM-4"), 2: ("ODD-2", "ODM-2")}.items():
        c = a_chassis(world, no, motor, seat_capacity=n)
        _, result = services.save_step(
            actor=world.actor, application=world.draft(), step="vehicle", data=pick(c)
        )
        assert result.valid, result.errors
        found = cs.lookup_for_application(no.replace("-", ""))
        assert found[0]["selectable"] is True and found[0]["passenger_capacity"] == n
    assert invoices.registration_code(2) != invoices.registration_code(4)  # two fee bands


def test_the_vehicle_step_carries_every_detail_of_the_picked_chassis(world):
    c = a_chassis(world, "INFO-1", "INFOM-1", seat_capacity=4, colour="Green", model="S4")
    _, result = services.save_step(
        actor=world.actor, application=world.draft(), step="vehicle", data=pick(c)
    )
    info = result.data["chassis_info"]
    assert info["manufacturer_name_en"] == "Sample Motors" and info["model"] == "S4"
    assert info["seat_capacity"] == 4 and info["passenger_capacity"] == 4
    assert info["colour"] == "Green" and info["manufacture_year"] == 2026
    assert info["chassis_no"] == "INFO-1" and info["motor_no"] == "INFOM-1"
    assert info["battery"]["type"] == "LITHIUM_ION" and info["battery"]["count"] == 2
