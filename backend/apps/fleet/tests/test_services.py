from datetime import date, timedelta

import pytest
import time_machine
from django.utils import timezone

from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog, File
from apps.fleet import selectors, services
from apps.fleet.enums import ModelStatus, Shift, VehicleStatus
from apps.fleet.models import DriverAssignment, VehicleGarage, VehicleOwnership
from apps.fleet.tests.factories import make_driver, make_garage, make_person, make_ward, make_zone
from apps.geo.enums import GarageStatus
from apps.person.models import DriverProfile

pytestmark = pytest.mark.django_db

#: The day the service writes its periods in. The service closes an open period on **the day it
#: runs**, so a test that ran across midnight would compare the period's end with yesterday's
#: date and fail. The clock is held for this module on the day it was imported, so the day the
#: module knows and the day the service sees are always the same one.
TODAY = timezone.localdate()
#: The moment the clock is held at — the import time of this module.
FROZEN_NOW = timezone.now()


@pytest.fixture(autouse=True)
def _the_same_day():
    """Hold the clock on the day this module was imported.

    The clock is **not** frozen: it still ticks, so the records of a timeline keep their order (a
    frozen clock would leave every record with the same time and the order would come out of the
    UUIDs instead). Only the **day** is held, so a test that runs across midnight still sees the
    day it was written for.
    """
    with time_machine.travel(FROZEN_NOW, tick=True):
        yield


@pytest.fixture
def owner(actor):
    return make_person(actor, date_of_birth=date(1985, 1, 1))


@pytest.fixture
def maker(actor):
    return services.create_manufacturer(
        actor=actor,
        name_bn="নমুনা মোটরস",
        name_en="Sample Motors",
        is_sample=True,
        licence_no="L-SAMPLE",
        licence_valid_to=date.today() + timedelta(days=365),
    )


@pytest.fixture
def model4(actor, maker):
    return services.create_model(
        actor=actor, manufacturer_id=maker.pk, model_name="S4", passenger_capacity=4, is_sample=True
    )


def vehicle(actor, owner, **kw):
    kw.setdefault("chassis_no", f"CH{VehicleOwnership.objects.count() + 1:06d}")
    kw.setdefault("motor_no", f"MT{VehicleOwnership.objects.count() + 1:06d}")
    kw.setdefault("passenger_capacity", 4)
    return services.create_vehicle(actor=actor, owner_person_id=owner.pk, **kw)


def photo_file(n=1, purpose="VEHICLE_PHOTO"):
    return File.objects.create(
        bucket="b",
        object_key=f"v/{n}-{File.objects.count()}.jpg",
        original_name="p.jpg",
        mime_type="image/jpeg",
        size_bytes=1,
        sha256="0" * 64,
        purpose=purpose,
    )


# ---------------------------------------------------------------- normalisation, duplicates


@pytest.mark.parametrize(
    ("raw", "norm"),
    [("ab-12 34", "AB1234"), ("  mc ১২৩-x ", "MC123X"), ("a‌b", "AB"), ("AB1234", "AB1234")],
)
def test_normalise_serial(raw, norm):
    assert services.normalise_serial(raw) == norm


def test_create_vehicle_opens_ownership_and_assigns_an_owner_number(actor, owner):
    v = vehicle(actor, owner, chassis_no="ab-12 34", motor_no=" mt 99 ")
    assert (v.chassis_no, v.motor_no) == ("AB1234", "MT99")
    assert v.chassis_no_raw == "ab-12 34" and v.motor_no_raw == "mt 99"  # kept: it differed
    assert v.status == VehicleStatus.DRAFT
    own = selectors.current_owner(v)
    assert own and own.person == owner and own.period.lower == TODAY and own.period.upper is None
    assert owner.owner_profile.owner_no.startswith("OWN-")
    assert {r.entity for r in AuditLog.objects.filter(action=AuditAction.CREATE)} >= {
        "fleet.vehicle",
        "fleet.vehicle_ownership",
    }


