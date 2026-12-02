"""W4.1: manufacturer licence and capacities, models, chassis drafts, Excel + ZIP import,
submission, and that one manufacturer never sees another."""

import io
import zipfile
from datetime import timedelta
from pathlib import Path

import pytest
from django.core import mail  # noqa: F401
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from openpyxl import Workbook
from PIL import Image
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.fleet import manufacturers, services, submissions
from apps.fleet.enums import ChassisApproval, ManufacturerStatus, SubmissionStatus
from apps.fleet.models import ChassisMaster, Manufacturer

pytestmark = pytest.mark.django_db

PORTAL = "/api/v1/fleet/portal/"
VIEWS = ("front", "back", "left", "right", "plate")


@pytest.fixture
def admin(django_user_model, grant):
    user = django_user_model.objects.create_user(
        "mfr-admin@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "settings.fleet_masters_manage", "page.settings", "chassis.view", "chassis.manage")
    return user


def make_maker(admin, code="ACME", seats=(2, 4), valid_to=None, **over):
    return services.create_manufacturer(
        actor=admin,
        code=code,
        name_bn=f"{code} বাংলা",
        name_en=f"{code} Motors",
        licence_no=f"L-{code}",
        licence_valid_to=valid_to or timezone.localdate() + timedelta(days=200),
        seats=seats,
        **over,
    )


def maker_user(django_user_model, grant, maker, n=1):
    from django.core.management import call_command

    from apps.iam.models import Role, UserRole

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    user = django_user_model.objects.create_user(
        f"{maker.code.lower()}{n}@mfr.local",
        "pw-12345-test",
        user_type="STAFF",
        organisation=maker.organisation,
    )
    UserRole.objects.create(user=user, role=Role.objects.get(code="manufacturer_user"))
    return user


@pytest.fixture
def acme(admin):
    return make_maker(admin)


@pytest.fixture
def user(django_user_model, grant, acme):
    return maker_user(django_user_model, grant, acme)


def client(u):
    c = APIClient()
    c.force_authenticate(u)
    return c


def jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (10, 120, 30)).save(buf, "JPEG")
    return buf.getvalue()


