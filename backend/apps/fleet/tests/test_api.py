from datetime import date, timedelta

import pytest
from rest_framework.test import APIClient

from apps.core import files, pii
from apps.core.models import AuditLog, File
from apps.fleet import services
from apps.fleet.tests.factories import make_driver, make_garage, make_person, make_ward, make_zone
from apps.geo.enums import GarageStatus
from apps.iam.enums import ScopeType
from apps.iam.models import UserRole

pytestmark = pytest.mark.django_db
F = "/api/v1/fleet/"
G = "/api/v1/geo/"


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes, **scope):
        n["i"] += 1
        user = django_user_model.objects.create_user(
            f"f{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(user, *codes, **scope)
        return user

    return make


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def owner(staff):
    return make_person(staff(), date_of_birth=date(1985, 1, 1))


def vbody(owner, **kw):
    return {
        "owner_person": str(owner.pk),
        "chassis_no": "CH-1001",
        "motor_no": "MT-1001",
        "passenger_capacity": 4,
        # X2 audit (decision "option a"): typed numbers belong to a migrated vehicle; a new one
        # picks a chassis (see test_x2_vehicle_from_master.py)
        "acquired_by": "MIGRATION",
        **kw,
    }


def pfile(user):
    return File.objects.create(
        bucket="b",
        object_key=f"v/{File.objects.count()}.jpg",
        original_name="p.jpg",
        mime_type="image/jpeg",
        size_bytes=1,
        sha256="0" * 64,
        purpose="VEHICLE_PHOTO",
        uploaded_by=user,
    )


def test_create_vehicle_returns_detail_with_the_owner_nid_in_full(staff, owner):
    u = staff("page.vehicles", "vehicle.manage")
    r = api(u).post(F + "vehicles/", vbody(owner, chassis_no="ab-12 34"), format="json")
    assert r.status_code == 201, r.json()
    d = r.json()
    assert (
        d["chassis_no"] == "AB1234" and d["chassis_no_raw"] == "ab-12 34" and d["status"] == "DRAFT"
    )
    assert d["owner"]["person_id"] == str(owner.pk)
    assert d["owner"]["nid"] == pii.plain_nid(owner) and "•" not in str(d["owner"])
    assert d["owner"]["owner_no"].startswith("OWN-") and d["drivers"] == [] and d["garage"] is None
    assert "nid_encrypted" not in str(d["owner"]) and "nid_hash" not in str(d["owner"])
    assert d["owner_name_bn"] == owner.name_bn


def test_duplicate_chassis_is_409_and_check_duplicates_names_the_owner(staff, owner):
    u = staff("page.vehicles", "vehicle.manage", "page.owners")  # X2.2: the owner's NID needs it
    c = api(u)
    first = c.post(F + "vehicles/", vbody(owner), format="json").json()
    r = c.post(F + "vehicles/", vbody(owner, chassis_no="ch 1001", motor_no="OTHER"), format="json")
    assert (
        r.status_code == 409 and r.json()["code"] == "VEHICLE_DUPLICATE" and r.json()["message_bn"]
    )
    assert r.json()["data"]["vehicle_id"] == first["id"]
    q = c.get(F + "vehicles/check-duplicates/", {"chassis_no": "ch-1001", "motor_no": "zzz"}).json()
    assert [d["field"] for d in q["duplicates"]] == ["chassis"]
    dup = q["duplicates"][0]
    assert dup["owner_name_bn"] == owner.name_bn and dup["owner_nid"] == pii.plain_nid(owner)
    lean = api(staff("page.vehicles", "vehicle.manage")).get(
        F + "vehicles/check-duplicates/", {"chassis_no": "ch-1001"}
    )
    assert lean.json()["duplicates"][0]["owner_nid"] == ""  # no owner or driver page: no NID
    assert c.get(F + "vehicles/check-duplicates/", {"chassis_no": "fresh"}).json() == {
        "duplicates": []
    }
    # exclude the vehicle being edited
    assert (
        c.get(
            F + "vehicles/check-duplicates/", {"chassis_no": "ch1001", "exclude": first["id"]}
        ).json()["duplicates"]
        == []
    )


def test_validation_errors(staff, owner):
    c = api(staff("page.vehicles", "vehicle.manage"))
    assert (
        c.post(
            F + "vehicles/",
            {"owner_person": str(owner.pk), "acquired_by": "MIGRATION"},
            format="json",
        ).status_code
        == 400
    )
    assert (
        c.post(F + "vehicles/", vbody(owner, passenger_capacity=0), format="json").status_code
        == 400
    )
    r = c.post(F + "vehicles/", vbody(owner, chassis_no=" - "), format="json")
    assert r.status_code == 422 and r.json()["code"] == "SERIAL_REQUIRED"


def test_permission_matrix(staff, owner):
    admin = staff("page.vehicles", "vehicle.manage")
    v = api(admin).post(F + "vehicles/", vbody(owner), format="json").json()
    vid = v["id"]
    driver = make_driver(admin)
    nobody, reader, writer = (
        staff(),
        staff("page.vehicles"),
        staff("page.vehicles", "vehicle.manage"),
    )
    cases = [
        ("get", "vehicles/", None, {nobody: 403, reader: 200}),
        ("get", f"vehicles/{vid}/", None, {nobody: 403, reader: 200}),
        (
            "post",
            "vehicles/",
            vbody(owner, chassis_no="X-1", motor_no="Y-1"),
            {reader: 403, writer: 201},
        ),
        ("patch", f"vehicles/{vid}/", {"body_colour": "Green"}, {reader: 403, writer: 200}),
        ("get", "vehicles/check-duplicates/?chassis_no=zz", None, {nobody: 403, reader: 200}),
        (
            "post",
            f"vehicles/{vid}/assign-driver/",
            {"driver_person": str(driver.pk), "shift": "DAY"},
            {reader: 403, writer: 200},
        ),
        ("get", f"vehicles/{vid}/photos/", None, {nobody: 403, reader: 200}),
    ]
    for method, path, data, expect in cases:
        for user, code in expect.items():
            r = getattr(api(user), method)(F + path, data, format="json")
            assert r.status_code == code, (method, path, code, r.status_code, r.content[:200])
    assert APIClient().get(F + "vehicles/").status_code in (401, 403)


def test_photos_and_the_download_rule(staff, owner):
    u = staff("page.vehicles", "vehicle.manage")
    c = api(u)
    vid = c.post(F + "vehicles/", vbody(owner), format="json").json()["id"]
    for view in ("FRONT", "BACK", "LEFT", "RIGHT", "CHASSIS_NO", "MOTOR_NO"):
        r = c.post(
            f"{F}vehicles/{vid}/photos/", {"view": view, "file_id": str(pfile(u).pk)}, format="json"
        )
        assert r.status_code == 201, r.json()
    detail = c.get(f"{F}vehicles/{vid}/").json()
    assert sorted(p["view"] for p in detail["photos"]) == [
        "BACK",
        "CHASSIS_NO",
        "FRONT",
        "LEFT",
        "MOTOR_NO",
        "RIGHT",
    ]
    again = c.post(
        f"{F}vehicles/{vid}/photos/", {"view": "FRONT", "file_id": str(pfile(u).pk)}, format="json"
    )
    assert again.status_code == 201
    assert (
        len(c.get(f"{F}vehicles/{vid}/photos/").json()) == 7
        and len(c.get(f"{F}vehicles/{vid}/").json()["photos"]) == 6
    )
    bad = c.post(
        f"{F}vehicles/{vid}/photos/",
        {"view": "LEFT", "file_id": "00000000-0000-0000-0000-000000000000"},
        format="json",
    )
    assert bad.status_code == 422 and bad.json()["code"] == "PHOTO_FILE_INVALID"
    assert (
        c.post(
            f"{F}vehicles/{vid}/photos/",
            {"view": "TOP", "file_id": str(pfile(u).pk)},
            format="json",
        ).status_code
        == 400
    )
    f = pfile(staff())
    assert files.can_access(staff("page.vehicles"), f) and not files.can_access(
        staff("page.garages"), f
    )


def test_driver_assignment_endpoints(staff, owner):
    u = staff("page.vehicles", "vehicle.manage")
    c = api(u)
    vid = c.post(F + "vehicles/", vbody(owner), format="json").json()["id"]
    a, b, third = make_driver(u), make_driver(u), make_driver(u)
    r = c.post(
        f"{F}vehicles/{vid}/assign-driver/",
        {"driver_person": str(a.pk), "shift": "DAY"},
        format="json",
    )
    assert r.status_code == 200 and [d["shift"] for d in r.json()["drivers"]] == ["DAY"]
    assert r.json()["drivers"][0]["driver_no"].startswith("DSCC-DRV-")
    c.post(
        f"{F}vehicles/{vid}/assign-driver/",
        {"driver_person": str(b.pk), "shift": "NIGHT"},
        format="json",
    )
    clash = c.post(
        f"{F}vehicles/{vid}/assign-driver/",
        {"driver_person": str(third.pk), "shift": "DAY"},
        format="json",
    )
    assert (
        clash.status_code == 422
        and clash.json()["code"] == "ASSIGNMENT_VEHICLE_SHIFT_TAKEN"
        and clash.json()["message_bn"]
    )
    other = c.post(
        F + "vehicles/", vbody(owner, chassis_no="V2", motor_no="M2"), format="json"
    ).json()["id"]
    busy = c.post(
        f"{F}vehicles/{other}/assign-driver/",
        {"driver_person": str(a.pk), "shift": "DAY"},
        format="json",
    )
    assert busy.json()["code"] == "ASSIGNMENT_DRIVER_SHIFT_TAKEN"
    full = c.post(
        f"{F}vehicles/{vid}/assign-driver/",
        {"driver_person": str(third.pk), "shift": "FULL"},
        format="json",
    )
    assert full.json()["code"] == "ASSIGNMENT_FULL_CONFLICT_VEHICLE"
    assignment = c.get(f"{F}vehicles/{vid}/").json()["drivers"][0]["id"]
    no_reason = c.post(
        f"{F}vehicles/{vid}/end-assignment/",
        {"assignment": assignment, "reason": ""},
        format="json",
    )
    assert no_reason.status_code == 422 and no_reason.json()["code"] == "REASON_REQUIRED"
    ended = c.post(
        f"{F}vehicles/{vid}/end-assignment/",
        {"assignment": assignment, "reason": "Left"},
        format="json",
    )
    assert ended.status_code == 200 and [d["shift"] for d in ended.json()["drivers"]] == ["NIGHT"]
    missing = c.post(
        f"{F}vehicles/{vid}/end-assignment/",
        {"assignment": "00000000-0000-0000-0000-000000000000", "reason": "x"},
        format="json",
    )
    assert missing.status_code == 404 and missing.json()["code"] == "ASSIGNMENT_NOT_FOUND"


def test_assign_garage_and_owner_is_garage_owner(staff, owner):
    u = staff("page.vehicles", "vehicle.manage")
    c = api(u)
    ward = make_ward(1, make_zone())
    # audit X1: the vehicle page links only approved garages (X1.2 gate)
    mine = make_garage(ward, owner=owner, status=GarageStatus.APPROVED)
    other = make_garage(ward, status=GarageStatus.APPROVED)
    vid = c.post(F + "vehicles/", vbody(owner), format="json").json()["id"]
    r = c.post(f"{F}vehicles/{vid}/assign-garage/", {"garage": str(mine.pk)}, format="json").json()
    assert (
        r["garage"]["garage_no"] == mine.garage_no and r["garage"]["owner_is_vehicle_owner"] is True
    )
    r = c.post(f"{F}vehicles/{vid}/assign-garage/", {"garage": str(other.pk)}, format="json").json()
    assert (
        r["garage"]["garage_no"] == other.garage_no
        and r["garage"]["owner_is_vehicle_owner"] is False
    )
    bad = c.post(
        f"{F}vehicles/{vid}/assign-garage/",
        {"garage": "00000000-0000-0000-0000-000000000000"},
        format="json",
    )
    assert bad.status_code == 422 and bad.json()["code"] == "GARAGE_NOT_FOUND"


def test_vehicle_scoping_through_the_api(staff, owner):
    z1, z2 = make_zone("Z1", "ক", "KA"), make_zone("Z2", "খ", "KHA")
    boss = staff("page.vehicles", "vehicle.manage")
    cb = api(boss)
    a = cb.post(
        F + "vehicles/",
        vbody(owner, chassis_no="A1", motor_no="MA", op_zone=str(z1.pk)),
        format="json",
    ).json()["id"]
    b = cb.post(
        F + "vehicles/",
        vbody(owner, chassis_no="B1", motor_no="MB", op_zone=str(z2.pk)),
        format="json",
    ).json()["id"]
    clerk = staff(
        "page.vehicles", "vehicle.manage", scope_type=ScopeType.OP_ZONE, scope_ids=[str(z1.pk)]
    )
    cc = api(clerk)
    own_draft = cc.post(
        F + "vehicles/", vbody(owner, chassis_no="C1", motor_no="MC"), format="json"
    ).json()["id"]
    ids = {x["id"] for x in cc.get(F + "vehicles/").json()["results"]}
    assert ids == {a, own_draft}
    assert cc.get(f"{F}vehicles/{b}/").status_code == 404  # other zone
    assert cc.patch(f"{F}vehicles/{b}/", {"body_colour": "x"}, format="json").status_code == 404
    assert cc.get(f"{F}vehicles/{own_draft}/").status_code == 200
    assert len(cb.get(F + "vehicles/").json()["results"]) == 3


def test_list_filters_and_search(staff, owner):
    c = api(staff("page.vehicles", "vehicle.manage"))
    c.post(F + "vehicles/", vbody(owner, chassis_no="AAA1", motor_no="M1"), format="json")
    c.post(
        F + "vehicles/",
        vbody(owner, chassis_no="BBB2", motor_no="M2", passenger_capacity=2),
        format="json",
    )
    assert c.get(F + "vehicles/", {"q": "aaa-1"}).json()["count"] == 1
    assert c.get(F + "vehicles/", {"capacity": "2"}).json()["count"] == 1
    assert c.get(F + "vehicles/", {"status": "DRAFT"}).json()["count"] == 2
    assert c.get(F + "vehicles/", {"status": "REGISTERED"}).json()["count"] == 0
    assert c.get(F + "vehicles/", {"q": owner.name_bn[:3]}).json()["count"] == 2


def test_masters_api_and_permissions(staff):
    reader = staff("page.settings")
    admin = staff("page.settings", "settings.fleet_masters_manage")
    ca = api(admin)
    m = ca.post(
        F + "manufacturers/",
        {
            "name_bn": "নমুনা",
            "name_en": "Sample Co",
            "is_active": True,
            "licence_no": "L-S1",  # W4.1: a licence is required
            "licence_valid_to": str(date.today() + timedelta(days=100)),
        },
        format="json",
    )
    assert m.status_code == 201 and m.json()["name_en"] == "Sample Co"
    assert (
        api(reader)
        .post(F + "manufacturers/", {"name_bn": "ক", "name_en": "X"}, format="json")
        .status_code
        == 403
    )
    assert (
        api(reader).get(F + "manufacturers/").status_code == 200
        and api(staff()).get(F + "manufacturers/").status_code == 403
    )
    patched = ca.patch(
        f"{F}manufacturers/{m.json()['id']}/", {"status": "SUSPENDED"}, format="json"
    )
    assert patched.status_code == 200 and patched.json()["status"] == "SUSPENDED"
    md = ca.post(
        F + "models/",
        {"manufacturer": m.json()["id"], "model_name": "S4", "passenger_capacity": 4},
        format="json",
    )
    assert md.status_code == 201 and md.json()["passenger_capacity"] == 4
    dup = ca.post(
        F + "models/",
        {"manufacturer": m.json()["id"], "model_name": "S4", "passenger_capacity": 2},
        format="json",
    )
    assert dup.status_code == 422 and dup.json()["code"] == "MODEL_EXISTS"
    assert (
        ca.post(
            F + "models/",
            {"manufacturer": m.json()["id"], "model_name": "S3", "passenger_capacity": 3},
            format="json",
        ).status_code
        == 400
    )
    assert len(api(reader).get(F + "models/", {"manufacturer": m.json()["id"]}).json()) == 1
    w = ca.post(
        f"{F}models/{md.json()['id']}/withdraw/", {"reason": "Withdrawn by BUET"}, format="json"
    )
    assert w.status_code == 200 and w.json()["status"] == "WITHDRAWN"
    assert (
        api(reader)
        .post(f"{F}models/{md.json()['id']}/withdraw/", {"reason": "x"}, format="json")
        .status_code
        == 403
    )
    assert len(ca.get(F + "models/", {"status": "APPROVED"}).json()) == 0
    assert AuditLog.objects.filter(entity="fleet.approved_model").count() == 2


# ---------------------------------------------------------------- geo places


def gbody(**kw):
    return {"name_bn": "গ্যারেজ", "name_en": "Garage", "lon": 90.405, "lat": 23.705, **kw}


def test_garage_api_with_ward_detection_status_and_geojson(staff):
    """X7.3: a garage comes only from a licence, so the endpoint no longer creates one — the
    garage is made the way the licence module makes it, and every other rule of this API
    (the ward detection, the read scope, the geojson, the rename, the status) still holds."""
    from apps.geo import place_services

    ward = make_ward(1, make_zone())
    writer = staff("page.garages", "garage.manage")
    reader = staff("page.garages")
    c = api(writer)

    made = c.post(
        G + "garages/", gbody(has_charging=True, uses_solar=True, capacity=10), format="json"
    )
    assert made.status_code == 403 and made.json()["code"] == "GARAGE_CREATION_RETIRED"

    garage = place_services.create_place(
        actor=None,
        kind="garage",
        lon=90.405,
        lat=23.705,
        name_bn="গ্যারেজ",
        name_en="Garage",
        has_charging=True,
        uses_solar=True,
        capacity=10,
        # the garage comes from a licence (ADR-X59 point 1); the endpoint no longer creates one
        by_licence=True,
    )
    d = api(reader).get(f"{G}garages/{garage.pk}/").json()
    assert d["ward"] == str(ward.pk) and d["ward_number"] == 1 and d["garage_no"].startswith("GAR-")
    assert (
        (d["lon"], d["lat"]) == (90.405, 23.705)
        and d["colour_hex"] == "#1F6FD1"
        and d["op_zone_code"] == "Z9"
    )
    assert api(reader).post(G + "garages/", gbody(), format="json").status_code == 403
    assert (
        len(api(reader).get(G + "garages/").json()) == 1
        and api(staff()).get(G + "garages/").status_code == 403
    )
    gj = api(reader).get(G + "garages/geojson/").json()
    assert gj["type"] == "FeatureCollection" and gj["features"][0]["geometry"]["type"] == "Point"
    up = c.patch(f"{G}garages/{d['id']}/", {"name_en": "Renamed", "lon": 90.4051}, format="json")
    assert up.status_code == 200 and up.json()["name_en"] == "Renamed"
    st = c.post(f"{G}garages/{d['id']}/status/", {"status": "CLOSED"}, format="json")
    assert st.status_code == 422 and st.json()["code"] == "REASON_REQUIRED"
    ok = c.post(f"{G}garages/{d['id']}/status/", {"status": "APPROVED"}, format="json")
    assert ok.status_code == 200 and ok.json()["status"] == "APPROVED"
    assert api(reader).get(G + "garages/", {"status": "APPROVED"}).json()[0]["id"] == d["id"]


def test_a_pin_outside_every_ward_is_refused(staff):
    """The ward detection still refuses a pin that lies in no ward — the licence module's
    create path is where the rule bites now."""
    from apps.core.exceptions import BusinessRuleError
    from apps.geo import place_services

    make_ward(1, make_zone())
    c = api(staff("page.garages", "garage.manage"))
    far = c.post(G + "charging-points/", gbody(lon=90.49, lat=23.77), format="json")
    assert far.status_code == 422 and far.json()["code"] == "WARD_NOT_FOUND"

    with pytest.raises(BusinessRuleError) as exc:
        place_services.create_place(
            actor=None,
            kind="garage",
            lon=90.49,
            lat=23.77,
            name_bn="গ্যারেজ",
            name_en="Garage",
            by_licence=True,
        )
    assert exc.value.code == "WARD_NOT_FOUND"


def test_charging_points_and_parking_areas_endpoints(staff):
    make_ward(1, make_zone())
    c = api(staff("page.garages", "garage.manage"))
    cp = c.post(
        G + "charging-points/",
        gbody(name_en="Charge", licence_no="L-1", operator_name="Op"),
        format="json",
    )
    pa = c.post(G + "parking-areas/", gbody(name_en="Park", capacity=40), format="json")
    assert cp.status_code == 201 and pa.status_code == 201 and cp.json()["licence_no"] == "L-1"
    assert (
        c.get(G + "charging-points/geojson/").json()["features"][0]["properties"]["kind"]
        == "CHARGING_POINT"
    )
    assert (
        c.get(G + "parking-areas/geojson/").json()["features"][0]["properties"]["kind"]
        == "PARKING_AREA"
    )
    assert len(c.get(G + "parking-areas/").json()) == 1


def test_garage_scoping_by_zone_and_ward(staff):
    z1, z2 = make_zone("Z1", "ক", "KA"), make_zone("Z2", "খ", "KHA")
    w1, w2 = make_ward(1, z1, 90.40, 23.70), make_ward(2, z2, 90.42, 23.70)
    admin = staff("page.garages", "garage.manage")
    g1, g2 = make_garage(w1), make_garage(w2)
    zone_user = staff("page.garages", scope_type=ScopeType.OP_ZONE, scope_ids=[str(z1.pk)])
    ward_user = staff("page.garages", scope_type=ScopeType.WARD, scope_ids=[str(w2.pk)])
    assert [g["id"] for g in api(zone_user).get(G + "garages/").json()] == [str(g1.pk)]
    assert [g["id"] for g in api(ward_user).get(G + "garages/").json()] == [str(g2.pk)]
    assert api(zone_user).get(f"{G}garages/{g2.pk}/").status_code == 404
    assert len(api(admin).get(G + "garages/").json()) == 2
    assert len(api(zone_user).get(G + "garages/geojson/").json()["features"]) == 1
    assert services  # keep the import used


def test_a_zone_officer_cannot_assign_another_zones_garage(staff, owner):
    z1, z2 = make_zone("Z1", "ক", "KA"), make_zone("Z2", "খ", "KHA")
    mine = make_garage(make_ward(1, z1), status=GarageStatus.APPROVED)
    theirs = make_garage(make_ward(2, z2), status=GarageStatus.APPROVED)
    boss = staff("page.vehicles", "vehicle.manage")
    vid = (
        api(boss)
        .post(F + "vehicles/", vbody(owner, op_zone=str(z1.pk)), format="json")
        .json()["id"]
    )
    officer = staff("page.vehicles", "vehicle.manage")
    UserRole.objects.filter(user=officer).update(
        scope_type=ScopeType.OP_ZONE, scope_ids=[str(z1.pk)]
    )
    url = f"{F}vehicles/{vid}/assign-garage/"
    refused = api(officer).post(url, {"garage": str(theirs.pk)}, format="json")
    assert refused.json()["code"] == "GARAGE_NOT_FOUND", refused.content
    assert api(officer).post(url, {"garage": str(mine.pk)}, format="json").status_code == 200
