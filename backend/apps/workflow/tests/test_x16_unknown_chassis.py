# ruff: noqa: F811  (fixtures are imported and used by name)
"""X16: a chassis that is not in the master (CHASSIS_ALLOW_UNKNOWN), the flag, the approver's
decision, and the protections that may be switched off in the application chain."""

import uuid
from datetime import timedelta

import pytest

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.fleet import chassis_policy
from apps.fleet import services as fleet_services
from apps.fleet.models import ChassisMaster, Vehicle
from apps.workflow import (
    approvals,
    checks,
    form1,
    letters,
    services,
    steps,
    transitions,
    typed_vehicles,
)
from apps.workflow.chassis_review import build as review
from apps.workflow.enums import Channel, Flag
from apps.workflow.models import Application, CheckResult
from apps.workflow.tests.test_chassis_selection import (
    a_chassis,
    draft_with,
    pick,
    submit,
    walk,
)
from apps.workflow.tests.test_engine import masters, open_task, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db


def switch(key: str, on: bool) -> None:
    settings_store.save_current(key, on, group="chassis", actor=None, reason="test")


def allow_unknown() -> None:
    switch("CHASSIS_ALLOW_UNKNOWN", True)


def typed(**over):
    """The vehicle step of an application whose chassis the master does not have."""
    manual = {
        "chassis_no": "NEW-1001",
        "motor_no": "NEW-M1001",
        "manufacturer_name_text": "Local Maker",
        "model_name_text": "LM-1",
        "body_colour": "Blue",
        "manufacture_year": 2026,
        "passenger_capacity": 4,
        **over,
    }
    return {"mode": "new", "manual": manual, "vehicle": {}}


def save(world, data):
    return services.save_step(
        actor=world.actor, application=world.draft(), step="vehicle", data=data
    )[1]


def codes(result) -> list[str]:
    return [e["code"] for e in result.errors]


# ------------------------------------------------------------------ the setting is off


def test_a_typed_chassis_is_refused_while_the_setting_is_off(world):
    assert codes(save(world, typed())) == ["CHASSIS_MASTER_REQUIRED"]


# ------------------------------------------------------------------ the setting is on


def test_a_typed_chassis_is_accepted_with_the_flag_and_never_creates_a_master_record(world):
    allow_unknown()
    result = save(world, typed())
    assert result.valid and [w["flag"] for w in result.warnings] == ["CHASSIS_NOT_IN_MASTER"]
    block = result.data
    assert block["chassis_source"] == "MANUAL" and block["summary"]["from_master"] is False
    assert block["vehicle"]["chassis_no"] == "NEW-1001"  # as typed; the register normalises
    assert not ChassisMaster.objects.filter(chassis_no="NEW1001").exists()


@pytest.mark.parametrize(
    "bad",
    [
        {"chassis_no": ""},
        {"motor_no": ""},
        {"manufacturer_name_text": " "},
        {"model_name_text": ""},
        {"body_colour": ""},
        {"manufacture_year": 1850},
        {"passenger_capacity": 3},
    ],
)
def test_every_field_of_a_typed_chassis_is_needed(world, bad):
    allow_unknown()
    assert not save(world, typed(**bad)).valid


def test_the_list_of_faults_names_the_field(world):
    """X18 B-118: "this value is not valid" under the step did not say which of seven."""
    allow_unknown()
    result = save(world, typed(manufacture_year=1850))
    assert [e["message_en"] for e in result.errors] == [
        "Year of manufacture: This value is not valid."
    ]


def test_the_submitted_application_carries_the_flag_the_check_and_the_review(world):
    allow_unknown()
    app = submit(world, typed())
    vehicle = app.vehicle
    assert vehicle.chassis_source == "MANUAL" and vehicle.chassis_master_id is None
    assert vehicle.model_name_text == "LM-1" and vehicle.manufacturer_name_text == "Local Maker"
    assert vehicle.passenger_capacity == 4 and vehicle.chassis_no == "NEW1001"
    assert Flag.CHASSIS_NOT_IN_MASTER in app.flags
    result = CheckResult.objects.get(application=app, code="CHASSIS_NOT_IN_MASTER")
    assert result.status == "WARN"
    shown = review(app, final_step=True)
    assert shown["not_in_master"] is True and shown["needs_decision"] is True
    assert shown["model_name"] == "LM-1" and shown["chassis_no"] == "NEW-1001"
    assert shown["manufacturers"]  # the approver picks the maker to add it under
    context = form1.build_context(app)
    assert context["chassis_typed"] is True and context["model_name"] == "LM-1"