def rows_xlsx(rows, extra=None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append(list(submissions.TEMPLATE_COLUMNS))
    for r in rows:
        ws.append([r.get(c, "") for c in submissions.TEMPLATE_COLUMNS])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def row(n, model="Rider", **over):
    base = dict(
        chassis_no=f"CH-{n:04d}", motor_no=f"MT-{n:04d}", model=model, year=2026, colour="Green",
        seat_capacity=4, body_type="Open", length_mm=2400, width_mm=1200, height_mm=1700,
        controller_no=f"CT-{n}", speed_limiter_kmh=20, horn_db=35, speedometer_fitted="yes",
        battery_type="LITHIUM_ION", battery_capacity_ah=100, battery_voltage_v=48,
        battery_brand="Brand", battery_serial=f"B-{n}", battery_count=1, battery_weight_kg=24,
    )  # fmt: skip
    base.update(over)
    return base


def images_zip(numbers, views=VIEWS) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n in numbers:
            for v in views:
                z.writestr(f"photos/CH-{n:04d}_{v}.jpg", jpeg())
    return buf.getvalue()


def do_import(u, content, images=None, dry_run=False, name="list.xlsx"):
    data = {"file": SimpleUploadedFile(name, content), "dry_run": "true" if dry_run else "false"}
    if images is not None:
        data["images"] = SimpleUploadedFile("images.zip", images)
    return client(u).post(PORTAL + "batches/import/", data, format="multipart")


def approved_model(admin, user, maker, name, seats=4):
    """A model the manufacturer adds and DSCC approves (since X1.1 S3 a portal model starts
    PENDING and cannot be used for chassis until then)."""
    from apps.fleet import model_review

    pending = submissions.add_model(actor=user, maker=maker, model_name=name, seats=seats)
    return model_review.decide(actor=admin, model=pending, approve=True)


@pytest.fixture
def rider(admin, user):
    return approved_model(admin, user, submissions.maker_for_user(user), "Rider")


# ------------------------------------------------------------------ licence and capacities


def test_a_manufacturer_needs_a_licence_and_gets_an_organisation_and_seats(admin):
    with pytest.raises(BusinessRuleError) as e:
        services.create_manufacturer(actor=admin, name_bn="ক", name_en="NoLicence", code="NL")
    assert e.value.code == "MANUFACTURER_LICENCE_REQUIRED"
    m = make_maker(admin, "BETA", seats=(2,))
    assert m.organisation.kind == "MANUFACTURER" and m.organisation.code.startswith("MFR-")
    assert manufacturers.allowed_seats(m) == [2]
    assert AuditLog.objects.filter(entity="fleet.manufacturer_capacity").exists()


def test_the_admin_api_creates_a_manufacturer_with_its_seats_and_changes_them(admin):
    c = client(admin)
    body = {
        "code": "GAMMA", "name_bn": "গ", "name_en": "Gamma", "licence_no": "L-9",
        "licence_valid_to": str(timezone.localdate() + timedelta(days=30)), "seats": [4],
    }  # fmt: skip
    made = c.post("/api/v1/fleet/manufacturers/", body, format="json")
    assert made.status_code == 201 and made.json()["seats"] == [4]
    assert made.json()["licence_valid"] is True
    mid = made.json()["id"]
    changed = c.patch(f"/api/v1/fleet/manufacturers/{mid}/", {"seats": [2, 4]}, format="json")
    assert changed.status_code == 200 and changed.json()["seats"] == [2, 4]
    missing = c.post(
        "/api/v1/fleet/manufacturers/",
        {"code": "X", "name_bn": "ক", "name_en": "X"},
        format="json",
    )
    assert missing.status_code in (400, 422)


def test_a_capacity_in_use_cannot_be_taken_away_and_models_must_use_an_allowed_one(
    admin, user, acme, rider
):
    with pytest.raises(BusinessRuleError) as e:
        manufacturers.set_capacities(actor=admin, manufacturer=acme, seats=[2])
    assert e.value.code == "CAPACITY_IN_USE"
    manufacturers.set_capacities(actor=admin, manufacturer=acme, seats=[4])
    with pytest.raises(BusinessRuleError) as no:
        submissions.add_model(actor=user, maker=acme, model_name="Mini", seats=2)
    assert no.value.code == "SEATS_NOT_ALLOWED"
    with pytest.raises(BusinessRuleError):
        manufacturers.set_capacities(actor=admin, manufacturer=acme, seats=[3])


def test_an_expired_licence_blocks_adding_and_submitting_and_the_job_suspends_it(
    admin, user, acme, rider
):
    draft = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0001", motor_no="MT-0001", model="Rider"
    )
    Manufacturer.objects.filter(pk=acme.pk).update(
        licence_valid_to=timezone.localdate() - timedelta(days=1)
    )
    acme.refresh_from_db()
    assert not manufacturers.licence_valid(acme)
    with pytest.raises(BusinessRuleError) as add:
        submissions.add_chassis(
            actor=user, maker=acme, chassis_no="CH-0002", motor_no="MT-0002", model="Rider"
        )
    assert add.value.code == "MANUFACTURER_LICENCE_INVALID"
    with pytest.raises(BusinessRuleError) as sub:
        submissions.submit(actor=user, maker=acme, chassis_ids=[draft.pk])
    assert sub.value.code == "MANUFACTURER_LICENCE_INVALID"
    assert manufacturers.expire_licences() == 1
    acme.refresh_from_db()
    assert acme.status == ManufacturerStatus.SUSPENDED
    assert manufacturers.expire_licences() == 0  # idempotent
    # X3.1 (ADR-X31): the holder is told by the licence job, once
    from apps.licensing import jobs
    from apps.licensing.models import Licence

    Licence.objects.filter(organisation=acme.organisation).update(
        valid_from=timezone.localdate() - timedelta(days=30),
        valid_until=timezone.localdate() - timedelta(days=1),
    )
    assert jobs.expire_due() == 1
    assert jobs.expire_due() == 0
    assert EventLog.objects.filter(code="licence.expired").count() == 1
    assert not EventLog.objects.filter(code="manufacturer.licence_expired").exists()
    with pytest.raises(BusinessRuleError):  # no re-activation on the old date
        services.update_manufacturer(actor=admin, manufacturer=acme, status="ACTIVE")
    services.update_manufacturer(
        actor=admin,
        manufacturer=acme,
        status="ACTIVE",
        licence_valid_to=timezone.localdate() + timedelta(days=365),
    )
    acme.refresh_from_db()
    assert manufacturers.licence_valid(acme)