def test_raw_text_is_not_kept_when_it_equals_the_normalised_value(actor, owner):
    v = vehicle(actor, owner, chassis_no="ABC123", motor_no="XYZ9")
    assert v.chassis_no_raw == "" and v.motor_no_raw == ""


def test_a_second_vehicle_with_the_same_chassis_or_motor_is_a_409(actor, owner):
    first = vehicle(actor, owner, chassis_no="CH-001", motor_no="MT-001")
    with pytest.raises(ConflictError) as e:
        vehicle(actor, owner, chassis_no="ch 001", motor_no="OTHER")  # same after normalising
    assert e.value.code == "VEHICLE_DUPLICATE" and e.value.status_code == 409
    assert e.value.data == {"field": "chassis", "vehicle_id": str(first.pk), "status": "DRAFT"}
    assert "চেসিস" in e.value.message_bn and "chassis" not in e.value.message_bn
    assert "chassis" in e.value.message_en
    with pytest.raises(ConflictError) as e:
        vehicle(actor, owner, chassis_no="NEW1", motor_no="mt001")
    assert e.value.data["field"] == "motor"
    # a cancelled vehicle still blocks its numbers
    first.status = VehicleStatus.CANCELLED
    first.save()
    with pytest.raises(ConflictError):
        vehicle(actor, owner, chassis_no="CH001", motor_no="Z1")
    assert [f for f, _ in services.find_duplicates(chassis_no="ch001", motor_no="none")] == [
        "chassis"
    ]


def test_a_failed_vehicle_creates_neither_ownership_nor_owner_profile(actor):
    young = make_person(actor, date_of_birth=date(TODAY.year - 10, 1, 1))
    with pytest.raises(BusinessRuleError) as e:
        services.create_vehicle(
            actor=actor,
            owner_person_id=young.pk,
            chassis_no="A1",
            motor_no="B1",
            passenger_capacity=2,
        )
    assert e.value.code == "PERSON_TOO_YOUNG_OWNER"
    assert not VehicleOwnership.objects.exists() and not hasattr(young, "owner_profile")


def test_a_vehicle_carries_two_or_four_passengers(actor, owner):
    """W4.1 (ADR-W-020): seats are passengers, 2 or 4 (the driver is not counted)."""
    assert vehicle(actor, owner, passenger_capacity=4).passenger_capacity == 4
    for bad in (1, 3, 5):
        with pytest.raises(BusinessRuleError) as e:
            vehicle(
                actor, owner, passenger_capacity=bad, chassis_no=f"BAD{bad}", motor_no=f"BM{bad}"
            )
        assert e.value.code == "CAPACITY_INVALID"


def test_validation_of_required_inputs(actor, owner):
    with pytest.raises(BusinessRuleError) as e:
        vehicle(actor, owner, chassis_no=" - ")
    assert e.value.code == "SERIAL_REQUIRED"
    with pytest.raises(BusinessRuleError) as e:
        vehicle(actor, owner, passenger_capacity=0)
    assert e.value.code == "CAPACITY_INVALID"
    with pytest.raises(BusinessRuleError) as e:
        services.create_vehicle(
            actor=actor,
            owner_person_id="00000000-0000-0000-0000-000000000000",
            chassis_no="A",
            motor_no="B",
            passenger_capacity=2,
        )
    assert e.value.code == "PERSON_NOT_FOUND"
    with pytest.raises(BusinessRuleError):
        vehicle(actor, owner, op_zone_id="00000000-0000-0000-0000-000000000000")
    with pytest.raises(TypeError):
        vehicle(actor, owner, nonsense=1)


def test_capacity_comes_from_the_model_and_withdrawn_models_are_refused(actor, owner, model4):
    v = vehicle(actor, owner, model_id=model4.pk, passenger_capacity=2)  # the 2 is ignored
    assert v.passenger_capacity == 4 and v.manufacturer_name_text == "Sample Motors"
    services.withdraw_model(actor=actor, model=model4, reason="Approval withdrawn")
    model4.refresh_from_db()
    assert model4.status == ModelStatus.WITHDRAWN
    with pytest.raises(BusinessRuleError) as e:
        vehicle(actor, owner, model_id=model4.pk)
    assert e.value.code == "MODEL_WITHDRAWN"
    v.refresh_from_db()
    assert v.model == model4  # existing vehicles keep it
    with pytest.raises(BusinessRuleError):
        services.withdraw_model(actor=actor, model=model4, reason=" ")


