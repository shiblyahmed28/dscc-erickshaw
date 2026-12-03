# ruff: noqa: F811
"""Phase X4 audit: regression tests for what the auditors and the X4.1 reviewer found."""

from datetime import timedelta

import pytest
from django.utils import timezone
from psycopg.types.range import DateRange

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.enforcement import filing, history, jobs, selectors
from apps.enforcement.enums import PersonRole, SubjectType
from apps.enforcement.tests.test_enforcement import officer
from apps.enforcement.tests.test_x41 import (  # noqa: F401  (fixtures and helpers)
    api,
    case_officer,
    citizen,
    clerk,
    division,
    driver,
    file,
    licence_of,
    reminders,
    seeds,
    setting,
)
from apps.enforcement.tests.test_x42 import owned_vehicle, record, run
from apps.finance.models import Invoice
from apps.fleet.enums import Shift
from apps.fleet.models import DriverAssignment
from apps.fleet.tests.factories import make_driver, make_person, make_row_vehicle, make_zone
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role
from apps.notify import catalogue
from apps.workflow import card_print, plate_print
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w81 import fees, issued  # noqa: F401

pytestmark = pytest.mark.django_db


def zone_officer(django_user_model, role, zone, name):
    user = django_user_model.objects.create_user(
        f"{name}@police.local", "pw-12345-test", user_type="STAFF", **user_kwargs_for_role(role)
    )
    UserRole.objects.create(
        user=user, role=Role.objects.get(code=role), scope_type=ScopeType.OP_ZONE,
        scope_ids=[zone.pk],
    )  # fmt: skip
    return user


# ---------------------------------------------------------------------------- X4.1


@pytest.mark.parametrize("blocking", [False, True])
def test_a_fine_stops_plate_and_card_printing_only_with_the_block_on(
    blocking, issued, case_officer, division
):
    setting("ENF_UNPAID_FINE_BLOCKS_SERVICES", blocking)
    before = plate_print.status(issued["reg"])["reasons"]
    [case] = file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    for state, prefix in (
        (plate_print.status(issued["reg"]), "PLATE"),
        (card_print.status(issued["reg"]), "CARD"),
    ):
        assert case.fine_invoice.invoice_no not in state["unpaid_invoices"]
        assert f"{prefix}_UNPAID_INVOICES" not in state["reasons"] or before
        assert (f"{prefix}_UNPAID_FINE" in state["reasons"]) is blocking


def test_the_repeat_fine_follows_the_driver_who_pays(issued, case_officer, division, clerk):
    setting("ENF_DRIVER_PAYS_WHEN_IDENTIFIED", True)
    vehicle = issued["reg"].vehicle_id
    first, second = (make_driver(clerk, name_bn="চালক", name_en=n) for n in ("A", "B"))

    def speed(who, **over):
        [case] = file(
            case_officer, division, SubjectType.VEHICLE, vehicle,
            driver_profile_id=who.driver_profile.pk, **over,
        )  # fmt: skip
        return case.is_repeat

    assert speed(first) is False
    assert speed(second) is False  # another driver in the same vehicle
    assert speed(first) is True
    # the same driver from their licence
    licence = licence_of(clerk, second)
    [from_licence] = file(case_officer, division, SubjectType.DRIVING_LICENCE, licence.pk)
    assert from_licence.is_repeat is True
    # nobody identified: the owner pays, and the vehicle's history counts
    [owners] = file(case_officer, division, SubjectType.VEHICLE, vehicle)
    assert owners.is_repeat is True


def test_the_notice_states_what_is_to_be_paid(case_officer, division, driver):
    [case] = file(case_officer, division, SubjectType.DRIVER, driver.driver_profile.pk)
    Invoice.objects.filter(pk=case.fine_invoice_id).update(
        vat_total=150, total=1150, paid_total=150, status="PARTIAL"
    )
    ctx = catalogue.build("fine.due_reminder", {"case_id": case.pk})
    assert ctx is not None and ctx.values["fine_amount"]["en"].endswith("1,000.00")


def test_a_pending_payment_does_not_use_up_the_reminder_day(
    case_officer, division, driver, monkeypatch, django_capture_on_commit_callbacks
):
    from apps.finance import invoices

    [case] = file(case_officer, division, SubjectType.DRIVER, driver.driver_profile.pk)
    due = case.fine_invoice.due_date
    with monkeypatch.context() as m:
        m.setattr(invoices, "payment_on_its_way", lambda invoice: True)
        assert jobs.remind_fines(due) == 0
    # the payment failed later the same day: the reminder still goes
    with django_capture_on_commit_callbacks(execute=True):
        assert jobs.remind_fines(due) == 1
    assert reminders() == 1


def test_a_zone_officer_names_only_the_vehicles_drivers_and_opens_no_licence(
    issued, django_user_model, clerk, driver
):
    vehicle = issued["reg"].vehicle  # a zone officer's area comes from the registration's zone
    DriverAssignment.objects.filter(vehicle=vehicle).delete()  # nobody assigned yet
    inside = zone_officer(django_user_model, "police_inspector", issued["reg"].op_zone, "in")
    licence = licence_of(clerk, driver)
    assert api(inside).get(f"/api/v1/licensing/licences/{licence.pk}/").status_code == 404
    body = {
        "subject_type": "VEHICLE",
        "subject_id": str(vehicle.pk),
        "driver_profile_id": str(driver.driver_profile.pk),
    }
    url = "/api/v1/enforcement/cases/preview/"
    assert api(inside).post(url, body, format="json").status_code == 403
    DriverAssignment.objects.create(
        vehicle=vehicle,
        driver_person=driver,
        shift=Shift.values[0],
        period=DateRange(timezone.localdate() - timedelta(days=1), None),
    )
    assert api(inside).post(url, body, format="json").status_code == 200