def test_a_master_application_has_no_flag(world):
    app = submit(world, pick(a_chassis(world, "OK-1001", "OK-M1001")))
    assert Flag.CHASSIS_NOT_IN_MASTER not in app.flags
    assert checks.CHECKS["CHASSIS_NOT_IN_MASTER"](app)[0] == "PASS"
    assert form1.build_context(app)["chassis_typed"] is False


def test_a_number_that_is_a_free_master_chassis_is_told_to_be_picked(world):
    allow_unknown()
    a_chassis(world, "FREE-1001", "FREE-M1001")
    assert codes(save(world, typed(chassis_no="free 1001"))) == ["CHASSIS_EXISTS_PICK"]
    # the typed chassis number is not the one in the master: the message names the motor number
    motor = save(world, typed(motor_no="free-m1001"))
    assert codes(motor) == ["MOTOR_EXISTS_IN_MASTER"]
    assert motor.errors[0]["field"] == "manual.motor_no"


def test_a_number_the_master_holds_for_someone_else_is_refused_and_staff_see_why(world):
    allow_unknown()
    held = a_chassis(world, "HELD-1001", "HELD-M1001")
    ChassisMaster.objects.filter(pk=held.pk).update(
        status="RESERVED", reserved_by_application_id=uuid.uuid4()
    )
    assert codes(save(world, typed(chassis_no="HELD-1001"))) == ["CHASSIS_NOT_AVAILABLE"]


def test_a_number_of_an_existing_vehicle_is_refused_whatever_the_setting(world):
    from apps.fleet.tests.factories import make_row_vehicle

    allow_unknown()
    other = make_row_vehicle()
    Vehicle.objects.filter(pk=other.pk).update(chassis_no="TAKEN9", motor_no="TAKENM9")
    assert codes(save(world, typed(chassis_no="taken-9"))) == ["CHASSIS_VEHICLE_EXISTS"]
    motor = save(world, typed(motor_no="TAKEN-M9"))
    assert codes(motor) == ["CHASSIS_VEHICLE_EXISTS"]
    assert motor.errors[0]["field"] == "manual.motor_no"
    assert "motor" in motor.errors[0]["message_en"]
    assert not Vehicle.objects.filter(chassis_no="NEW1001").exists()


def test_a_citizen_gets_the_neutral_refusal_for_every_number_that_stops_a_typed_chassis(world):
    """Rule 19: nothing of the master or the register is said to a citizen."""
    from apps.fleet.tests.factories import make_row_vehicle

    allow_unknown()
    held = a_chassis(world, "HELD-2001", "HELD-M2001")
    ChassisMaster.objects.filter(pk=held.pk).update(
        status="RESERVED", reserved_by_application_id=uuid.uuid4()
    )
    free = a_chassis(world, "FREE-2001", "FREE-M2001")
    other = make_row_vehicle()
    Vehicle.objects.filter(pk=other.pk).update(chassis_no="TAKEN2", motor_no="TAKENM2")
    app = world.draft()
    Application.objects.filter(pk=app.pk).update(channel=Channel.ONLINE)
    app.refresh_from_db()
    answers = []
    for number in ("HELD-2001", free.chassis_no, "TAKEN-2"):
        out = steps.validate_vehicle(app, typed(chassis_no=number))
        answers.append([(e["code"], e["message_en"], e["message_bn"]) for e in out.errors])
    assert answers[0] == answers[1] == answers[2] and answers[0][0][0] == "CITIZEN_NEUTRAL_REFUSAL"
    assert fleet_services.find_duplicates(chassis_no="TAKEN2")
    # the review of X16 (M3): each typed number is a lookup, written down without the number
    from apps.core.models import AuditLog

    rows = list(AuditLog.objects.filter(entity="fleet.chassis_lookup"))
    assert len(rows) == 3
    assert all(r.after == {"found": True, "manual": True} for r in rows)
    assert "HELD" not in str([r.after for r in rows])