def test_model_rules(actor, maker):
    services.create_model(
        actor=actor, manufacturer_id=maker.pk, model_name="X", passenger_capacity=2
    )
    with pytest.raises(BusinessRuleError) as e:
        services.create_model(
            actor=actor, manufacturer_id=maker.pk, model_name="X", passenger_capacity=4
        )
    assert e.value.code == "MODEL_EXISTS"
    with pytest.raises(BusinessRuleError) as e:
        services.create_model(
            actor=actor, manufacturer_id=maker.pk, model_name="Y", passenger_capacity=3
        )
    assert e.value.code == "CAPACITY_INVALID"
    with pytest.raises(BusinessRuleError) as e:
        services.create_model(
            actor=actor,
            manufacturer_id="00000000-0000-0000-0000-000000000000",
            model_name="Z",
            passenger_capacity=2,
        )
    assert e.value.code == "MANUFACTURER_NOT_FOUND"
    m = services.update_manufacturer(
        actor=actor, manufacturer=maker, name_en="Sample Motors Ltd", status="SUSPENDED"
    )
    assert m.name_en == "Sample Motors Ltd" and m.status == "SUSPENDED"
    assert (
        AuditLog.objects.filter(
            entity="fleet.manufacturer", action=AuditAction.CONFIG_CHANGE
        ).count()
        == 2
    )


# ---------------------------------------------------------------- update, photos


def test_chassis_and_motor_change_only_while_draft_with_a_reason(actor, owner):
    # X2 audit (decision "option a"): typed numbers exist only on a migrated vehicle, so only
    # such a vehicle can have them corrected; the test used a NEW vehicle before
    v = vehicle(actor, owner, chassis_no="OLD1", motor_no="M1", acquired_by="MIGRATION")
    with pytest.raises(BusinessRuleError) as e:
        services.update_vehicle(actor=actor, vehicle=v, chassis_no="NEW1")
    assert e.value.code == "REASON_REQUIRED"
    other = vehicle(actor, owner, chassis_no="TAKEN", motor_no="M2")
    with pytest.raises(ConflictError):
        services.update_vehicle(actor=actor, vehicle=v, chassis_no="taken", reason="typo")
    # a vehicle recorded as new has no typed numbers to correct
    with pytest.raises(BusinessRuleError) as no:
        services.update_vehicle(actor=actor, vehicle=other, chassis_no="OTHER9", reason="typo")
    assert no.value.code == "CHASSIS_MASTER_REQUIRED"
    out = services.update_vehicle(
        actor=actor, vehicle=v, chassis_no="new-1", reason="Typo", body_colour="Green"
    )
    assert out.chassis_no == "NEW1" and out.chassis_no_raw == "new-1" and out.body_colour == "Green"
    row = AuditLog.objects.filter(entity="fleet.vehicle", action=AuditAction.UPDATE).latest("at")
    assert (
        row.before["chassis_no"] == "OLD1"
        and row.after["chassis_no"] == "NEW1"
        and row.after["reason"] == "Typo"
    )
    # unchanged serials never need a reason, and other fields stay editable after DRAFT
    out.status = VehicleStatus.REGISTERED
    out.save()
    assert (
        services.update_vehicle(
            actor=actor, vehicle=out, chassis_no="NEW1", body_colour="Blue"
        ).body_colour
        == "Blue"
    )
    with pytest.raises(BusinessRuleError) as e:
        services.update_vehicle(actor=actor, vehicle=out, motor_no="OTHER", reason="x")
    assert e.value.code == "VEHICLE_EDIT_LOCKED"
    assert other.pk != out.pk


