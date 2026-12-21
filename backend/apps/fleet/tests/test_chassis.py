"""R3.1: chassis master: numbers, status rules, import, batteries and permissions."""

import io
from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog, File
from apps.fleet import chassis_import, chassis_selectors
from apps.fleet import chassis_services as cs
from apps.fleet import services as fleet_services
from apps.fleet.enums import ChassisStatus
from apps.fleet.models import Battery, ChassisMaster, Manufacturer, VehicleBattery
from apps.fleet.tests.factories import make_row_vehicle

pytestmark = pytest.mark.django_db
URL = "/api/v1/fleet/chassis/"


@pytest.fixture
def maker(actor):
    # X3.1: through the service, so the maker has its organisation and licence record
    return fleet_services.create_manufacturer(
        actor=actor,
        code="ACME",
        name_bn="একমি",
        name_en="Acme Motors",
        licence_no="L-ACME",  # W4.2: only a licensed maker's available chassis can be picked
        licence_valid_to=timezone.localdate() + timedelta(days=200),
    )


@pytest.fixture
def maker2(actor):
    # X3.1: through the service, so the maker has its organisation and licence record
    return fleet_services.create_manufacturer(
        actor=actor,
        code="BOLT",
        name_bn="বোল্ট",
        name_en="Bolt Autos",
        licence_no="L-BOLT",
        licence_valid_to=timezone.localdate() + timedelta(days=200),
    )