# ------------------------------------------------------------------ the approver decides


def test_approval_waits_for_the_add_to_master_answer_and_add_creates_the_record(
    world, person, django_capture_on_commit_callbacks
):
    allow_unknown()
    app, approver = walk(world, person, django_capture_on_commit_callbacks, typed(), last=False)
    task = open_task(app, "cro")
    with pytest.raises(BusinessRuleError) as e:
        approvals.approve(actor=approver, task=task)
    assert e.value.code == "CHASSIS_DECISION_REQUIRED"
    approvals.approve(
        actor=approver,
        task=task,
        chassis_decision={"add_to_master": True, "manufacturer": str(world.maker.pk)},
    )
    app.refresh_from_db()
    assert app.state == "REGISTERED" and app.chassis_decision == "ADD_TO_MASTER"
    chassis = ChassisMaster.objects.get(chassis_no="NEW1001")
    assert chassis.status == "USED" and chassis.manufacturer == world.maker
    assert chassis.model == "LM-1" and chassis.used_by_vehicle_id == app.vehicle_id
    assert Flag.CHASSIS_NOT_IN_MASTER in app.flags  # how it arrived is not forgotten


def test_the_approver_may_keep_it_out_of_the_master_with_a_reason(
    world, person, django_capture_on_commit_callbacks
):
    allow_unknown()
    app, _ = walk(
        world,
        person,
        django_capture_on_commit_callbacks,
        typed(chassis_no="NEW-2001", motor_no="NEW-M2001"),
        decision={"add_to_master": False, "reason": "Imported privately"},
    )
    assert app.state == "REGISTERED" and app.chassis_decision == "KEEP_MANUAL"
    assert not ChassisMaster.objects.filter(chassis_no="NEW2001").exists()


def test_the_approver_may_reject_an_application_with_a_typed_chassis(
    world, person, django_capture_on_commit_callbacks
):
    """The prompt's "reject" answer is the ordinary rejection (ADR-X118): it needs a reason in both
    languages, ends the application and adds nothing to the master."""
    allow_unknown()
    app, approver = walk(
        world,
        person,
        django_capture_on_commit_callbacks,
        typed(chassis_no="NEW-2002", motor_no="NEW-M2002"),
        last=False,
    )
    rejected = approvals.reject(
        actor=approver,
        task=open_task(app, "cro"),
        reason_bn="চেসিস নম্বর যানবাহনের সঙ্গে মেলেনি",
        reason_en="The chassis number does not match the vehicle",
    )
    assert rejected.state == "REJECTED"
    assert not ChassisMaster.objects.filter(chassis_no="NEW2002").exists()


def test_a_cancelled_application_gives_the_typed_numbers_back(world):
    allow_unknown()
    app = submit(world, typed())
    vehicle = app.vehicle
    # as the registration-fee deadline does (workflow/regfee.py)
    transitions.set_state(app, "CANCELLED", note="registration fee not paid by the deadline")
    vehicle.refresh_from_db()
    assert vehicle.status == "CANCELLED" and vehicle.chassis_no.startswith("NEW1001~")
    assert vehicle.chassis_no_raw == "NEW-1001"  # as typed: nothing is lost
    assert not fleet_services.find_duplicates(chassis_no="NEW-1001", motor_no="NEW-M1001")


def test_a_rejected_application_keeps_the_numbers_until_no_appeal_is_possible(
    world, person, django_capture_on_commit_callbacks
):
    allow_unknown()
    app, approver = walk(
        world,
        person,
        django_capture_on_commit_callbacks,
        typed(chassis_no="NEW-3003", motor_no="NEW-M3003"),
        last=False,
    )
    app = approvals.reject(
        actor=approver,
        task=open_task(app, "cro"),
        reason_bn="চেসিস নম্বর যানবাহনের সঙ্গে মেলেনি",
        reason_en="The chassis number does not match the vehicle",
    )
    last_day = letters.appeal_deadline(app)
    assert typed_vehicles.void_after_appeal_window(last_day) == 0
    assert fleet_services.find_duplicates(chassis_no="NEW-3003")
    assert typed_vehicles.void_after_appeal_window(last_day + timedelta(days=1)) == 1
    assert not fleet_services.find_duplicates(chassis_no="NEW-3003", motor_no="NEW-M3003")