def test_update_capacity_zone_and_model(actor, owner, model4):
    zone = make_zone()
    v = vehicle(actor, owner, passenger_capacity=2)
    v2 = services.update_vehicle(actor=actor, vehicle=v, passenger_capacity=4, op_zone_id=zone.pk)
    assert v2.passenger_capacity == 4 and v2.op_zone == zone
    v3 = services.update_vehicle(actor=actor, vehicle=v2, model_id=model4.pk)
    assert v3.model == model4
    assert services.update_vehicle(actor=actor, vehicle=v3, op_zone_id=None).op_zone is None
    with pytest.raises(BusinessRuleError):
        services.update_vehicle(actor=actor, vehicle=vehicle(actor, owner), passenger_capacity=0)


def test_photo_replacement_keeps_history_and_requires_a_vehicle_photo_file(actor, owner):
    from apps.fleet.models import VehiclePhoto

    v = vehicle(actor, owner)
    first = services.set_vehicle_photo(
        actor=actor, vehicle=v, view="FRONT", file_id=photo_file().pk
    )
    second = services.set_vehicle_photo(
        actor=actor, vehicle=v, view="FRONT", file_id=photo_file().pk
    )
    services.set_vehicle_photo(actor=actor, vehicle=v, view="BACK", file_id=photo_file().pk)
    first.refresh_from_db()
    assert first.is_current is False and second.is_current is True
    assert VehiclePhoto.objects.filter(vehicle=v).count() == 3
    assert VehiclePhoto.objects.filter(vehicle=v, is_current=True).count() == 2
    with pytest.raises(BusinessRuleError) as e:
        services.set_vehicle_photo(
            actor=actor, vehicle=v, view="LEFT", file_id=photo_file(purpose="OTHER").pk
        )
    assert e.value.code == "PHOTO_FILE_INVALID"
    with pytest.raises(ValueError):
        services.set_vehicle_photo(actor=actor, vehicle=v, view="TOP", file_id=photo_file().pk)


def test_transfer_closes_the_old_period_opens_the_new_and_keeps_both_as_history(
    actor, owner, model4
):
    v = vehicle(actor, owner, model_id=model4.pk)
    buyer = make_person(actor, name_en="BUYER")
    tomorrow = timezone.localdate() + timedelta(days=1)
    fresh = services.transfer_ownership(
        actor=actor, vehicle=v, new_owner_id=buyer.pk, application_id=None, on=tomorrow
    )
    assert fresh.acquired_by == "TRANSFER" and fresh.person == buyer
    rows = list(VehicleOwnership.objects.filter(vehicle=v).order_by("created_at"))
    assert [r.person_id for r in rows] == [owner.pk, buyer.pk]
    assert rows[0].period.upper == tomorrow and rows[1].period.upper is None
    assert selectors.current_owner(v, tomorrow).person == buyer
    assert selectors.current_owner(v, timezone.localdate()).person == owner  # the past stays true
    with pytest.raises(BusinessRuleError) as same:
        services.transfer_ownership(actor=actor, vehicle=v, new_owner_id=buyer.pk, on=tomorrow)
    assert same.value.code == "OWNERSHIP_SAME_OWNER"


def test_end_assignments_ends_only_the_chosen_driver_when_asked(actor, owner, model4):
    v = vehicle(actor, owner, model_id=model4.pk)
    d1, d2 = make_driver(actor), make_driver(actor)
    services.assign_driver(actor=actor, vehicle=v, driver_person_id=d1.pk, shift=Shift.DAY)
    services.assign_driver(actor=actor, vehicle=v, driver_person_id=d2.pk, shift=Shift.NIGHT)
    assert (
        services.end_assignments(actor=actor, vehicle=v, reason="sold", only_driver_id=d1.pk) == 1
    )
    assert [a.driver_person_id for a in selectors.current_drivers(v)] == [d2.pk]
    assert services.end_assignments(actor=actor, vehicle=v, reason="sold") == 1
    assert selectors.current_drivers(v) == []


# ---------------------------------------------------------------- garage links


