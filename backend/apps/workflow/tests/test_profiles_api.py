from datetime import date

import pytest
from rest_framework.test import APIClient

from apps.core import pii, rules
from apps.fleet import services as fleet_services
from apps.fleet.tests.factories import make_driver, make_garage, make_ward, make_zone
from apps.iam.enums import ScopeType
from apps.person import services as person_services
from apps.person.models import Person
from apps.person.tests.factories import make_person
from apps.workflow.tests.factories import World

pytestmark = pytest.mark.django_db
READ = ("page.owners", "page.drivers", "page.vehicles", "page.applications", "page.garages")

VEHICLE_KEYS = {
    "vehicle",
    "chassis",
    "registration",
    "fitness",
    "dues",
    "owner",
    "garage",
    "drivers",
    "photos",
    "applications",
    "documents",
    "eligibility",
    "violation_count",  # W10.2: violation history on the vehicle profile
    "accident_count",
}
OWNER_KEYS = {
    "person",
    "over_limit_flag",
    "nid_meter",
    "vehicles",
    "hidden_vehicle_count",
    "garages",
    "drivers",
    "renewals",  # W8.2: the owner's REN- numbers (numbers, dates and state; no money, no PII)
    "is_driver",
    "applications",
    "documents",
    "totals",
}
DRIVER_KEYS = {
    "licence_applications",
    "person",
    "driver_no",
    "driver_profile_id",  # X4.1: "File case" on the driver's page names the driver profile
    "blood_group",
    "driving_licence",  # X6.3: the DSCC driving licence of the driver
    "training_status",
    "trainings",
    "card",
    "vehicles",
    "hidden_vehicle_count",
    "is_owner",
    "applications",
    "documents",
}


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes, **scope):
        n["i"] += 1
        u = django_user_model.objects.create_user(
            f"p{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(u, *codes, **scope)
        return u

    return make


def api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def city(staff):
    """One owner with two vehicles in two zones; the first has a garage the owner owns and a
    driver who is also the owner of the second vehicle."""
    admin = staff()
    w = World(admin)
    zone_b = make_zone("Z1", "ক", "KA")
    make_ward(2, zone_b, 90.50, 23.80)
    owner = make_person(
        admin, name_bn="করিম মিয়া", name_en="KARIM MIA", as_owner=True, mobile="01712344521"
    )
    garage = make_garage(w.ward, owner=owner)
    v1 = fleet_services.create_vehicle(
        actor=admin,
        owner_person_id=owner.pk,
        chassis_no="CH1",
        motor_no="MT1",
        model_id=w.model.pk,
        op_zone_id=w.zone.pk,
    )
    v2 = fleet_services.create_vehicle(
        actor=admin,
        owner_person_id=owner.pk,
        chassis_no="CH2",
        motor_no="MT2",
        model_id=w.model.pk,
        op_zone_id=zone_b.pk,
    )
    fleet_services.assign_garage(actor=admin, vehicle=v1, garage_id=garage.pk)
    other = make_garage(w.ward, owner=make_person(admin))
    driver = make_driver(admin, name_bn="সালাম", name_en="SALAM", mobile="01811111111")
    fleet_services.assign_driver(actor=admin, vehicle=v1, driver_person_id=driver.pk, shift="DAY")
    fleet_services.assign_driver(actor=admin, vehicle=v2, driver_person_id=driver.pk, shift="NIGHT")
    # the owner also drives his own first vehicle at night
    od = make_driver(admin, name_bn="মালিকচালক", name_en="OWNER DRIVER", as_owner=True)
    v3 = fleet_services.create_vehicle(
        actor=admin,
        owner_person_id=od.pk,
        chassis_no="CH3",
        motor_no="MT3",
        model_id=w.model.pk,
        op_zone_id=w.zone.pk,
    )
    fleet_services.assign_driver(actor=admin, vehicle=v3, driver_person_id=od.pk, shift="DAY")
    return {
        "dscc_admin": admin,
        "w": w,
        "zone_b": zone_b,
        "owner": owner,
        "garage": garage,
        "other_garage": other,
        "v1": v1,
        "v2": v2,
        "v3": v3,
        "driver": driver,
        "od": od,
    }


def get(user, url, **params):
    return api(user).get(url, params)


def test_vehicle_profile_has_the_frozen_keys_and_empty_later_phase_parts(staff, city):
    r = get(staff(*READ), f"/api/v1/fleet/vehicles/{city['v1'].pk}/profile/")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == VEHICLE_KEYS
    assert body["registration"] is None and body["fitness"] is None and body["dues"] is None
    assert body["eligibility"] == {"status": "NOT_REGISTERED", "reasons": []}
    assert body["vehicle"]["chassis_no"] == "CH1" and body["vehicle"]["op_zone"]["code"] == "Z9"
    assert set(body["owner"]) >= {
        "person_id",
        "name_bn",
        "nid",
        "mobile",
        "occupation",
        "present_address",
        "vehicle_count",
        "owner_no",
    }
    assert body["owner"]["vehicle_count"] == 2
    assert set(body["drivers"][0]) >= {
        "shift",
        "driver_no",
        "nid",
        "age",
        "marital_status",
        "dependants_count",
        "education",
        "present_address",
        "driver_is_owner",
    }
    assert set(body["garage"]) >= {
        "owner_is_vehicle_owner",
        "location",
        "ward_number",
        "has_charging",
    }


def test_garage_owner_and_driver_flags(staff, city):
    u = staff(*READ)
    one = get(u, f"/api/v1/fleet/vehicles/{city['v1'].pk}/profile/").json()
    assert one["garage"]["owner_is_vehicle_owner"] is True
    assert one["drivers"][0]["driver_is_owner"] is False
    fleet_services.end_assignment  # noqa: B018  (the helper exists; ownership flags below)
    three = get(u, f"/api/v1/fleet/vehicles/{city['v3'].pk}/profile/").json()
    assert three["drivers"][0]["driver_is_owner"] is True
    assert three["garage"] is None  # no garage yet: null, not an error


def test_the_profile_shows_the_nid_mobile_and_address_in_full(staff, city):
    """ADR-X01: any reader of the profile sees them in full; no field permission is needed."""
    plain = staff(*READ)
    r = get(plain, f"/api/v1/fleet/vehicles/{city['v1'].pk}/profile/")
    owner = r.json()["owner"]
    person = Person.objects.get(pk=owner["person_id"])
    assert owner["mobile"] == "01712344521" and owner["nid"] == pii.plain_nid(person)
    assert owner["present_address"] == person.present_address and "•" not in r.content.decode()
    assert "nid_encrypted" not in r.content.decode()


def test_a_vehicle_outside_the_callers_zone_is_a_404_and_a_bad_id_too(staff, city):
    outsider = staff(*READ, scope_type=ScopeType.OP_ZONE, scope_ids=[str(city["zone_b"].pk)])
    assert get(outsider, f"/api/v1/fleet/vehicles/{city['v1'].pk}/profile/").status_code == 404
    assert get(outsider, f"/api/v1/fleet/vehicles/{city['v2'].pk}/profile/").status_code == 200
    assert get(staff(*READ), "/api/v1/fleet/vehicles/not-a-uuid/profile/").status_code == 404
    assert get(staff(), f"/api/v1/fleet/vehicles/{city['v1'].pk}/profile/").status_code == 403


def test_the_vehicle_profile_lists_applications_through_the_registered_provider(staff, city):
    from apps.workflow import services

    w = city["w"]
    app = services.submit_application(actor=city["dscc_admin"], application=w.fill(w.draft()))
    app.refresh_from_db()
    assert app.vehicle_id  # the submit created the vehicle the application is about
    body = get(staff(*READ), f"/api/v1/fleet/vehicles/{app.vehicle_id}/profile/").json()
    assert [a["application_no"] for a in body["applications"]] == [app.application_no]
    assert body["applications"][0]["link"] == f"/applications/{app.pk}"
    other = get(staff(*READ), f"/api/v1/fleet/vehicles/{city['v1'].pk}/profile/").json()
    assert other["applications"] == []


def test_owner_summary_counts_only_what_the_caller_may_see(staff, city):
    z9 = staff(*READ, scope_type=ScopeType.OP_ZONE, scope_ids=[str(city["w"].zone.pk)])
    r = get(z9, f"/api/v1/person/owners/{city['owner'].pk}/summary/")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == OWNER_KEYS and body["totals"] == {
        "dues": {"open_invoices": 0, "arrears": "0.00", "overdue": "0.00"}
    }
    assert [v["chassis_no"] for v in body["vehicles"]] == ["CH1"]
    assert body["hidden_vehicle_count"] == 1  # "+1 in other zones": counted, never listed
    assert "CH2" not in r.content.decode()
    assert [g["garage_no"] for g in body["garages"]] == [city["garage"].garage_no]
    assert [d["name_en"] for d in body["drivers"]] == ["SALAM"]
    everything = get(staff(*READ), f"/api/v1/person/owners/{city['owner'].pk}/summary/").json()
    assert len(everything["vehicles"]) == 2 and everything["hidden_vehicle_count"] == 0


def test_nid_meter_levels(staff, city):
    """Counts what the registered rule counts (declared elsewhere + open applications); vehicles
    recorded directly count as registrations only from P3.4."""
    limit = rules.nid_limit(date.today()).limit
    owner = city["owner"]
    url = f"/api/v1/person/owners/{owner.pk}/summary/"
    u = staff(*READ)
    first = get(u, url).json()["nid_meter"]
    assert first == {"count": 0, "limit": limit, "mode": first["mode"], "level": "OK"}
    profile = owner.owner_profile
    profile.declared_regs_other_cc = limit - 1
    profile.save()
    assert get(u, url).json()["nid_meter"]["level"] == "OK"  # one below the limit: neutral
    profile.declared_regs_other_cc = limit
    profile.save()
    at = get(u, url).json()["nid_meter"]
    assert at["level"] == "AT_LIMIT" and at["count"] == limit
    profile.declared_regs_other_cc = limit + 1
    profile.save()
    over = get(u, url).json()["nid_meter"]
    assert over["level"] == "OVER" and over["count"] == limit + 1


def test_owner_and_driver_summaries_check_page_permissions_and_profile_kind(staff, city):
    owners_only = staff("page.owners")
    assert get(owners_only, f"/api/v1/person/owners/{city['owner'].pk}/summary/").status_code == 200
    assert (
        get(owners_only, f"/api/v1/person/drivers/{city['driver'].pk}/summary/").status_code == 403
    )
    assert (
        get(staff(*READ), f"/api/v1/person/drivers/{city['owner'].pk}/summary/").status_code == 404
    )
    assert (
        get(staff(*READ), f"/api/v1/person/owners/{city['driver'].pk}/summary/").status_code == 404
    )
    assert get(staff(*READ), "/api/v1/person/owners/zzz/summary/").status_code == 404


def test_driver_summary_has_card_history_scoped_vehicles_and_owner_link(staff, city):
    admin = city["dscc_admin"]
    person_services.issue_driver_card.__name__  # noqa: B018
    z9 = staff(*READ, scope_type=ScopeType.OP_ZONE, scope_ids=[str(city["w"].zone.pk)])
    r = get(z9, f"/api/v1/person/drivers/{city['driver'].pk}/summary/")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == DRIVER_KEYS
    assert [v["chassis_no"] for v in body["vehicles"]] == ["CH1"] and body[
        "hidden_vehicle_count"
    ] == 1
    assert body["vehicles"][0]["shift"] == "DAY" and body["vehicles"][0]["driver_is_owner"] is False
    assert body["card"]["status"] == "NOT_ISSUED" and body["card"]["history"] == []
    od = get(z9, f"/api/v1/person/drivers/{city['od'].pk}/summary/").json()
    assert od["is_owner"] is True and od["vehicles"][0]["driver_is_owner"] is True
    assert "licence" not in od  # ADR-X90: no outside licence on the profile
    assert admin  # the admin issued the data above


def test_person_and_vehicle_timelines_over_http(staff, city):
    u = staff(*READ)
    r = get(u, f"/api/v1/fleet/vehicles/{city['v1'].pk}/timeline/", limit=2)
    assert r.status_code == 200 and len(r.json()["items"]) == 2 and r.json()["next_before"]
    nxt = get(
        u,
        f"/api/v1/fleet/vehicles/{city['v1'].pk}/timeline/",
        limit=50,
        before=r.json()["next_before"],
    )
    assert nxt.status_code == 200 and nxt.json()["next_before"] is None
    bad = get(u, f"/api/v1/fleet/vehicles/{city['v1'].pk}/timeline/", before="yesterday")
    assert bad.status_code == 422 and bad.json()["code"] == "TIMELINE_CURSOR_INVALID"
    person = get(u, f"/api/v1/person/persons/{city['owner'].pk}/timeline/")
    assert person.status_code == 200 and person.json()["items"]
    assert get(u, "/api/v1/person/persons/zzz/timeline/").status_code == 404
    assert (
        get(
            staff("page.vehicles"), f"/api/v1/person/persons/{city['owner'].pk}/timeline/"
        ).status_code
        == 403
    )