# ------------------------------------------------------------------ one chassis


def test_a_chassis_takes_its_seats_from_the_model_and_obeys_the_limits(user, acme, rider):
    c = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0001", motor_no="MT-0001", model="rider"
    )
    assert c.approval_status == ChassisApproval.DRAFT
    assert c.seat_capacity == 4 and c.model == "Rider" and c.approved_model_id == rider.pk
    base = dict(actor=user, maker=acme, chassis_no="CH-0002", motor_no="MT-0002")
    for bad, code in (
        ({"model": "Unknown"}, "CHASSIS_MODEL_UNKNOWN"),
        ({"model": "Rider", "seat_capacity": 2}, "CHASSIS_SEATS_MISMATCH"),
        ({"model": "Rider", "speed_limiter_kmh": "25.1"}, "CHASSIS_RATING_TOO_HIGH"),
        ({"model": "Rider", "horn_db": "41"}, "CHASSIS_RATING_TOO_HIGH"),
    ):
        with pytest.raises(BusinessRuleError) as e:
            submissions.add_chassis(**base, **bad)
        assert e.value.code == code
    ok = submissions.add_chassis(**base, model="Rider", speed_limiter_kmh="25", horn_db="40")
    ok.refresh_from_db()
    assert str(ok.speed_limiter_kmh) == "25.0"


def test_the_limits_come_from_the_settings_not_the_code(user, acme, rider):
    from apps.core import settings_store

    assert str(settings_store.get_value("CHASSIS_MAX_SPEED_LIMITER_KMH")) in ("25", "25.0")
    assert not any(
        "25" in line and "speed" in line.lower()
        for line in Path(submissions.__file__).read_text().splitlines()
        if not line.strip().startswith(("#", '"'))
    )


def test_a_chassis_seat_count_is_two_or_four_everywhere(acme):
    from django.db import IntegrityError, transaction

    from apps.fleet import chassis_services

    with pytest.raises(BusinessRuleError):
        chassis_services.create_chassis(
            actor=None, manufacturer_id=acme.pk, chassis_no="X-1", motor_no="Y-1", seat_capacity=3
        )
    c = chassis_services.create_chassis(
        actor=None, manufacturer_id=acme.pk, chassis_no="X-2", motor_no="Y-2", seat_capacity=2
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        ChassisMaster.objects.filter(pk=c.pk).update(seat_capacity=3)


def test_staff_chassis_selection_only_sees_approved_chassis(user, acme, rider):
    from apps.fleet import chassis_services

    c = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-7777", motor_no="MT-7777", model="Rider"
    )
    assert chassis_services.lookup_for_application("CH7777") == []
    ChassisMaster.objects.filter(pk=c.pk).update(approval_status=ChassisApproval.APPROVED)
    assert len(chassis_services.lookup_for_application("CH7777")) == 1


# ------------------------------------------------------------------ import and submit