def test_switching_the_setting_off_later_does_not_touch_an_application_already_submitted(
    world, person, django_capture_on_commit_callbacks
):
    allow_unknown()
    filed = submit(world, typed(chassis_no="NEW-3001", motor_no="NEW-M3001"))
    switch("CHASSIS_ALLOW_UNKNOWN", False)
    assert Flag.CHASSIS_NOT_IN_MASTER in filed.flags
    # a new draft can no longer type a chassis
    assert codes(save(world, typed(chassis_no="NEW-3002", motor_no="NEW-M3002"))) == [
        "CHASSIS_MASTER_REQUIRED"
    ]
    # the one already filed goes on and is decided as before
    filed.refresh_from_db()
    assert filed.vehicle.chassis_source == "MANUAL"


# ------------------------------------------------------------------ switches in the chain

# ---------------------------------------------------------- switches in the application chain

ALL = (
    "CHASSIS_PROTECT_SALE_CODE",
    "CHASSIS_PROTECT_FREEZE_ON_FAILED_ATTEMPTS",
    "CHASSIS_PROTECT_FREEZE_ON_DUPLICATE",
    "CHASSIS_PROTECT_QUOTA",
    "CHASSIS_PROTECT_COMPONENTS",
    "CHASSIS_PROTECT_MANUFACTURER_LICENCE",
    "CHASSIS_PROTECT_INSPECTION_SERIALS",
    "CHASSIS_PROTECT_CHIP",
)
COMBINATIONS = [("all on", ()), ("all off", ALL)] + [(f"{k} off", (k,)) for k in ALL]
COMBINATIONS += [(f"{k} on alone", tuple(x for x in ALL if x != k)) for k in ALL]


@pytest.mark.parametrize(("name", "off"), COMBINATIONS, ids=[c[0] for c in COMBINATIONS])
def test_every_combination_of_the_switches_picks_and_submits(world, name, off):
    """The counter pick and the submit work with every protection on, off, one off alone and one
    on alone (the claim, entry and inspection are covered where those code paths live)."""
    for key in off:
        switch(key, False)
    chassis = a_chassis(world, "COMBO-1001", "COMBO-M1001")
    app = submit(world, pick(chassis))
    chassis.refresh_from_db()
    assert app.vehicle.chassis_master_id == chassis.pk and chassis.status == "RESERVED"
    assert set(chassis_policy.read().switched_off) == set(off)


def test_with_the_duplicate_switch_off_the_duplicate_is_flagged_but_nothing_is_frozen(world):
    from apps.fleet.tests.factories import make_row_vehicle

    switch("CHASSIS_PROTECT_FREEZE_ON_DUPLICATE", False)
    chassis = a_chassis(world, "DUP-5001", "DUP-M5001")
    other = make_row_vehicle()
    Vehicle.objects.filter(pk=other.pk).update(motor_no="DUPM5001", status="REGISTERED")
    app = submit(world, pick(chassis))
    chassis.refresh_from_db()
    assert app.vehicle is None and "DUPLICATE_MOTOR" in app.flags  # flagged, no second vehicle
    assert chassis.frozen_at is None
    assert Vehicle.objects.filter(motor_no="DUPM5001").count() == 1
    from apps.core.models import EventLog

    told = EventLog.objects.get(code="chassis.duplicate_found")  # the officers hear of it
    assert told.payload == {"chassis": str(chassis.pk), "reason": "DUPLICATE_SERIAL"}


def test_a_submit_reads_the_policy_once(world, monkeypatch):
    """The submit pins the policy: however many checks ask, the settings are read once, so a
    switch saved by an administrator half-way through cannot give two answers in one submit."""
    chassis = a_chassis(world, "PIN-1001", "PIN-M1001")
    draft = draft_with(world, pick(chassis))
    reads: list[int] = []
    real = chassis_policy.read

    def counting() -> chassis_policy.Policy:
        reads.append(1)
        return real()

    monkeypatch.setattr(chassis_policy, "read", counting)
    services.submit_application(actor=world.actor, application=draft)
    assert reads == [1]


