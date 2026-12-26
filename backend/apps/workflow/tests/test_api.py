import json

import pytest
from rest_framework.test import APIClient

from apps.core import files, pii
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType
from apps.person.tests.factories import fake_nid
from apps.workflow.models import Application
from apps.workflow.tests import factories as f
from apps.workflow.tests.factories import World, app_file

pytestmark = pytest.mark.django_db
W = "/api/v1/workflow/"

OPERATOR = (
    "page.applications",
    "application.create_counter",
    "application.edit_draft",
    "application.view",
    "page.owners",
    "page.drivers",
    "person.create",
    "vehicle.manage",
    "file.upload",
)


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes, **scope):
        n["i"] += 1
        user = django_user_model.objects.create_user(
            f"w{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(user, *codes, **scope)
        return user

    return make


def post_draft(client, type="NEW", *, buy=False):
    """Create a draft with the basic details; ``buy`` pays the form fee (mock) so Form-1 opens."""
    from apps.iam.models import User
    from apps.workflow import simulation

    res = client.post(W + "drafts/", {"type": type, "basic": f.BASIC}, format="json")
    if buy and res.status_code == 201:
        simulation.buy_form(Application.objects.get(pk=res.json()["id"]), User.objects.first())
    return res


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def world(staff):
    return World(staff())


def fill_via_api(c, world, draft_id, **over):
    data = {
        "owner": f.owner_new(),
        "vehicle": f.vehicle_new(world.model.pk),
        "zone_garage": f.zone_garage(world.zone),
        "drivers": f.drivers_two(),
        "documents": f.documents_full(),
        "declaration": {"signed": True},
    }
    data.update(over)
    out = {}
    for step, payload in data.items():
        r = c.put(f"{W}drafts/{draft_id}/steps/{step}/", payload, format="json")
        assert r.status_code == 200, (step, r.json())
        out[step] = r.json()
    return out


def test_create_draft_and_save_a_step_without_leaking_the_nid(staff, world):
    from django.core.management import call_command

    call_command("seed_fees", verbosity=0)  # with no form fee active the number is issued at once
    c = api(staff(*OPERATOR))
    r = post_draft(c, "NEW")
    # W5.2: no number until the form fee is paid; Form-1 opens once it is
    assert (
        r.status_code == 201 and r.json()["state"] == "DRAFT" and r.json()["application_no"] == ""
    )
    did = r.json()["id"]
    assert c.put(f"{W}drafts/{did}/steps/owner/", f.owner_new(), format="json").status_code == 422
    from apps.iam.models import User
    from apps.workflow import simulation

    simulation.buy_form(Application.objects.get(pk=did), User.objects.first())
    assert c.get(f"{W}drafts/{did}/").json()["application_no"].startswith("APP-")
    nid = fake_nid()
    out = c.put(f"{W}drafts/{did}/steps/owner/", f.owner_new(nid=nid), format="json").json()
    assert out["valid"] is True and out["data"]["summary"]["nid"] == nid  # in full (ADR-X12)
    raw = json.dumps(out)
    assert "nid_encrypted" not in raw and "nid_hash" not in raw and "nid_sealed" not in raw
    stored = Application.objects.get(pk=did).form_data["owner"]
    assert nid not in json.dumps(stored)  # but kept sealed (encrypted) in the database
    again = c.get(f"{W}drafts/{did}/").json()
    assert (
        again["steps"]["owner"]["valid"] is True
        and again["steps"]["vehicle"]["saved"] is False
        and again["valid"] is False
    )
    person = again["form_data"]["owner"]["person"]
    assert person["nid"] == nid and person["nid_last4"] == nid[-4:]  # in full (ADR-X01)
    assert "nid_encrypted" not in json.dumps(again) and "nid_hash" not in json.dumps(again)


def test_invalid_input_is_saved_and_reported_with_bn_en_messages(staff, world):
    c = api(staff(*OPERATOR))
    did = post_draft(c, "NEW", buy=True).json()["id"]
    r = c.put(f"{W}drafts/{did}/steps/declaration/", {"signed": False}, format="json")
    j = r.json()
    assert r.status_code == 200 and j["valid"] is False
    assert (
        j["errors"][0]["code"] == "DECLARATION_REQUIRED"
        and j["errors"][0]["message_bn"]
        and j["errors"][0]["message_en"]
    )
    assert c.put(f"{W}drafts/{did}/steps/nope/", {}, format="json").status_code == 422
    assert post_draft(c, "TRANSFER").status_code == 400


def test_permission_matrix_for_drafts(staff, world):
    op = staff(*OPERATOR)
    did = post_draft(api(op), "NEW", buy=True).json()["id"]
    viewer = staff("page.applications", "application.view")
    nobody = staff()
    only_create = staff("application.create_counter")
    for user, code in ((nobody, 403), (viewer, 403)):
        assert post_draft(api(user), "NEW").status_code == code
        assert api(user).get(W + "drafts/").status_code == code
        assert (
            api(user)
            .put(f"{W}drafts/{did}/steps/declaration/", {"signed": True}, format="json")
            .status_code
            == code
        )
        assert api(user).post(f"{W}drafts/{did}/submit/").status_code == code
    assert post_draft(api(only_create), "NEW").status_code == 201
    assert api(only_create).get(f"{W}drafts/{did}/").status_code == 404  # someone else's draft
    assert APIClient().get(W + "drafts/").status_code in (401, 403)


def test_drafts_are_private_to_their_creator_unless_edit_draft_in_scope(staff, world):
    creator = staff("application.create_counter", "page.applications")
    did = post_draft(api(creator), "NEW", buy=True).json()["id"]
    other = staff("application.create_counter", "page.applications")
    assert api(other).get(f"{W}drafts/{did}/").status_code == 404
    assert [d["id"] for d in api(creator).get(W + "drafts/", {"mine": "true"}).json()] == [did]
    assert api(other).get(W + "drafts/", {"mine": "true"}).json() == []
    # an editor sees another operator's draft only once it has a zone in their scope
    editor = staff(
        "application.create_counter",
        "application.edit_draft",
        "page.applications",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[str(world.zone.pk)],
    )
    assert api(editor).get(f"{W}drafts/{did}/").status_code == 404  # no zone yet: creator only
    api(creator).put(
        f"{W}drafts/{did}/steps/zone_garage/", f.zone_garage(world.zone), format="json"
    )
    assert api(editor).get(f"{W}drafts/{did}/").status_code == 200
    ok = api(editor).put(f"{W}drafts/{did}/steps/declaration/", {"signed": True}, format="json")
    assert ok.status_code == 200 and ok.json()["valid"] is True
    elsewhere = staff(
        "application.create_counter",
        "application.edit_draft",
        "page.applications",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[str(make_zone("Z8", "খ", "KHA").pk)],
    )
    assert api(elsewhere).get(f"{W}drafts/{did}/").status_code == 404


def test_only_who_may_go_on_with_a_form_is_told_so(staff, world):
    c = api(staff(*OPERATOR))
    did = post_draft(c, "NEW", buy=True).json()["id"]
    app = Application.objects.get(pk=did)
    app.op_zone = make_zone("Z7", "চ", "CHA")
    app.save(update_fields=["op_zone"])
    assert c.get(f"{W}applications/{did}/").json()["can_edit"] is True
    reader = api(staff("page.applications"))
    assert reader.get(f"{W}applications/{did}/").json()["can_edit"] is False
    editor = api(staff("page.applications", "application.edit_draft"))
    assert editor.get(f"{W}applications/{did}/").json()["can_edit"] is True


def test_submit_returns_the_application_and_errors_name_the_steps(staff, world):
    c = api(staff(*OPERATOR))
    did = post_draft(c, "NEW", buy=True).json()["id"]
    bad = c.post(f"{W}drafts/{did}/submit/")
    assert (
        bad.status_code == 422
        and bad.json()["code"] == "STEP_INVALID"
        and "owner" in bad.json()["data"]["steps"]
    )
    fill_via_api(c, world, did)
    ok = c.post(f"{W}drafts/{did}/submit/")
    assert ok.status_code == 200, ok.json()
    j = ok.json()
    assert (
        j["state"] == "UNDER_DSCC_VERIFICATION"  # no policy is seeded in this module
        and j["sla_due_on"]
        and j["op_zone_code"] == "Z9"
        and j["chassis_no"]
    )
    assert (
        "nid_encrypted" not in json.dumps(j) and len(j["documents"]) == 6 and j["can_edit"] is False
    )
    assert api(staff(*OPERATOR)).get(f"{W}drafts/{did}/").status_code == 404  # no longer a draft
    again = c.post(f"{W}drafts/{did}/submit/")
    assert again.status_code in (404, 422)


def test_withdraw_a_draft(staff, world):
    c = api(staff(*OPERATOR))
    did = post_draft(c, "REGULARISE", buy=True).json()["id"]
    assert c.post(f"{W}drafts/{did}/withdraw/", {"reason": ""}, format="json").status_code == 422
    r = c.post(f"{W}drafts/{did}/withdraw/", {"reason": "Applicant left"}, format="json")
    assert r.status_code == 200 and r.json()["state"] == "WITHDRAWN"
    assert c.get(W + "drafts/", {"mine": "true"}).json() == []


def test_visibility_of_submitted_applications(staff, world):
    op = staff(
        *OPERATOR, scope_type=ScopeType.OFFICE, scope_ids=["00000000-0000-0000-0000-000000000001"]
    )
    c = api(op)
    did = post_draft(c, "NEW", buy=True).json()["id"]
    fill_via_api(c, world, did)
    aid = c.post(f"{W}drafts/{did}/submit/").json()["id"]
    approver = staff(
        "page.applications",
        "application.view",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[str(world.zone.pk)],
    )
    other_zone = staff(
        "page.applications",
        "application.view",
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[str(make_zone("Z8", "খ", "KHA").pk)],
    )
    boss = staff("page.applications", "application.view")
    assert api(op).get(f"{W}applications/{aid}/").status_code == 200  # the creator always sees it
    assert api(approver).get(f"{W}applications/{aid}/").status_code == 200
    assert api(other_zone).get(f"{W}applications/{aid}/").status_code == 404
    assert api(boss).get(f"{W}applications/{aid}/").status_code == 200
    assert [a["id"] for a in api(other_zone).get(W + "applications/").json()["results"]] == []
    assert [a["id"] for a in api(approver).get(W + "applications/").json()["results"]] == [aid]
    # the approver can read but not edit or submit
    assert (
        api(approver)
        .put(f"{W}drafts/{aid}/steps/declaration/", {"signed": True}, format="json")
        .status_code
        == 403
    )
    assert api(approver).post(f"{W}drafts/{aid}/submit/").status_code == 403
    assert post_draft(api(approver), "NEW").status_code == 403


def test_a_draft_shows_mobile_numbers_in_full_to_every_editor(staff, world):
    creator = api(staff(*OPERATOR))
    did = post_draft(creator, "NEW", buy=True).json()["id"]
    creator.put(f"{W}drafts/{did}/steps/zone_garage/", f.zone_garage(world.zone), format="json")
    creator.put(f"{W}drafts/{did}/steps/owner/", f.owner_new(mobile="01712344521"), format="json")
    scope = {"scope_type": ScopeType.OP_ZONE, "scope_ids": [str(world.zone.pk)]}
    other = staff("application.edit_draft", "application.create_counter", **scope)

    def mobile(u):
        return api(u).get(f"{W}drafts/{did}/").json()["form_data"]["owner"]["person"]["mobile"]

    assert mobile(other) == "01712344521"  # no field permission any more (ADR-X01)
    assert (
        creator.get(f"{W}drafts/{did}/").json()["form_data"]["owner"]["person"]["mobile"]
        == "01712344521"
    )


def test_list_filters_and_search(staff, world):
    c = api(staff(*OPERATOR))
    ids = []
    for chassis in ("SEARCH-AAA", "OTHER-BBB"):
        did = post_draft(c, "NEW", buy=True).json()["id"]
        fill_via_api(c, world, did, vehicle=f.vehicle_new(world.model.pk, chassis_no=chassis))
        ids.append(c.post(f"{W}drafts/{did}/submit/").json()["id"])
    draft = post_draft(c, "NEW", buy=True).json()["id"]
    boss = api(staff("page.applications", "application.view"))
    get = lambda **p: boss.get(W + "applications/", p).json()["count"]  # noqa: E731
    assert get() == 2  # a bought form with no zone yet is its creator's alone (W5 audit)
    assert (
        get(q="search-aaa") == 1
        and get(q="OTHER") == 1
        and get(q="APP-") == 2
        and get(q="রহিম") == 2
    )
    assert (
        get(state=Application.objects.get(pk=ids[0]).state) == 2  # both submitted ones
        and get(state="REJECTED") == 0
        and get(type="REGULARISE") == 0
    )
    assert (
        get(zone=str(world.zone.pk)) == 2
        and get(flags="MISSING_FITNESS") == 2
        and get(flags="QUOTA_FULL") == 0
    )
    assert get(date_from="2999-01-01") == 0 and get(date_to="2999-01-01") == 2
    assert draft and boss.get(f"{W}applications/{draft}/").status_code == 404


def test_timeline_endpoint(staff, world):
    c = api(staff(*OPERATOR))
    did = post_draft(c, "NEW", buy=True).json()["id"]
    fill_via_api(c, world, did)
    aid = c.post(f"{W}drafts/{did}/submit/").json()["id"]
    events = c.get(f"{W}applications/{aid}/timeline/").json()
    assert [e["event"] for e in events] == ["CREATED", "FORM_BOUGHT", "SUBMITTED"]
    assert events[2]["data"]["sla_due_on"] and events[0]["actor_name"]


def test_wizard_lookups_work_for_an_operator_without_vehicle_or_garage_pages(staff, world):
    op = staff(*OPERATOR)
    c = api(op)
    assert (
        api(op).get("/api/v1/fleet/vehicles/").status_code == 403
        and api(op).get("/api/v1/geo/garages/").status_code == 403
    )
    zones = c.get(W + "wizard/zones/").json()
    assert (
        zones[0]["code"] == "Z9"
        and zones[0]["colour_hex"] == "#1F6FD1"
        and zones[0]["used"] == 0
        and zones[0]["quota"] is None
    )
    garages = c.get(W + "wizard/garages/").json()
    assert (
        garages[0]["garage_no"].startswith("GAR-")
        and garages[0]["lon"]
        and garages[0]["ward_number"] == 1
    )
    models = c.get(W + "wizard/models/").json()
    assert models[0]["model_name"] == "S4" and models[0]["passenger_capacity"] == 4
    assert c.get(W + "wizard/wards/").json()["features"][0]["properties"]["number"] == 1
    from datetime import date

    from apps.fleet import services as fs
    from apps.person.tests.factories import make_person

    owner = make_person(op, date_of_birth=date(1980, 1, 1))
    fs.create_vehicle(
        actor=op,
        owner_person_id=owner.pk,
        chassis_no="WIZ-123",
        motor_no="WIZ-M1",
        passenger_capacity=4,
    )
    found = c.get(W + "wizard/vehicles/", {"chassis_no": "wiz 12"}).json()
    assert found[0]["chassis_no"] == "WIZ123" and found[0]["owner_nid"] == pii.plain_nid(owner)
    assert c.get(W + "wizard/vehicles/", {"chassis_no": "ab"}).json() == []
    lean = api(staff("application.create_counter"))  # no owner or driver page: no owner NID
    assert lean.get(W + "wizard/vehicles/", {"chassis_no": "wiz 12"}).json()[0]["owner_nid"] == ""
    for path in ("zones", "garages", "models", "wards", "vehicles"):
        assert api(staff("page.applications")).get(f"{W}wizard/{path}/").status_code == 403
    world.garage.status = "CLOSED"
    world.garage.save()
    assert c.get(W + "wizard/garages/").json() == []


def test_zone_usage_counts_open_applications(staff, world):
    c = api(staff(*OPERATOR))
    did = post_draft(c, "NEW", buy=True).json()["id"]
    fill_via_api(c, world, did)
    c.post(f"{W}drafts/{did}/submit/")
    assert c.get(W + "wizard/zones/").json()[0]["used"] == 1


def test_application_documents_are_downloadable_by_applications_viewers(staff):
    doc = app_file()
    assert files.can_access(staff("page.applications"), doc)
    assert not files.can_access(staff("page.owners"), doc)