def test_ten_chassis_by_excel_with_images_are_drafted_and_submitted(user, acme, rider, admin):
    content = rows_xlsx([row(n) for n in range(1, 11)])
    check = do_import(user, content, images_zip(range(1, 11)), dry_run=True)
    assert check.status_code == 200
    assert check.json()["create"] == 10 and check.json()["images"] == 50
    assert check.json()["errors"] == [] and ChassisMaster.objects.count() == 0
    done = do_import(user, content, images_zip(range(1, 11)))
    assert done.status_code == 200 and done.json()["batch_id"]
    assert ChassisMaster.objects.filter(approval_status="DRAFT", manufacturer=acme).count() == 10
    one = ChassisMaster.objects.get(chassis_no="CH0001")
    assert one.photos.filter(is_current=True).count() == 5 and one.seat_capacity == 4
    assert one.battery.serial_no == "B-1"
    bid = done.json()["batch_id"]
    rows = client(user).get(PORTAL + f"chassis/?batch={bid}").json()
    assert rows["count"] == 10 and rows["results"][0]["missing"] == []
    sub = client(user).post(PORTAL + "chassis/submit/", {"batch": bid}, format="json")
    assert sub.status_code == 200 and sub.json()["submitted"] == 10
    assert ChassisMaster.objects.filter(approval_status="SUBMITTED").count() == 10
    from apps.fleet.models import ChassisBatch

    assert ChassisBatch.objects.get(pk=bid).status == SubmissionStatus.SUBMITTED
    assert EventLog.objects.filter(code="chassis.batch_submitted").count() == 1
    assert AuditLog.objects.filter(action="SUBMIT", entity="fleet.chassis_batch").count() == 1
    # submitted rows are frozen for the manufacturer and not yet visible to selection
    cid = str(one.pk)
    edit = client(user).patch(PORTAL + f"chassis/{cid}/", {"colour": "Red"}, format="json")
    assert edit.status_code in (400, 422)
    again = client(user).post(PORTAL + "chassis/submit/", {"batch": bid}, format="json")
    assert again.status_code in (400, 422)


def test_any_error_in_the_file_stops_the_whole_import(user, acme, rider):
    content = rows_xlsx(
        [
            row(1),
            row(2, chassis_no="CH-0001"),  # repeated
            row(3, model="Nope"),
            row(4, seat_capacity=2),
            row(5, speed_limiter_kmh=30),
            row(6, speedometer_fitted="maybe"),
        ]
    )
    bad = do_import(user, content)
    assert bad.status_code in (400, 422)
    report = bad.json()["data"]["report"]
    assert {e["row"] for e in report["errors"]} >= {3, 4, 5, 6, 7}
    assert ChassisMaster.objects.count() == 0


def test_the_zip_is_matched_by_name_and_oversized_ones_are_refused(user, acme, rider):
    content = rows_xlsx([row(1), row(2)])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("CH-0001_front.jpg", jpeg())
        z.writestr("CH-0001_chassis_plate.png", jpeg())
        z.writestr("CH-0009_front.jpg", jpeg())  # not in the list
        z.writestr("CH-0002_sideways.jpg", jpeg())  # not a view
        z.writestr("readme.txt", b"hello")
    report = do_import(user, content, buf.getvalue(), dry_run=True).json()
    assert report["images"] == 2
    assert set(report["unmatched_images"]) == {
        "CH-0009_front.jpg", "CH-0002_sideways.jpg", "readme.txt"
    }  # fmt: skip
    many = io.BytesIO()
    with zipfile.ZipFile(many, "w") as z:
        for i in range(40):
            z.writestr(f"CH-0001_front{i}.jpg", jpeg())
    assert do_import(user, content, many.getvalue(), dry_run=True).status_code in (400, 422)
    assert do_import(user, content, b"not a zip", dry_run=True).status_code in (400, 422)