def test_a_transfer_does_not_move_the_violation_count(issued, case_officer, division, clerk):
    from apps.fleet.models import Registration

    file(case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id)
    buyer = make_person(clerk, name_bn="ক্রেতা", name_en="BUYER")
    Registration.objects.filter(pk=issued["reg"].pk).update(owner_person=buyer)
    assert selectors.person_violation_count(buyer) == 0
    assert selectors.person_violation_count(issued["owner"]) == 1


# ---------------------------------------------------------------------------- X4.2


def test_a_persons_unpaid_total_is_what_that_person_pays(issued, case_officer, division, clerk):
    setting("ENF_DRIVER_PAYS_WHEN_IDENTIFIED", True)
    who = make_driver(clerk, name_bn="চালক", name_en="DRIVER")
    file(
        case_officer, division, SubjectType.VEHICLE, issued["reg"].vehicle_id,
        driver_profile_id=who.driver_profile.pk,
    )  # fmt: skip
    owner = history.of_person(case_officer, issued["owner"])
    assert owner["case_count"] == 1 and owner["unpaid_total"] == "0.00"
    assert history.of_person(case_officer, who)["unpaid_total"] == "1000.00"
    assert history.of_vehicle(case_officer, issued["reg"].vehicle_id)["unpaid_total"] == "1000.00"


def test_the_registers_owner_wins_and_the_audit_row_is_complete(case_officer, division, clerk):
    vehicle, owner = owned_vehicle(clerk)
    stranger = make_person(clerk, name_bn="অচেনা", name_en="STRANGER")
    accident = record(
        case_officer,
        division,
        vehicle_id=vehicle.pk,
        owner_person_id=stranger.pk,
        police_station="ওয়ারী থানা",
        people=[{"name": "রিনা", "mobile": "01711000000", "role": PersonRole.PASSENGER}],
    )
    assert accident.vehicles.get().owner_person == owner
    after = AuditLog.objects.get(entity="enforcement.accident", entity_id=str(accident.pk)).after
    assert after is not None
    assert after["police_station"] == "ওয়ারী থানা" and after["location_en"] == "Gulistan"
    assert after["people"][0]["mobile"] == "01711000000"


def test_the_drivers_offered_are_those_of_the_accidents_day(case_officer, clerk):
    vehicle, _ = owned_vehicle(clerk)
    then = make_driver(clerk, name_bn="আগের চালক", name_en="FORMER")
    today = timezone.localdate()
    DriverAssignment.objects.create(
        vehicle=vehicle,
        driver_person=then,
        shift=Shift.values[0],
        period=DateRange(today - timedelta(days=10), today - timedelta(days=2)),
    )

    def offered(on):
        info = filing.vehicle_info(case_officer, vehicle.pk, code="accident.record", on=on)
        return [d["driver_profile_id"] for d in info["drivers"]]

    assert offered(None) == []
    assert offered(today - timedelta(days=5)) == [str(then.driver_profile.pk)]


def test_the_accident_report_shows_a_vehicle_without_a_plate(case_officer, division, clerk):
    vehicle = make_row_vehicle()
    record(case_officer, division, vehicles=[{"vehicle_id": vehicle.pk}, {"description": "বাস"}])
    [row] = run(case_officer, "ACCIDENTS", ["vehicle_plate"])
    assert row["vehicle_plate"] == f"{vehicle.chassis_no}, বাস"


def test_a_zone_officer_reads_and_records_by_the_vehicles_zone(django_user_model, division, clerk):
    here, elsewhere = make_zone("X5", "ঘ", "XC"), make_zone("X4", "ঙ", "XD")
    mine = zone_officer(django_user_model, "officer", here, "zone-in")
    other = zone_officer(django_user_model, "officer", elsewhere, "zone-out")
    vehicle = make_row_vehicle(op_zone=here)
    accident = record(mine, division, vehicle_id=vehicle.pk)
    assert [a.pk for a in selectors.readable_accidents(mine)] == [accident.pk]
    assert list(selectors.readable_accidents(other)) == []
    with pytest.raises(BusinessRuleError) as exc:
        record(other, division, vehicle_id=vehicle.pk)
    assert exc.value.code == "OUTSIDE_YOUR_AREA"


def test_an_accident_photo_is_the_recorders_own_and_opens_to_readers_only(
    case_officer, division, clerk, django_user_model
):
    from apps.core.enums import FilePurpose
    from apps.core.models import File

    def upload(by, n):
        return File.objects.create(
            bucket="b", object_key=f"acc/{n}.jpg", original_name="a.jpg", mime_type="image/jpeg",
            size_bytes=1, sha256="4" * 64, purpose=FilePurpose.EVIDENCE, uploaded_by=by,
        )  # fmt: skip

    vehicle, _ = owned_vehicle(clerk)
    with pytest.raises(BusinessRuleError) as exc:
        record(case_officer, division, vehicle_id=vehicle.pk, file_ids=[upload(clerk, 1).pk])
    assert exc.value.code == "EVIDENCE_FILE_NOT_FOUND"
    photo = upload(case_officer, 2)
    accident = record(case_officer, division, vehicle_id=vehicle.pk, file_ids=[photo.pk])
    assert accident.files.get().file == photo
    assert selectors.may_read_evidence(officer(django_user_model, "cro"), photo)
    nobody = django_user_model.objects.create_user(
        "x4-none@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert not selectors.may_read_evidence(nobody, photo)