def test_changing_the_primary_garage_closes_the_old_period(actor, owner):
    ward = make_ward(1, make_zone())
    g1, g2 = make_garage(ward), make_garage(ward)
    v = vehicle(actor, owner)
    link1 = services.assign_garage(
        actor=actor, vehicle=v, garage_id=g1.pk, start=TODAY - timedelta(days=10)
    )
    assert selectors.current_garage(v).garage == g1
    assert (
        services.assign_garage(actor=actor, vehicle=v, garage_id=g1.pk).pk == link1.pk
    )  # idempotent
    link2 = services.assign_garage(actor=actor, vehicle=v, garage_id=g2.pk)
    link1.refresh_from_db()
    assert link1.period.upper == TODAY and link2.period.upper is None
    assert selectors.current_garage(v).garage == g2
    assert VehicleGarage.objects.filter(vehicle=v).count() == 2
    last = AuditLog.objects.filter(entity="fleet.vehicle_garage").latest("at")
    assert last.before == {"closed_primary_garage_ids": [str(g1.pk)]}


def test_secondary_garages_do_not_close_the_primary_and_unusable_garages_are_refused(actor, owner):
    ward = make_ward(1, make_zone())
    g1, g2, g3 = make_garage(ward), make_garage(ward), make_garage(ward, status=GarageStatus.CLOSED)
    v = vehicle(actor, owner)
    services.assign_garage(actor=actor, vehicle=v, garage_id=g1.pk)
    services.assign_garage(actor=actor, vehicle=v, garage_id=g2.pk, primary=False)
    assert selectors.current_garage(v).garage == g1
    for bad, code in (
        (g3.pk, "GARAGE_NOT_USABLE"),
        ("00000000-0000-0000-0000-000000000000", "GARAGE_NOT_FOUND"),
    ):
        with pytest.raises(BusinessRuleError) as e:
            services.assign_garage(actor=actor, vehicle=v, garage_id=bad)
        assert e.value.code == code


# ---------------------------------------------------------------- driver assignments


def test_day_and_night_drivers_ok_third_day_driver_refused(actor, owner):
    v = vehicle(actor, owner)
    a, b, c = make_driver(actor), make_driver(actor), make_driver(actor)
    services.assign_driver(actor=actor, vehicle=v, driver_person_id=a.pk, shift="DAY")
    services.assign_driver(actor=actor, vehicle=v, driver_person_id=b.pk, shift="NIGHT")
    with pytest.raises(BusinessRuleError) as e:
        services.assign_driver(actor=actor, vehicle=v, driver_person_id=c.pk, shift="DAY")
    assert (
        e.value.code == "ASSIGNMENT_VEHICLE_SHIFT_TAKEN"
        and "day" in e.value.message_en
        and "দিন" in e.value.message_bn
    )
    assert [d.shift for d in selectors.current_drivers(v)] == [Shift.DAY, Shift.NIGHT]


def test_a_driver_cannot_take_the_same_shift_on_two_vehicles(actor, owner):
    v1, v2 = vehicle(actor, owner), vehicle(actor, owner)
    a = make_driver(actor)
    services.assign_driver(actor=actor, vehicle=v1, driver_person_id=a.pk, shift="DAY")
    with pytest.raises(BusinessRuleError) as e:
        services.assign_driver(actor=actor, vehicle=v2, driver_person_id=a.pk, shift="DAY")
    assert e.value.code == "ASSIGNMENT_DRIVER_SHIFT_TAKEN"
    services.assign_driver(
        actor=actor, vehicle=v2, driver_person_id=a.pk, shift="NIGHT"
    )  # other shift