def test_a_draft_can_be_fixed_and_removed_but_needs_everything_to_be_submitted(user, acme, rider):
    c = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0100", motor_no="MT-0100", model="Rider"
    )
    api = client(user)
    row_ = api.get(PORTAL + f"chassis/{c.pk}/").json()
    assert "photo front" in row_["missing"] and "colour" in row_["missing"]
    with pytest.raises(BusinessRuleError) as e:
        submissions.submit(actor=user, maker=acme, chassis_ids=[c.pk])
    assert e.value.code == "CHASSIS_INCOMPLETE"
    assert (
        api.patch(PORTAL + f"chassis/{c.pk}/", {"colour": "Red"}, format="json").status_code == 200
    )
    assert api.delete(PORTAL + f"chassis/{c.pk}/").status_code == 204
    assert not ChassisMaster.objects.filter(pk=c.pk).exists()


def test_the_template_has_the_columns_and_the_limits(user, acme):
    res = client(user).get(PORTAL + "template/")
    assert res.status_code == 200 and res["Content-Type"].startswith("application/vnd.openxml")
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(res.content))
    assert [c.value for c in wb["chassis"][1]] == list(submissions.TEMPLATE_COLUMNS)
    assert any("at most 25" in (r[0].value or "") for r in wb["instructions"].iter_rows())


# ------------------------------------------------------------------ isolation


def test_one_manufacturer_never_sees_or_touches_another(
    admin, django_user_model, grant, user, acme, rider
):
    other = make_maker(admin, "OMEGA")
    stranger = maker_user(django_user_model, grant, other)
    submissions.add_model(actor=stranger, maker=other, model_name="Rider", seats=4)  # same name
    mine = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0500", motor_no="MT-0500", model="Rider"
    )
    theirs = client(stranger)
    assert theirs.get(PORTAL + "chassis/").json()["count"] == 0
    assert theirs.get(PORTAL + f"chassis/{mine.pk}/").status_code == 404
    assert (
        theirs.patch(PORTAL + f"chassis/{mine.pk}/", {"colour": "x"}, format="json").status_code
        == 404
    )
    assert theirs.delete(PORTAL + f"chassis/{mine.pk}/").status_code == 404
    assert theirs.get(PORTAL + "batches/").json()["count"] == 0
    assert client(user).get(PORTAL + "models/").json()[0]["model_name"] == "Rider"
    done = theirs.post(PORTAL + "chassis/submit/", {"chassis": [str(mine.pk)]}, format="json")
    assert done.status_code in (400, 422)  # nothing of theirs to submit
    mine.refresh_from_db()
    assert mine.approval_status == ChassisApproval.DRAFT
    # a model of the other manufacturer cannot be used for a chassis
    other_model = approved_model(admin, stranger, other, "Only")
    with pytest.raises(BusinessRuleError) as e:
        submissions.add_chassis(
            actor=user, maker=acme, chassis_no="CH-0501", motor_no="MT-0501", model="Only"
        )
    assert e.value.code == "CHASSIS_MODEL_UNKNOWN" and other_model


def test_staff_and_other_organisations_have_no_portal(admin, django_user_model, grant):
    for u in (admin,):
        assert client(u).get(PORTAL + "me/").status_code == 403
    citizen = django_user_model.objects.create_user("c@x.local", "pw-12345-test")
    assert client(citizen).get(PORTAL + "chassis/").status_code == 403


def test_the_dscc_staff_list_hides_manufacturer_drafts(admin, user, acme, rider):
    submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0800", motor_no="MT-0800", model="Rider"
    )
    res = client(admin).get("/api/v1/fleet/chassis/")
    assert res.status_code == 200 and res.json()["count"] == 0