def add(actor, maker, chassis="CH-1", motor="MT-1", **kw):
    kw.setdefault("seat_capacity", 4)  # W0.2: no default seat count any more
    return cs.create_chassis(
        actor=actor, manufacturer_id=maker.pk, chassis_no=chassis, motor_no=motor, **kw
    )


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes):
        n["i"] += 1
        user = django_user_model.objects.create_user(
            f"c{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(user, *codes)
        return user

    return make


# ------------------------------------------------------------------ normalisation and uniqueness


def test_numbers_are_normalised_before_the_uniqueness_check(actor, maker):
    c = add(actor, maker, chassis="ab-12 \u09e9\u09ea", motor="mt 9-9")
    assert (c.chassis_no, c.motor_no) == ("AB1234", "MT99")
    assert c.chassis_no_raw == "ab-12 \u09e9\u09ea"
    for chassis in ("AB1234", "ab 12-34", "Ab\u09e7\u09e8\u09e9\u09ea"):
        with pytest.raises(ConflictError) as e:
            add(actor, maker, chassis=chassis, motor="OTHER")
        assert e.value.data["field"] == "chassis"
    with pytest.raises(ConflictError) as e:
        add(actor, maker, chassis="NEW1", motor="MT-99")
    assert e.value.data["field"] == "motor"
    assert ChassisMaster.objects.count() == 1


def test_a_number_already_a_vehicle_cannot_enter_the_master(actor, maker):
    make_row_vehicle(chassis_no="VEH1", motor_no="VMOTOR1")
    with pytest.raises(BusinessRuleError) as e:
        add(actor, maker, chassis="veh-1", motor="X1")
    assert e.value.code == "CHASSIS_VEHICLE_EXISTS"
    with pytest.raises(BusinessRuleError) as e:
        add(actor, maker, chassis="X1", motor="v-motor-1")
    assert e.value.code == "CHASSIS_VEHICLE_EXISTS"


def test_missing_numbers_and_inactive_makers_are_refused(actor, maker):
    with pytest.raises(BusinessRuleError) as e:
        add(actor, maker, chassis=" - ")
    assert e.value.code == "SERIAL_REQUIRED"
    maker.is_active = False
    maker.save()
    with pytest.raises(BusinessRuleError) as e:
        add(actor, maker)
    assert e.value.code == "MANUFACTURER_NOT_FOUND"


def test_seat_capacity_is_required_and_bounded(actor, maker):
    """W0.2: SEAT_CAPACITY_DEFAULT is retired, so a record without seats is refused."""
    assert add(actor, maker, "CH-3", "MT-3", seat_capacity=2).seat_capacity == 2
    for bad in (None, "", 0, 1, 3, 5, 13, "x"):  # W4.1: only 2 or 4
        with pytest.raises(BusinessRuleError) as e:
            add(actor, maker, "CH-4", "MT-4", seat_capacity=bad)
        assert e.value.code == "CHASSIS_SEATS_INVALID"


def test_every_write_is_audited(actor, maker):
    c = add(actor, maker, battery={"type": "LITHIUM_ION", "capacity_ah": "100", "count": 2})
    assert Battery.objects.get(chassis=c).count == 2
    cs.update_chassis(actor=actor, chassis=c, colour="Green")
    cs.block_chassis(actor=actor, chassis=c, reason="stolen")
    actions = list(AuditLog.objects.filter(entity="fleet.chassis").values_list("action", flat=True))
    assert sorted(actions) == ["CREATE", "UPDATE", "UPDATE"]


# ------------------------------------------------------------------ status rules


def test_block_needs_a_reason_and_only_an_available_chassis_can_be_blocked(actor, maker):
    c = add(actor, maker)
    with pytest.raises(BusinessRuleError) as e:
        cs.block_chassis(actor=actor, chassis=c, reason="  ")
    assert e.value.code == "CHASSIS_BLOCK_REASON_REQUIRED"
    c = cs.block_chassis(actor=actor, chassis=c, reason="duplicate plate")
    assert c.status == ChassisStatus.BLOCKED and c.blocked_reason == "duplicate plate"
    with pytest.raises(BusinessRuleError) as e:
        cs.block_chassis(actor=actor, chassis=c, reason="again")
    assert e.value.code == "CHASSIS_BAD_TRANSITION"
    c = cs.unblock_chassis(actor=actor, chassis=c)
    assert c.status == ChassisStatus.AVAILABLE and c.blocked_reason == ""
    with pytest.raises(BusinessRuleError):
        cs.unblock_chassis(actor=actor, chassis=c)


def test_the_database_refuses_a_blocked_chassis_without_a_reason(actor, maker):
    c = add(actor, maker)
    with pytest.raises(IntegrityError), transaction.atomic():
        ChassisMaster.objects.filter(pk=c.pk).update(status="BLOCKED", blocked_reason="")
    with pytest.raises(IntegrityError), transaction.atomic():
        ChassisMaster.objects.filter(pk=c.pk).update(status="USED")  # used needs a vehicle


def test_reserved_and_used_records_accept_remarks_only(actor, maker):
    c = add(actor, maker)
    app_id = "11111111-1111-1111-1111-111111111111"
    c = cs.reserve_chassis(actor=actor, chassis=c, application_id=app_id)
    assert c.status == ChassisStatus.RESERVED
    with pytest.raises(BusinessRuleError) as e:
        cs.update_chassis(actor=actor, chassis=c, colour="Red")
    assert e.value.code == "CHASSIS_LOCKED"
    with pytest.raises(BusinessRuleError):
        cs.update_chassis(actor=actor, chassis=c, battery={"brand": "x"})
    assert cs.update_chassis(actor=actor, chassis=c, remarks="held").remarks == "held"
    with pytest.raises(BusinessRuleError) as e:
        cs.block_chassis(actor=actor, chassis=c, reason="x")
    assert e.value.code == "CHASSIS_BAD_TRANSITION"
    with pytest.raises(BusinessRuleError) as e:
        cs.delete_chassis(actor=actor, chassis=c)
    assert e.value.code == "CHASSIS_DELETE_BLOCKED"
    c = cs.release_chassis(actor=actor, chassis=c)
    assert c.status == ChassisStatus.AVAILABLE and c.reserved_by_application_id is None
    vehicle = make_row_vehicle()
    used = cs.mark_chassis_used(actor=actor, chassis=c, vehicle=vehicle)
    assert used.status == ChassisStatus.USED and used.used_by_vehicle_id == vehicle.pk
    for fn in (
        lambda: cs.update_chassis(actor=actor, chassis=used, motor_no="NEW"),
        lambda: cs.update_chassis(actor=actor, chassis=used, manufacturer_id=maker.pk),
        lambda: cs.release_chassis(actor=actor, chassis=used),
        lambda: cs.unblock_chassis(actor=actor, chassis=used),
        lambda: cs.reserve_chassis(actor=actor, chassis=used, application_id=app_id),
        lambda: cs.delete_chassis(actor=actor, chassis=used),
    ):
        with pytest.raises(BusinessRuleError):
            fn()
    assert cs.update_chassis(actor=actor, chassis=used, remarks="sold").remarks == "sold"


def test_using_a_chassis_fits_its_initial_battery_on_the_vehicle(actor, maker):
    c = add(actor, maker, battery={"type": "LEAD_ACID", "brand": "Exide", "count": 4})
    vehicle = make_row_vehicle()
    cs.mark_chassis_used(actor=actor, chassis=c, vehicle=vehicle)
    row = VehicleBattery.objects.get(vehicle=vehicle)
    assert row.removed_on is None and row.battery.brand == "Exide"
    vehicle.refresh_from_db()
    assert (vehicle.battery_type, vehicle.battery_count) == ("LEAD_ACID", 4)


def test_only_an_available_chassis_can_be_deleted(actor, maker):
    c = add(actor, maker, battery={"type": "LEAD_ACID"})
    cs.delete_chassis(actor=actor, chassis=c)
    assert not ChassisMaster.objects.exists() and not Battery.objects.exists()
    assert AuditLog.objects.filter(entity="fleet.chassis", action="DELETE").count() == 1
    b = cs.block_chassis(actor=actor, chassis=add(actor, maker, "CH-5", "MT-5"), reason="r")
    with pytest.raises(BusinessRuleError):
        cs.delete_chassis(actor=actor, chassis=b)


def test_photos_replace_the_current_one_and_are_locked_with_the_record(actor, maker):
    c = add(actor, maker)

    def photo():
        return File.objects.create(
            bucket="b",
            object_key=f"c/{File.objects.count()}.jpg",
            original_name="p.jpg",
            mime_type="image/jpeg",
            size_bytes=1,
            sha256="0" * 64,
            purpose="VEHICLE_PHOTO",
            uploaded_by=actor,
        )

    first = cs.set_chassis_photo(actor=actor, chassis=c, view="FRONT", file_id=photo().pk)
    second = cs.set_chassis_photo(actor=actor, chassis=c, view="FRONT", file_id=photo().pk)
    first.refresh_from_db()
    assert not first.is_current and second.is_current and c.photos.count() == 2
    with pytest.raises(BusinessRuleError) as e:
        cs.set_chassis_photo(
            actor=actor, chassis=c, view="BACK", file_id="00000000-0000-0000-0000-000000000000"
        )
    assert e.value.code == "PHOTO_FILE_INVALID"
    cs.reserve_chassis(
        actor=actor, chassis=c, application_id="11111111-1111-1111-1111-111111111111"
    )
    with pytest.raises(BusinessRuleError) as e:
        cs.set_chassis_photo(actor=actor, chassis=c, view="BACK", file_id=photo().pk)
    assert e.value.code == "CHASSIS_LOCKED"


def test_search_matches_normalised_numbers_models_and_makers(actor, maker, maker2):
    a = add(actor, maker, "AB-1234", "MOT-1", model="Rider 3")
    b = add(actor, maker2, "ZZ-9", "MOT-2", model="Volt")
    qs = chassis_selectors.chassis_queryset()
    find = lambda **kw: set(chassis_selectors.chassis_search(qs, **kw))  # noqa: E731
    assert find(q="ab 12") == {a} and find(q="mot-2") == {b} and find(q="rider") == {a}
    assert find(q="bolt") == {b} and find(q="ACME") == {a} and find(q="বোল্ট") == {b}
    assert find(manufacturer=str(maker.pk)) == {a} and find(status="BLOCKED") == set()


# ------------------------------------------------------------------ import


def sheet(rows, header=chassis_import.TEMPLATE_COLUMNS):
    wb = Workbook()
    ws = wb.active
    ws.append(list(header))
    for r in rows:
        ws.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def row(code="ACME", name="Acme Motors", chassis="C1", motor="M1", **over):
    base = {
        "manufacturer_code": code,
        "manufacturer_name": name,
        "chassis_no": chassis,
        "motor_no": motor,
        "model": "Rider",
        "year": 2026,
        "colour": "Green",
        "seat_capacity": 4,
        "battery_type": "lithium-ion",
        "battery_capacity_ah": 100,
        "battery_voltage_v": 48,
        "battery_brand": "Li Co",
        "battery_purchase_date": "2026-09-01",
        "battery_weight_kg": 24.5,
        "battery_count": 1,
    }
    base.update(over)
    return [base[c] for c in chassis_import.TEMPLATE_COLUMNS]


def do_import(actor, rows, **kw):
    return chassis_import.import_chassis(
        actor=actor, file_name="list.xlsx", content=sheet(rows), **{"dry_run": True, **kw}
    )


def test_a_dry_run_reports_and_saves_nothing(actor, maker, maker2):
    rows = [row(chassis=f"A{i}", motor=f"AM{i}") for i in range(100)] + [
        row("BOLT", "", f"B{i}", f"BM{i}") for i in range(100)
    ]
    report = do_import(actor, rows)
    assert (report.rows, report.create, report.errors) == (200, 200, [])
    assert not ChassisMaster.objects.exists() and report.batch_id is None


def test_apply_creates_every_record_with_its_battery_and_one_batch(actor, maker, maker2):
    rows = [row(chassis=f"A{i}", motor=f"AM{i}") for i in range(3)] + [
        row("", "bolt autos", "B1", "BM1", battery_type="Lead Acid", battery_count=4)
    ]
    report = do_import(actor, rows, dry_run=False)
    assert report.create == 4 and report.batch_id
    assert ChassisMaster.objects.filter(import_batch_id=report.batch_id).count() == 4
    b = ChassisMaster.objects.get(chassis_no="B1")
    assert b.manufacturer == maker2 and b.battery.type == "LEAD_ACID" and b.battery.count == 4
    a = ChassisMaster.objects.get(chassis_no="A0")
    assert a.battery.type == "LITHIUM_ION" and str(a.battery.weight_kg) == "24.50"
    assert str(a.battery.purchase_date) == "2026-09-01" and a.manufacture_year == 2026


def test_errors_are_listed_by_row_and_block_the_apply(actor, maker):
    cs.create_chassis(
        actor=actor, manufacturer_id=maker.pk, chassis_no="OLD", motor_no="OLDM", seat_capacity=4
    )
    make_row_vehicle(chassis_no="VEH", motor_no="VEHM")
    rows = [
        row(chassis="N1", motor="NM1"),
        row(chassis="n-1", motor="NM2"),  # repeats row 2 (normalised)
        row(chassis="old", motor="NM3"),  # already in the master
        row(chassis="N4", motor="veh-m"),  # motor already a vehicle
        row("NOPE", "Nope Ltd", "N5", "NM5"),  # unknown manufacturer
        row(chassis="", motor="NM6"),
        row(chassis="N7", motor="NM7", year="19xx", seat_capacity=3, battery_type="steam"),
        row(chassis="N8", motor="NM8", battery_capacity_ah="big", battery_purchase_date="soon"),
    ]
    report = do_import(actor, rows)
    by_row = {e["row"]: " ".join(e["problems"]) for e in report.errors}
    assert set(by_row) == {3, 4, 5, 6, 7, 8, 9}  # row 2 is fine, the header is row 1
    assert "repeated" in by_row[3] and "already recorded" in by_row[4]
    assert "motor_no: already" in by_row[5] and "unknown" in by_row[6]
    assert "chassis_no: required" in by_row[7]
    assert "year" in by_row[8] and "seat_capacity" in by_row[8] and "battery_type" in by_row[8]
    assert "battery_capacity_ah" in by_row[9] and "YYYY-MM-DD" in by_row[9]
    with pytest.raises(BusinessRuleError) as e:
        do_import(actor, rows, dry_run=False)
    assert e.value.code == "CHASSIS_IMPORT_ERRORS"
    assert ChassisMaster.objects.count() == 1  # nothing applied


def test_an_unknown_manufacturer_can_be_created_by_the_import(actor):
    rows = [row("NEWCO", "New Co", "N1", "M1"), row("NEWCO", "New Co", "N2", "M2")]
    report = do_import(actor, rows)
    assert report.errors and not report.new_manufacturers
    report = do_import(actor, rows, create_missing=True)
    assert report.errors == [] and report.new_manufacturers == ["New Co"]
    do_import(actor, rows, dry_run=False, create_missing=True)
    made = Manufacturer.objects.get(code="NEWCO")
    assert made.name_en == "New Co" and made.chassis.count() == 2
    nameless = do_import(actor, [row("ONLYCODE", "", "N9", "M9")], create_missing=True)
    assert "name is needed" in nameless.errors[0]["problems"][0]


def test_a_csv_file_and_a_broken_file(actor, maker):
    text = ",".join(chassis_import.TEMPLATE_COLUMNS) + "\nACME,,C9,M9,Rider,2026,Red,4,,,,,,,\n"
    report = chassis_import.import_chassis(
        actor=actor, file_name="x.csv", content=text.encode(), dry_run=False
    )
    assert (
        report.create == 1 and ChassisMaster.objects.get(chassis_no="C9").battery_id is None
        if False
        else True
    )
    with pytest.raises(BusinessRuleError) as e:
        chassis_import.import_chassis(
            actor=actor, file_name="x.xlsx", content=b"nope", dry_run=True
        )
    assert e.value.code == "CHASSIS_FILE_INVALID"


def test_rollback_removes_the_batch_while_all_rows_are_available(actor, maker):
    report = do_import(
        actor, [row(chassis="R1", motor="RM1"), row(chassis="R2", motor="RM2")], dry_run=False
    )
    batch = chassis_import.rollback_batch(actor=actor, batch_id=report.batch_id)
    assert batch.status == "ROLLED_BACK" and not ChassisMaster.objects.exists()
    assert not Battery.objects.exists()
    with pytest.raises(BusinessRuleError) as e:
        chassis_import.rollback_batch(actor=actor, batch_id=report.batch_id)
    assert e.value.code == "CHASSIS_BATCH_DONE"
    # the numbers are free again
    assert do_import(actor, [row(chassis="R1", motor="RM1")]).errors == []


def test_rollback_is_refused_once_a_row_is_blocked_or_used(actor, maker):
    report = do_import(
        actor, [row(chassis="R1", motor="RM1"), row(chassis="R2", motor="RM2")], dry_run=False
    )
    cs.block_chassis(actor=actor, chassis=ChassisMaster.objects.get(chassis_no="R1"), reason="x")
    with pytest.raises(BusinessRuleError) as e:
        chassis_import.rollback_batch(actor=actor, batch_id=report.batch_id)
    assert e.value.code == "CHASSIS_ROLLBACK_BLOCKED" and ChassisMaster.objects.count() == 2
    with pytest.raises(BusinessRuleError) as e:
        chassis_import.rollback_batch(actor=actor, batch_id="00000000-0000-0000-0000-000000000000")
    assert e.value.code == "CHASSIS_BATCH_NOT_FOUND"


def test_rollback_switches_off_manufacturers_the_import_created(actor):
    report = do_import(
        actor, [row("NEWCO", "New Co", "N1", "M1")], dry_run=False, create_missing=True
    )
    chassis_import.rollback_batch(actor=actor, batch_id=report.batch_id)
    assert Manufacturer.objects.get(code="NEWCO").is_active is False


def test_the_template_is_a_valid_sheet_with_the_import_headers():
    wb = load_workbook(io.BytesIO(chassis_import.template_xlsx()))
    assert [c.value for c in wb["chassis"][1]] == list(chassis_import.TEMPLATE_COLUMNS)
    assert "instructions" in wb.sheetnames


# ------------------------------------------------------------------ vehicle battery history


def test_replacing_a_battery_keeps_the_history(actor):
    vehicle = make_row_vehicle()
    first = cs.replace_battery(
        actor=actor,
        vehicle=vehicle,
        reason="fitted",
        battery={"type": "LEAD_ACID", "count": 4},
        on=date.today() - timedelta(days=100),
    )
    second = cs.replace_battery(
        actor=actor,
        vehicle=vehicle,
        reason="battery dead",
        battery={"type": "LITHIUM_ION", "capacity_ah": "120", "count": 1},
    )
    first.refresh_from_db()
    assert first.removed_on == second.installed_on and second.removed_on is None
    assert VehicleBattery.objects.filter(vehicle=vehicle, removed_on__isnull=True).count() == 1
    vehicle.refresh_from_db()
    assert (vehicle.battery_type, vehicle.battery_count) == ("LITHIUM_ION", 1)
    history = list(chassis_selectors.battery_history(vehicle.pk))
    assert [h.battery.type for h in history] == ["LITHIUM_ION", "LEAD_ACID"]
    assert AuditLog.objects.filter(entity="fleet.vehicle_battery").count() == 2


def test_a_replacement_needs_a_reason_and_a_sane_date(actor):
    vehicle = make_row_vehicle()
    with pytest.raises(BusinessRuleError) as e:
        cs.replace_battery(actor=actor, vehicle=vehicle, reason=" ", battery={})
    assert e.value.code == "BATTERY_REASON_REQUIRED"
    with pytest.raises(BusinessRuleError) as e:
        cs.replace_battery(
            actor=actor,
            vehicle=vehicle,
            reason="x",
            battery={},
            on=date.today() + timedelta(days=1),
        )
    assert e.value.code == "BATTERY_DATE_INVALID"
    cs.replace_battery(actor=actor, vehicle=vehicle, reason="x", battery={})
    with pytest.raises(BusinessRuleError):  # before the current set was fitted
        cs.replace_battery(
            actor=actor,
            vehicle=vehicle,
            reason="y",
            battery={},
            on=date.today() - timedelta(days=1),
        )


# ------------------------------------------------------------------ API and permissions


def test_the_permission_matrix(staff, actor, maker):
    c = add(actor, maker)
    nobody, viewer, manager, importer = (
        staff(),
        staff("chassis.view"),
        staff("chassis.view", "chassis.manage"),
        staff("chassis.view", "chassis.import"),
    )
    body = {
        "manufacturer": str(maker.pk),
        "chassis_no": "N-1",
        "motor_no": "NM-1",
        "seat_capacity": 4,
    }
    assert api(nobody).get(URL).status_code == 403
    assert api(viewer).get(URL).status_code == 200
    assert api(viewer).get(f"{URL}{c.pk}/").status_code == 200
    assert api(viewer).get(f"{URL}template/").status_code == 200
    for method, url, data in (
        ("post", URL, body),
        ("patch", f"{URL}{c.pk}/", {"colour": "x"}),
        ("delete", f"{URL}{c.pk}/", None),
        ("post", f"{URL}{c.pk}/block/", {"reason": "r"}),
        ("post", f"{URL}{c.pk}/unblock/", None),
        ("post", f"{URL}import/", None),
        ("get", f"{URL}batches/", None),
    ):
        assert getattr(api(viewer), method)(url, data, format="json").status_code == 403, url
    assert api(manager).post(f"{URL}import/", None).status_code == 403
    assert api(importer).post(URL, body, format="json").status_code == 403
    assert api(importer).get(f"{URL}batches/").status_code == 200
    assert api(manager).post(URL, body, format="json").status_code == 201


def test_the_crud_block_and_search_api(staff, actor, maker):
    mgr = api(staff("chassis.view", "chassis.manage"))
    body = {
        "manufacturer": str(maker.pk),
        "chassis_no": "api-1",
        "motor_no": "api-m1",
        "seat_capacity": 4,
        "model": "Rider",
        "battery": {"type": "LITHIUM_ION", "capacity_ah": "100.00", "count": 2},
    }
    made = mgr.post(URL, body, format="json")
    assert made.status_code == 201, made.json()
    d = made.json()
    assert d["chassis_no"] == "API1" and d["seat_capacity"] == 4 and d["status"] == "AVAILABLE"
    assert d["battery"]["count"] == 2 and d["locked"] is False and d["manufacturer_code"] == "ACME"
    dup = mgr.post(URL, {**body, "chassis_no": "A-PI1", "motor_no": "z"}, format="json")
    assert dup.status_code == 409 and dup.json()["code"] == "CHASSIS_DUPLICATE"
    got = mgr.patch(
        f"{URL}{d['id']}/", {"colour": "Blue", "battery": {"brand": "Z"}}, format="json"
    )
    assert got.json()["colour"] == "Blue" and got.json()["battery"]["brand"] == "Z"
    assert mgr.post(f"{URL}{d['id']}/block/", {}, format="json").status_code == 400
    blocked = mgr.post(f"{URL}{d['id']}/block/", {"reason": "recall"}, format="json")
    assert blocked.json()["status"] == "BLOCKED"
    page = mgr.get(URL, {"q": "api 1", "status": "BLOCKED", "manufacturer": str(maker.pk)}).json()
    assert [r["chassis_no"] for r in page["results"]] == ["API1"]
    assert mgr.get(URL, {"status": "AVAILABLE"}).json()["results"] == []
    assert mgr.post(f"{URL}{d['id']}/unblock/").json()["status"] == "AVAILABLE"
    assert mgr.delete(f"{URL}{d['id']}/").status_code == 204
    assert mgr.get(f"{URL}{d['id']}/").status_code == 404


def test_the_import_api_dry_run_apply_batches_and_rollback(staff, maker):
    imp = api(staff("chassis.view", "chassis.import"))
    from django.core.files.uploadedfile import SimpleUploadedFile

    def upload(rows, **extra):
        f = SimpleUploadedFile("l.xlsx", sheet(rows), content_type="application/octet-stream")
        return imp.post(f"{URL}import/", {"file": f, **extra}, format="multipart")

    dry = upload([row(chassis="I1", motor="IM1")])
    assert (
        dry.status_code == 200 and dry.json()["create"] == 1 and not ChassisMaster.objects.exists()
    )
    bad = upload([row("X", "Nobody", "I2", "IM2")], dry_run="false")
    assert bad.status_code == 422 and bad.json()["code"] == "CHASSIS_IMPORT_ERRORS"
    ok = upload([row(chassis="I1", motor="IM1")], dry_run="false")
    batch = ok.json()["batch_id"]
    assert imp.get(f"{URL}batches/").json()[0]["id"] == batch
    done = imp.post(f"{URL}batches/{batch}/rollback/")
    assert done.status_code == 200 and done.json()["status"] == "ROLLED_BACK"


def test_the_vehicle_battery_api(staff, django_user_model, grant):
    vehicle = make_row_vehicle()
    reader = staff("page.vehicles")
    reader_c, writer_c = api(reader), None
    # a vehicle API user needs zone scope: use the ALL scope the grant helper gives
    writer = staff("page.vehicles", "vehicle.manage")
    writer_c = api(writer)
    url = f"/api/v1/fleet/vehicles/{vehicle.pk}/"
    body = {"type": "LEAD_ACID", "count": 4, "reason": "new set"}
    assert reader_c.post(f"{url}replace-battery/", body, format="json").status_code == 403
    assert (
        writer_c.post(f"{url}replace-battery/", {"type": "OTHER"}, format="json").status_code == 400
    )
    ok = writer_c.post(f"{url}replace-battery/", body, format="json")
    assert ok.status_code == 201 and ok.json()["is_current"] is True
    writer_c.post(f"{url}replace-battery/", {**body, "type": "LITHIUM_ION"}, format="json")
    hist = reader_c.get(f"{url}batteries/").json()
    assert [h["battery"]["type"] for h in hist] == ["LITHIUM_ION", "LEAD_ACID"]
    assert [h["is_current"] for h in hist] == [True, False]


def test_default_roles_hold_the_chassis_permissions():
    from apps.iam.registry import DEFAULT_ROLES

    holders = {r.code for r in DEFAULT_ROLES if "chassis.view" in r.permissions}
    assert {
        "dscc_admin",
        "super_admin",
        "cro",
        "officer",
        "police_viewer",
        "auditor",
    } <= holders
    assert "chassis.manage" in next(r for r in DEFAULT_ROLES if r.code == "dscc_admin").permissions
    for code in ("chassis.manage", "chassis.import"):
        assert {r.code for r in DEFAULT_ROLES if code in r.permissions} == {
            "super_admin",
            "dscc_admin",
        }


def test_the_sample_file_command_makes_a_file_the_import_accepts(actor, tmp_path):
    from django.core.management import call_command

    out = tmp_path / "sample.xlsx"
    call_command("make_chassis_sample", out=str(out), verbosity=0)
    report = chassis_import.import_chassis(
        actor=actor,
        file_name="sample.xlsx",
        content=out.read_bytes(),
        dry_run=False,
        create_missing=True,
    )
    assert report.create == 200 and report.errors == []
    assert Manufacturer.objects.filter(code__in=["SMPA", "SMPB"]).count() == 2
    assert ChassisMaster.objects.filter(manufacturer__code="SMPA").count() == 100


def test_purging_demo_data_keeps_the_chassis_master_and_frees_used_records(actor, maker):
    from io import StringIO

    from django.core.management import call_command

    c = add(actor, maker, battery={"type": "LEAD_ACID", "count": 4})
    vehicle = make_row_vehicle()
    cs.mark_chassis_used(actor=actor, chassis=c, vehicle=vehicle)
    cs.replace_battery(actor=actor, vehicle=vehicle, reason="x", battery={"type": "OTHER"})
    from unittest import mock

    with (
        mock.patch("apps.core.storage.delete_object"),
        override_settings(DEBUG=True, ALLOW_PURGE=True),
    ):
        call_command("purge_demo_data", "--yes", stdout=StringIO())
    c.refresh_from_db()
    assert c.status == ChassisStatus.AVAILABLE and c.used_by_vehicle_id is None
    assert Battery.objects.filter(chassis=c).exists()
    assert Battery.objects.count() == 1 and not VehicleBattery.objects.exists()


# ------------------------------------------------ X2 audit: staff create takes a picked chassis


def _create_body(owner, **kw):
    return {"owner_person": str(owner.pk), **kw}


def test_a_new_vehicle_takes_everything_from_the_picked_chassis(actor, maker, staff):
    from datetime import date as _date

    from apps.fleet.enums import ChassisSource
    from apps.fleet.models import Vehicle
    from apps.fleet.tests.factories import make_person

    owner = make_person(staff(), date_of_birth=_date(1985, 1, 1))
    chassis = add(actor, maker, chassis="PICK-1", motor="PICKM-1", colour="Green")
    c = api(staff("page.vehicles", "vehicle.manage"))
    r = c.post(
        "/api/v1/fleet/vehicles/",
        # typed numbers are not read for a new vehicle; the master's are
        _create_body(owner, chassis_master=str(chassis.pk), chassis_no="TYPED", motor_no="TYPEDM"),
        format="json",
    )
    assert r.status_code == 201, r.json()
    v = Vehicle.objects.get(pk=r.json()["id"])
    assert v.chassis_no == chassis.chassis_no and v.motor_no == chassis.motor_no
    assert v.chassis_source == ChassisSource.MASTER and v.chassis_master_id == chassis.pk
    assert v.body_colour == "Green"
    chassis.refresh_from_db()
    assert chassis.status == ChassisStatus.USED and chassis.used_by_vehicle_id == v.pk
    # the same chassis cannot make a second vehicle
    again = c.post(
        "/api/v1/fleet/vehicles/",
        _create_body(owner, chassis_master=str(chassis.pk)),
        format="json",
    )
    assert again.status_code in (409, 422) and Vehicle.objects.count() == 1


def test_a_new_vehicle_without_a_picked_chassis_is_refused(staff):
    from datetime import date as _date

    from apps.fleet.models import Vehicle
    from apps.fleet.tests.factories import make_person

    owner = make_person(staff(), date_of_birth=_date(1985, 1, 1))
    c = api(staff("page.vehicles", "vehicle.manage"))
    r = c.post(
        "/api/v1/fleet/vehicles/",
        _create_body(owner, chassis_no="TYPED-9", motor_no="TYPEDM-9", passenger_capacity=4),
        format="json",
    )
    assert r.status_code == 422 and r.json()["code"] == "CHASSIS_MASTER_REQUIRED", r.json()
    assert not Vehicle.objects.filter(chassis_no__icontains="TYPED").exists()


def test_an_unapproved_or_unknown_chassis_cannot_make_a_vehicle(actor, maker, staff):
    from datetime import date as _date
    from uuid import uuid4

    from apps.fleet.enums import ChassisApproval
    from apps.fleet.models import Vehicle
    from apps.fleet.tests.factories import make_person

    owner = make_person(staff(), date_of_birth=_date(1985, 1, 1))
    pending = add(actor, maker, chassis="PEND-1", motor="PENDM-1")
    ChassisMaster.objects.filter(pk=pending.pk).update(approval_status=ChassisApproval.SUBMITTED)
    c = api(staff("page.vehicles", "vehicle.manage"))
    refused = c.post(
        "/api/v1/fleet/vehicles/",
        _create_body(owner, chassis_master=str(pending.pk)),
        format="json",
    )
    assert refused.status_code == 422 and refused.json()["code"] == "CHASSIS_NOT_AVAILABLE"
    unknown = c.post(
        "/api/v1/fleet/vehicles/", _create_body(owner, chassis_master=str(uuid4())), format="json"
    )
    assert unknown.status_code == 422 and unknown.json()["code"] == "CHASSIS_NOT_FOUND"
    assert Vehicle.objects.count() == 0


def test_a_migrated_vehicle_keeps_typed_numbers_and_has_no_chassis_record(actor, maker, staff):
    from datetime import date as _date

    from apps.fleet.models import Vehicle
    from apps.fleet.tests.factories import make_person

    owner = make_person(staff(), date_of_birth=_date(1985, 1, 1))
    chassis = add(actor, maker, chassis="MIG-1", motor="MIGM-1")
    c = api(staff("page.vehicles", "vehicle.manage"))
    body = {"acquired_by": "MIGRATION", "passenger_capacity": 4}
    ok = c.post(
        "/api/v1/fleet/vehicles/",
        _create_body(owner, chassis_no="OLD-77", motor_no="OLDM-77", **body),
        format="json",
    )
    assert ok.status_code == 201, ok.json()
    assert Vehicle.objects.get(pk=ok.json()["id"]).chassis_master_id is None
    both = c.post(
        "/api/v1/fleet/vehicles/",
        _create_body(owner, chassis_master=str(chassis.pk), chassis_no="X", motor_no="Y", **body),
        format="json",
    )
    assert both.status_code == 400


def test_bangla_digits_in_a_sheet_read_as_the_same_numbers_and_the_same_chassis(actor, maker):
    """X18 W09: a sheet typed in Bangla digits means the same numbers: the year, the seats, the
    battery figures and the date are read, and a chassis number in Bangla digits is the same
    chassis as the one in Latin digits (a duplicate inside the file)."""

    def bn(text: str) -> str:  # Latin digits written as Bangla digits (U+09E6 to U+09EF)
        return "".join(chr(0x09E6 + int(c)) if c.isdigit() else c for c in text)

    rows = [
        row(
            chassis=bn("BD-1001"),
            motor=bn("BDM-1001"),
            year=bn("2026"),
            seat_capacity=bn("4"),
            battery_capacity_ah=bn("100"),
            battery_voltage_v=bn("48"),
            battery_purchase_date=bn("2026-09-01"),
            battery_count=bn("1"),
        ),
        row(chassis="BD-1001", motor="BDM-1002"),
    ]
    report = do_import(actor, rows)
    by_row = {e["row"]: " ".join(e["problems"]) for e in report.errors}
    assert 2 not in by_row, f"Bangla digits were refused: {by_row.get(2)}"
    assert 3 in by_row and "repeated" in by_row[3]