def test_full_conflicts_with_day_and_night_on_the_vehicle_and_for_the_driver(actor, owner):
    v1, v2, v3 = vehicle(actor, owner), vehicle(actor, owner), vehicle(actor, owner)
    a, b, c = make_driver(actor), make_driver(actor), make_driver(actor)
    services.assign_driver(actor=actor, vehicle=v1, driver_person_id=a.pk, shift="DAY")
    with pytest.raises(BusinessRuleError) as e:
        services.assign_driver(actor=actor, vehicle=v1, driver_person_id=b.pk, shift="FULL")
    assert e.value.code == "ASSIGNMENT_FULL_CONFLICT_VEHICLE"
    services.assign_driver(actor=actor, vehicle=v2, driver_person_id=b.pk, shift="FULL")
    for shift in ("DAY", "NIGHT"):  # a FULL vehicle takes no further driver at all
        with pytest.raises(BusinessRuleError) as e:
            services.assign_driver(actor=actor, vehicle=v2, driver_person_id=c.pk, shift=shift)
        assert e.value.code == "ASSIGNMENT_FULL_CONFLICT_VEHICLE"
    with pytest.raises(BusinessRuleError) as e:  # the driver is busy all day on v2
        services.assign_driver(actor=actor, vehicle=v3, driver_person_id=b.pk, shift="NIGHT")
    assert e.value.code == "ASSIGNMENT_FULL_CONFLICT_DRIVER"
    with pytest.raises(BusinessRuleError) as e:  # and a day driver cannot also take FULL elsewhere
        services.assign_driver(actor=actor, vehicle=v3, driver_person_id=a.pk, shift="FULL")
    assert e.value.code == "ASSIGNMENT_FULL_CONFLICT_DRIVER"


def test_ending_an_assignment_frees_the_shift_and_keeps_the_row(actor, owner):
    v = vehicle(actor, owner)
    a, b = make_driver(actor), make_driver(actor)
    first = services.assign_driver(
        actor=actor, vehicle=v, driver_person_id=a.pk, shift="DAY", start=TODAY - timedelta(days=30)
    )
    with pytest.raises(BusinessRuleError) as e:
        services.end_assignment(actor=actor, assignment=first, reason=" ")
    assert e.value.code == "REASON_REQUIRED"
    ended = services.end_assignment(actor=actor, assignment=first, reason="Left the job")
    assert ended.period.upper == TODAY and ended.ended_reason == "Left the job"
    assert selectors.current_drivers(v) == []
    second = services.assign_driver(actor=actor, vehicle=v, driver_person_id=b.pk, shift="DAY")
    assert second.pk != first.pk and DriverAssignment.objects.filter(vehicle=v).count() == 2
    with pytest.raises(BusinessRuleError) as e:
        services.end_assignment(actor=actor, assignment=ended, reason="again")
    assert e.value.code == "ASSIGNMENT_NOT_ACTIVE"
    # ending on the day it started leaves an empty period but still a history row
    same_day = services.end_assignment(actor=actor, assignment=second, reason="Mistake")
    assert same_day.period.isempty or same_day.period.upper == same_day.period.lower


def test_driver_requirements(actor, owner):
    v = vehicle(actor, owner)
    # ADR-X89: a driver is named without a profile, and naming them makes none
    plain = make_person(actor)
    services.assign_driver(actor=actor, vehicle=v, driver_person_id=plain.pk, shift="NIGHT")
    assert not DriverProfile.objects.filter(person=plain).exists()
    kid = make_person(actor, date_of_birth=date(TODAY.year - 12, 1, 1))
    DriverProfile.objects.create(person=kid, driver_no="DSCC-DRV-TEST-000001")
    with pytest.raises(BusinessRuleError) as e:
        services.assign_driver(actor=actor, vehicle=v, driver_person_id=kid.pk, shift="DAY")
    assert e.value.code == "PERSON_TOO_YOUNG_DRIVER"
    with pytest.raises(BusinessRuleError) as e:
        services.assign_driver(
            actor=actor,
            vehicle=v,
            driver_person_id="00000000-0000-0000-0000-000000000000",
            shift="DAY",
        )
    assert e.value.code == "PERSON_NOT_FOUND"
    v.status = VehicleStatus.CANCELLED
    v.save()
    with pytest.raises(BusinessRuleError) as e:
        services.assign_driver(
            actor=actor, vehicle=v, driver_person_id=make_driver(actor).pk, shift="DAY"
        )
    assert e.value.code == "VEHICLE_CLOSED"
    with pytest.raises(BusinessRuleError):
        services.assign_garage(
            actor=actor, vehicle=v, garage_id=make_garage(make_ward(1, make_zone())).pk
        )