def test_manufacturer_people_cannot_read_dscc_or_citizen_documents(
    user, acme, admin, django_user_model
):
    """`document.view` reads every person, application and vehicle document of DSCC: a
    manufacturer user must never reach them, even when a role gives them that permission."""
    from apps.core import files as core_files
    from apps.core.enums import FilePurpose
    from apps.iam.registry import DEFAULT_ROLES

    roles = {r.code: r.permissions for r in DEFAULT_ROLES}
    assert "document.view" not in roles["manufacturer_user"]
    assert "document.view" not in roles["manufacturer_admin"]
    staff = django_user_model.objects.create_user(
        "doc-staff@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    nid_copy = core_files.upload(
        actor=staff,
        uploaded_file=SimpleUploadedFile("nid.jpg", jpeg()),
        purpose=FilePurpose.PERSON_DOC,
        app="person",
    )
    assert not core_files.can_access(user, nid_copy)
    # even if the permission were somehow given (the database already refuses a DSCC role here)
    from unittest import mock

    with mock.patch("apps.core.files.user_has_permission", return_value=True):
        assert not core_files.can_access(user, nid_copy)


def test_the_manufacturer_roles_have_the_portal_and_not_the_staff_chassis_pages():
    from apps.iam.registry import DEFAULT_ROLES

    for code in ("manufacturer_admin", "manufacturer_user"):
        perms = next(r for r in DEFAULT_ROLES if r.code == code).permissions
        assert {"page.manufacturer", "manufacturer.chassis_manage"} <= set(perms)
        assert "chassis.view" not in perms


def test_creating_a_manufacturer_is_audited_with_its_organisation(admin):
    m = make_maker(admin, "DELTA")
    assert AuditLog.objects.filter(entity="iam.organisation", entity_id=m.organisation_id).exists()


def test_a_manufacturer_user_with_the_staff_page_still_sees_only_their_own_chassis(
    admin, django_user_model, grant, user, acme, rider
):
    from apps.iam.models import Permission, Role, RolePermission

    other = make_maker(admin, "OMEGA")
    approved_model(admin, user, acme, "Own", seats=2)
    mine = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0900", motor_no="MT-0900", model="Own"
    )
    ChassisMaster.objects.filter(pk=mine.pk).update(approval_status=ChassisApproval.SUBMITTED)
    from apps.fleet import chassis_services

    theirs = chassis_services.create_chassis(
        actor=None, manufacturer_id=other.pk, chassis_no="OM-1", motor_no="OM-M1", seat_capacity=4
    )
    perm, _ = Permission.objects.get_or_create(
        code="chassis.view",
        defaults={"module": "fleet", "kind": "ACTION", "name_bn": "x", "name_en": "x"},
    )
    RolePermission.objects.get_or_create(
        role=Role.objects.get(code="manufacturer_user"), permission=perm
    )
    from apps.iam import access

    access.bump_user_version(user.pk)
    rows = client(user).get("/api/v1/fleet/chassis/").json()
    assert [r["chassis_no"] for r in rows["results"]] == ["CH0900"]
    assert client(user).get(f"/api/v1/fleet/chassis/{theirs.pk}/").status_code == 404


def test_a_manufacturer_cannot_attach_a_picture_another_organisation_uploaded(
    user, acme, rider, admin, django_user_model, grant
):
    """An unguessable id is not an access check: the file must come from the same organisation."""
    from apps.core import files
    from apps.core.enums import FilePurpose

    other = make_maker(admin, code="OTHR")
    stranger = maker_user(django_user_model, grant, other)
    foreign = files.upload(
        actor=stranger,
        uploaded_file=SimpleUploadedFile("x.jpg", jpeg()),
        purpose=FilePurpose.VEHICLE_PHOTO,
        app="fleet",
    )
    mine = files.upload(
        actor=user,
        uploaded_file=SimpleUploadedFile("y.jpg", jpeg()),
        purpose=FilePurpose.VEHICLE_PHOTO,
        app="fleet",
    )
    c = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0200", motor_no="MT-0200", model="Rider"
    )
    with pytest.raises(BusinessRuleError) as e:
        submissions.set_photo(actor=user, chassis=c, view="FRONT", file_id=foreign.pk)
    assert e.value.code == "PHOTO_FILE_INVALID"
    assert submissions.set_photo(actor=user, chassis=c, view="FRONT", file_id=mine.pk)