def test_staff_read_the_exact_reason_a_typed_number_is_refused(world):
    allow_unknown()
    held = a_chassis(world, "NOTYET-1", "NOTYET-M1")
    ChassisMaster.objects.filter(pk=held.pk).update(approval_status="REJECTED")
    assert codes(save(world, typed(chassis_no="NOTYET-1"))) == ["CHASSIS_NOT_APPROVED"]


# ------------------------------------------------------------------ follow-ups of the review


def test_a_typed_vehicle_used_again_keeps_the_flag(world):
    allow_unknown()
    vehicle = submit(world, typed()).vehicle
    draft = world.draft()
    draft.form_data = {}
    again = steps.validate_vehicle(draft, {"mode": "existing", "vehicle_id": str(vehicle.pk)})
    assert [w["flag"] for w in again.warnings] == [Flag.CHASSIS_NOT_IN_MASTER]
    plain = submit(world, pick(a_chassis(world, "OK-1002", "OK-M1002"))).vehicle
    assert not steps.validate_vehicle(
        draft, {"mode": "existing", "vehicle_id": str(plain.pk)}
    ).warnings


def test_a_typed_number_is_written_down_once_not_on_every_read(world):
    from apps.core.models import AuditLog

    allow_unknown()
    app = world.draft()
    Application.objects.filter(pk=app.pk).update(channel=Channel.ONLINE)
    app.refresh_from_db()
    lookups = AuditLog.objects.filter(entity="fleet.chassis_lookup")

    def store(**over):
        nonlocal app
        app = services.save_step(
            actor=world.actor, application=app, step="vehicle", data=typed(**over)
        )[0]

    store()
    assert lookups.count() == 1
    services.validate_all(app)  # what every read of the draft does
    store(body_colour="Red")
    assert lookups.count() == 1
    store(chassis_no="NEW-1009")
    assert lookups.count() == 2


def test_one_failing_record_does_not_stop_the_night(
    world, person, django_capture_on_commit_callbacks, monkeypatch
):
    from apps.workflow import forms, tasks

    allow_unknown()
    ended = []
    for n in ("1", "2"):
        app, approver = walk(
            world,
            person,
            django_capture_on_commit_callbacks,
            typed(chassis_no=f"NIGHT-{n}", motor_no=f"NIGHT-M{n}"),
            last=False,
        )
        ended.append(
            approvals.reject(
                actor=approver,
                task=open_task(app, "cro"),
                reason_bn="চেসিস নম্বর প্রমাণ করা যায়নি",
                reason_en="The chassis number could not be proven",
            )
        )
    real = letters.appeal_deadline

    def deadline(app):
        if app.pk == ended[0].pk:
            raise RuntimeError("a damaged record")
        return real(app)

    monkeypatch.setattr(letters, "appeal_deadline", deadline)
    late = real(ended[1]) + timedelta(days=1)
    assert typed_vehicles.void_after_appeal_window(late) == 1

    def broken():
        raise RuntimeError("no luck")

    monkeypatch.setattr(typed_vehicles, "void_after_appeal_window", broken)
    monkeypatch.setattr(forms, "expire_forms", lambda: 7)
    assert tasks.expire_forms() == 7  # the forms still expire that night


def test_a_number_the_master_took_after_the_step_was_saved_is_refused_at_submit(world):
    allow_unknown()
    draft = world.draft()
    draft.channel = Channel.COUNTER
    data = typed(chassis_no="RACE-1", motor_no="RACE-M1")
    a_chassis(world, "RACE-1", "RACE-M1")  # a manufacturer entered it in the meantime
    with pytest.raises(BusinessRuleError) as e:
        services._create_manual_vehicle(
            actor=world.actor,
            app=draft,
            owner=None,
            zone=None,
            vehicle_data={"vehicle": data["manual"]},
            request=None,
        )
    assert e.value.code == "CHASSIS_DUPLICATE"
    draft.channel = Channel.ONLINE
    with pytest.raises(BusinessRuleError) as e:
        services._create_manual_vehicle(
            actor=world.actor,
            app=draft,
            owner=None,
            zone=None,
            vehicle_data={"vehicle": data["manual"]},
            request=None,
        )
    assert e.value.code == "CITIZEN_NEUTRAL_REFUSAL"