def test_every_write_is_audited(actor, owner):
    v = vehicle(actor, owner)
    services.assign_driver(
        actor=actor, vehicle=v, driver_person_id=make_driver(actor).pk, shift="DAY"
    )
    entities = set(AuditLog.objects.values_list("entity", flat=True))
    assert {"fleet.vehicle", "fleet.vehicle_ownership", "fleet.driver_assignment"} <= entities


# ---------------------------------------------------------------- selectors


def test_search_filters_and_scoping(actor, owner, django_user_model, grant):
    z1, z2 = make_zone("Z1", "ক", "KA"), make_zone("Z2", "খ", "KHA")
    ward = make_ward(1, z2)
    in_z1 = vehicle(actor, owner, chassis_no="AAA111", motor_no="M-A", op_zone_id=z1.pk)
    in_z2 = vehicle(
        actor, owner, chassis_no="BBB222", motor_no="M-B", op_zone_id=z2.pk, passenger_capacity=2
    )
    no_zone = vehicle(actor, owner, chassis_no="CCC333", motor_no="M-C")
    s = lambda **kw: set(selectors.vehicle_search(selectors.vehicle_queryset(), **kw))  # noqa: E731
    assert (
        s(q="aaa-111") == {in_z1}
        and s(q="m-b") == {in_z2}
        and s(q=owner.name_en[:4]) == {in_z1, in_z2, no_zone}
    )
    assert (
        s(capacity="2") == {in_z2}
        and s(zone=str(z1.pk)) == {in_z1}
        and s(status="REGISTERED") == set()
    )
    # scoping
    clerk = django_user_model.objects.create_user(
        "c@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    from apps.iam.enums import ScopeType

    grant(clerk, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[str(z1.pk)])
    assert set(selectors.scope_vehicles(clerk)) == {in_z1}
    mine = services.create_vehicle(
        actor=clerk,
        owner_person_id=owner.pk,
        chassis_no="MINE1",
        motor_no="MINE2",
        passenger_capacity=4,
    )
    assert set(selectors.scope_vehicles(clerk)) == {in_z1, mine}  # own zone-less draft is visible
    # ward scope follows the current primary garage
    warden = django_user_model.objects.create_user(
        "w@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(warden, "page.vehicles", scope_type=ScopeType.WARD, scope_ids=[str(ward.pk)])
    assert set(selectors.scope_vehicles(warden)) == set()
    services.assign_garage(actor=actor, vehicle=no_zone, garage_id=make_garage(ward).pk)
    assert set(selectors.scope_vehicles(warden)) == {no_zone}
    boss = django_user_model.objects.create_user("b@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(boss, "page.vehicles")
    assert set(selectors.scope_vehicles(boss)) == {in_z1, in_z2, no_zone, mine}
    nobody = django_user_model.objects.create_user(
        "n@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert set(selectors.scope_vehicles(nobody)) == set()
    assert set(selectors.owner_vehicles(owner, boss)) == {in_z1, in_z2, no_zone, mine}
    d = make_driver(actor)
    services.assign_driver(actor=actor, vehicle=in_z1, driver_person_id=d.pk, shift="DAY")
    assert set(selectors.driver_vehicles(d, boss)) == {in_z1} and set(
        selectors.driver_vehicles(d, clerk)
    ) == {in_z1}
    assert set(selectors.driver_vehicles(d, warden)) == set()


def test_one_garage_is_never_both_the_primary_and_an_extra_garage(actor, owner):
    ward = make_ward(1, make_zone())
    g1, g2 = make_garage(ward), make_garage(ward)
    v = vehicle(actor, owner)
    first = services.assign_garage(actor=actor, vehicle=v, garage_id=g1.pk)
    again = services.assign_garage(actor=actor, vehicle=v, garage_id=g1.pk, primary=False)
    assert again.pk == first.pk
    services.assign_garage(actor=actor, vehicle=v, garage_id=g2.pk, primary=False)
    services.assign_garage(actor=actor, vehicle=v, garage_id=g2.pk)
    open_links = VehicleGarage.objects.filter(vehicle=v, period__upper_inf=True)
    assert [(link.garage_id, link.is_primary) for link in open_links] == [(g2.pk, True)]