def test_the_dry_run_rejects_a_file_named_like_a_picture_that_is_not_one(user, acme, rider):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for v in VIEWS:
            z.writestr(f"CH-0001_{v}.jpg", jpeg())
        z.writestr("CH-0001_front.jpg", b"not a picture at all")  # replaced below
    pics = zipfile.ZipFile(io.BytesIO(buf.getvalue()))
    assert pics  # (a duplicate name keeps the last one written)
    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("CH-0001_front.jpg", b"not a picture at all")
        for v in VIEWS[1:]:
            z.writestr(f"CH-0001_{v}.jpg", jpeg())
    res = do_import(user, rows_xlsx([row(1)]), bad.getvalue(), dry_run=True)
    assert res.status_code == 200
    problems = res.json()["errors"][0]["problems"]
    assert any("not a JPEG or PNG picture" in p for p in problems)
    # and the real import refuses it too, before anything is saved
    real = do_import(user, rows_xlsx([row(1)]), bad.getvalue())
    assert real.status_code in (400, 422) and ChassisMaster.objects.count() == 0


def test_a_colleague_sees_the_pictures_of_their_organisations_chassis_and_no_one_else_does(
    user, acme, rider, admin, django_user_model, grant
):
    from apps.core import files as core_files
    from apps.core.enums import FilePurpose

    colleague = maker_user(django_user_model, grant, acme, n=2)
    other = make_maker(admin, code="OTHR")
    stranger = maker_user(django_user_model, grant, other)
    c = submissions.add_chassis(
        actor=user, maker=acme, chassis_no="CH-0300", motor_no="MT-0300", model="Rider"
    )
    stored = core_files.upload(
        actor=user,
        uploaded_file=SimpleUploadedFile("p.jpg", jpeg()),
        purpose=FilePurpose.VEHICLE_PHOTO,
        app="fleet",
    )
    submissions.set_photo(actor=user, chassis=c, view="FRONT", file_id=stored.pk)
    assert core_files.can_access(user, stored)
    assert core_files.can_access(colleague, stored)
    assert not core_files.can_access(stranger, stored)


def test_a_manufacturer_is_warned_30_and_7_days_before_its_licence_ends_once(
    admin, django_user_model
):
    """X3.1 (ADR-X31): the reminders are the licence job's (LICENCE_REMINDER_DAYS, 30/7/1 by
    default); the manufacturer job no longer sends its own."""
    from apps.licensing import jobs
    from apps.licensing import services as licensing_services
    from apps.licensing.models import Licence

    today = timezone.localdate()
    thirty = make_maker(admin, code="THRT", valid_to=today + timedelta(days=30))
    seven = make_maker(admin, code="SEVN", valid_to=today + timedelta(days=7))
    make_maker(admin, code="FARR", valid_to=today + timedelta(days=100))
    assert jobs.remind_expiring(today) == 2
    assert jobs.remind_expiring(today) == 0  # a repeat run does not send it again
    logged = EventLog.objects.filter(code="licence.expiring")
    assert {e.payload["days_left"] for e in logged} == {30, 7}
    held = {str(Licence.objects.get(organisation=m.organisation).pk) for m in (thirty, seven)}
    assert {e.payload["licence"] for e in logged} == held
    assert not EventLog.objects.filter(code="manufacturer.licence_expiring").exists()
    # the next day it is the 29th day: no new notice
    assert jobs.remind_expiring(today + timedelta(days=1)) == 0
    # a suspended licence is not reminded
    licensing_services.suspend(
        actor=admin,
        licence=Licence.objects.get(organisation=thirty.organisation),
        reason="test",
    )
    assert jobs.remind_expiring(today + timedelta(days=23)) == 0


def test_the_portal_tells_how_many_days_the_licence_has_left(user, acme):
    me = client(user).get(PORTAL + "me/").json()
    assert me["licence_days_left"] == 200
