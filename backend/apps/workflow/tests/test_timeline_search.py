from datetime import datetime

import pytest
from rest_framework.test import APIClient

from apps.core import timeline
from apps.fleet import services as fleet_services
from apps.fleet.tests.factories import make_driver, make_zone
from apps.iam.enums import ScopeType
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow.tests.factories import World

pytestmark = pytest.mark.django_db
SEARCH = "/api/v1/search/"
READ = ("page.owners", "page.drivers", "page.vehicles", "page.applications")


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes, **scope):
        n["i"] += 1
        u = django_user_model.objects.create_user(
            f"t{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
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
def setup(staff):
    admin = staff()
    world = World(admin)
    nid = fake_nid()
    owner = make_person(admin, name_bn="করিম মিয়া", name_en="KARIM MIA", nid=nid, as_owner=True)
    vehicle = fleet_services.create_vehicle(
        actor=admin,
        owner_person_id=owner.pk,
        chassis_no="SRCH-CHASSIS-77",
        motor_no="SRCH-MOTOR-77",
        model_id=world.model.pk,
        op_zone_id=world.zone.pk,
    )
    fleet_services.assign_garage(actor=admin, vehicle=vehicle, garage_id=world.garage.pk)
    driver = make_driver(admin, name_bn="সালাম", name_en="SALAM DRIVER")
    fleet_services.assign_driver(
        actor=admin, vehicle=vehicle, driver_person_id=driver.pk, shift="DAY"
    )
    return {
        "dscc_admin": admin,
        "world": world,
        "owner": owner,
        "vehicle": vehicle,
        "driver": driver,
        "nid": nid,
    }


# ------------------------------------------------------------------ timeline


def test_vehicle_timeline_merges_ownership_garage_and_driver_events_newest_first(staff, setup):
    user = staff("page.vehicles")
    out = timeline.build("vehicle", setup["vehicle"].pk, user=user)
    kinds = [i["kind"] for i in out["items"]]
    assert {"vehicle", "owner", "garage", "driver"} <= set(kinds)
    times = [i["at"] for i in out["items"]]
    assert times == sorted(times, reverse=True)
    first = out["items"][0]
    assert (
        first["title_bn"]
        and first["title_en"]
        and first["link"] == f"/vehicles/{setup['vehicle'].pk}"
    )
    assert first["actor"] is not None and set(first["actor"]) == {"id", "name_bn", "name_en"}


def test_timeline_pages_by_cursor_without_gaps_or_repeats(staff, setup):
    user = staff("page.vehicles")
    everything = timeline.build("vehicle", setup["vehicle"].pk, user=user, limit=50)["items"]
    assert len(everything) >= 4
    seen, before = [], None
    while True:
        page = timeline.build("vehicle", setup["vehicle"].pk, user=user, limit=2, before=before)
        seen += page["items"]
        if page["next_before"] is None:
            break
        before = datetime.fromisoformat(page["next_before"])
    assert [(i["at"], i["title_en"]) for i in seen] == [
        (i["at"], i["title_en"]) for i in everything
    ]


def test_timeline_hides_a_vehicle_outside_the_callers_zone(staff, setup):
    other = make_zone("Z1", "ক", "KA")
    user = staff("page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[str(other.pk)])
    assert timeline.build("vehicle", setup["vehicle"].pk, user=user)["items"] == []
    inside = staff(
        "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[str(setup["world"].zone.pk)]
    )
    assert timeline.build("vehicle", setup["vehicle"].pk, user=inside)["items"]


def test_person_timeline_shows_their_vehicles_only_inside_scope_and_never_the_nid(staff, setup):
    all_scope = staff("page.vehicles", "page.owners")
    items = timeline.build("person", setup["owner"].pk, user=all_scope)["items"]
    assert {"person", "owner"} <= {i["kind"] for i in items}
    blob = repr(items)
    assert setup["nid"] not in blob
    other = make_zone("Z1", "ক", "KA")
    narrow = staff(
        "page.vehicles", "page.owners", scope_type=ScopeType.OP_ZONE, scope_ids=[str(other.pk)]
    )
    narrow_items = timeline.build("person", setup["owner"].pk, user=narrow)["items"]
    assert len(narrow_items) < len(items)  # the ownership row of the vehicle in Z9 is gone


def test_unknown_subject_types_and_limits_are_safe(staff, setup):
    user = staff("page.vehicles")
    assert timeline.build("nothing", "x", user=user) == {"items": [], "next_before": None}
    assert len(timeline.build("vehicle", setup["vehicle"].pk, user=user, limit=0)["items"]) == 1
    assert timeline.subject_types() == ["application", "person", "vehicle"]


# ------------------------------------------------------------------ search


def test_search_groups_persons_vehicles_and_applications(staff, setup):
    c = api(staff(*READ))
    app = setup["world"].fill(setup["world"].draft())
    r = c.get(SEARCH, {"q": "SRCH-CHASSIS"})
    assert r.status_code == 200
    body = r.json()
    assert [v["chassis_no"] for v in body["vehicles"]] == [setup["vehicle"].chassis_no]
    assert body["vehicles"][0]["link"] == f"/vehicles/{setup['vehicle'].pk}"
    by_name = c.get(SEARCH, {"q": "করিম"}).json()
    assert by_name["persons"][0]["name_en"] == "KARIM MIA"
    assert by_name["persons"][0]["nid_masked"].endswith(setup["nid"][-4:])
    assert setup["nid"] not in repr(by_name)
    by_app = c.get(SEARCH, {"q": app.application_no}).json()
    assert [a["application_no"] for a in by_app["applications"]] == [app.application_no]
    by_driver_no = c.get(SEARCH, {"q": setup["driver"].driver_profile.driver_no}).json()
    assert by_driver_no["persons"][0]["driver_no"] == setup["driver"].driver_profile.driver_no


def test_search_needs_three_characters_and_limits_each_group_to_five(staff, setup):
    c = api(staff(*READ))
    short = c.get(SEARCH, {"q": "ab"})
    assert short.status_code == 422 and short.json()["code"] == "SEARCH_TOO_SHORT"
    for i in range(7):
        make_person(setup["dscc_admin"], name_bn=f"বহুনাম{i}", name_en=f"MANYNAME {i}")
    assert len(c.get(SEARCH, {"q": "MANYNAME"}).json()["persons"]) == 5


def test_a_full_nid_is_refused_in_the_url_and_found_by_post_by_hash(staff, setup):
    c = api(staff(*READ))
    r = c.get(SEARCH, {"q": setup["nid"]})
    assert r.status_code == 422 and r.json()["code"] == "SEARCH_NID_USE_POST"
    assert setup["nid"] not in r.content.decode()
    ok = c.post(SEARCH, {"q": setup["nid"]}, format="json")
    assert ok.status_code == 200
    hit = ok.json()["persons"]
    assert [p["name_en"] for p in hit] == ["KARIM MIA"] and ok.json()["vehicles"] == []
    assert setup["nid"] not in ok.content.decode()
    miss = c.post(SEARCH, {"q": fake_nid()}, format="json").json()
    assert miss["persons"] == []
    text = c.post(SEARCH, {"q": "KARIM"}, format="json").json()
    assert text["persons"][0]["name_en"] == "KARIM MIA"


def test_search_respects_scope_and_page_permissions(staff, setup):
    other = make_zone("Z1", "ক", "KA")
    outsider = api(staff(*READ, scope_type=ScopeType.OP_ZONE, scope_ids=[str(other.pk)]))
    assert outsider.get(SEARCH, {"q": "SRCH-CHASSIS"}).json()["vehicles"] == []
    vehicles_only = api(staff("page.vehicles"))
    body = vehicles_only.get(SEARCH, {"q": "KARIM"}).json()
    assert (
        body["persons"] == [] and body["applications"] == []
    )  # no owners/drivers/applications page
    assert vehicles_only.post(SEARCH, {"q": setup["nid"]}, format="json").status_code == 403
    assert api(staff()).get(SEARCH, {"q": "KARIM"}).status_code == 403
    anon = APIClient().get(SEARCH, {"q": "KARIM"})
    assert anon.status_code in (401, 403)
