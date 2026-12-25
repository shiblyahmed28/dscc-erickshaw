"""M4.1: ``/citizen/my-applications/{id}/form/`` — the app's registration form says where the draft
stands, and agrees with the steps the web saves."""

import json

import pytest
from django.core.cache import cache

from apps.workflow.models import Application
from apps.workflow.tests import factories as f

from .conftest import api
from .test_application import C, citizen, documents, fill, start  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def form(c, app_id):
    r = c.get(f"{C}my-applications/{app_id}/form/")
    assert r.status_code == 200, r.content
    return r.json()


def put(c, app_id, step, body):
    r = c.put(f"{C}applications/{app_id}/steps/{step}/", body, format="json")
    assert r.status_code == 200, r.content
    return r.json()


def test_a_draft_names_its_bill_and_a_bought_form_its_first_step(citizen):  # noqa: F811
    c = api(citizen)
    app_id, _ = start(citizen, buy=False)
    body = form(c, app_id)
    assert body["bill_id"] and body["application_no"] == "" and body["can_submit"] is False
    assert c.post(f"{C}applications/{app_id}/mock-pay-form-fee/").status_code == 200
    body = form(c, app_id)
    assert body["bill_id"] is None and body["application_no"].startswith("APP-")
    assert body["step"] == "vehicle" and body["owner_errors"] == []
    assert [s["code"] for s in body["steps"]] == [
        "vehicle", "zone_garage", "drivers", "documents", "declaration",
    ]  # fmt: skip
    # a step never opened is empty, not wrong
    assert all(not s["done"] and s["errors"] == [] for s in body["steps"])
    assert body["vehicle"] is None and body["garage"] is None and body["drivers"] == []


def test_the_form_resumes_at_the_first_step_still_to_do(citizen, world):  # noqa: F811
    c = api(citizen)
    app_id, _ = start(citizen)
    put(c, app_id, "vehicle", f.vehicle_new(world.model.pk, claim_user=citizen))
    body = form(c, app_id)
    assert body["step"] == "zone_garage"
    vehicle = body["vehicle"]
    assert vehicle["chassis_no"] and vehicle["typed"] is False and vehicle["model"]
    assert "motor" not in json.dumps({k: v for k, v in vehicle.items() if k != "body"})
    # the battery is added to what was saved
    again = put(
        c, app_id, "vehicle",
        {**vehicle["body"], "applicant_battery": {"serial_no": "BAT-1", "capacity_ah": "120"}},
    )  # fmt: skip
    assert again["errors"] == []
    assert form(c, app_id)["vehicle"]["battery_serial"] == "BAT-1"
    put(c, app_id, "zone_garage", f.zone_garage(world.zone))
    body = form(c, app_id)
    assert body["step"] == "drivers" and body["garage"]["name_bn"]
    assert body["zone_id"] == str(world.zone.pk) and body["zone_name_bn"]
    put(c, app_id, "drivers", {"drivers": []})  # a driver is optional
    assert form(c, app_id)["step"] == "documents"


def test_the_papers_say_what_is_wanted_and_what_was_sent(citizen, world):  # noqa: F811
    c = api(citizen)
    app_id, _ = start(citizen, "REGULARISE")
    papers = {d["key"]: d for d in form(c, app_id)["documents"]}
    assert set(papers) == {
        "nid_copy", "photo", "signature", "vehicle_proof",
        "fitness_cert", "buet_clearance", "insurance",
    }  # fmt: skip
    assert papers["photo"]["count"] == 2 and papers["photo"]["required"] is True
    assert papers["insurance"]["required"] is False
    sent = documents(citizen, with_nid=False, regularise=True)
    put(c, app_id, "documents", sent)
    body = form(c, app_id)
    papers = {d["key"]: d for d in body["documents"]}
    assert len(papers["photo"]["file_ids"]) == 2 and papers["nid_copy"]["file_ids"] == []
    step = next(s for s in body["steps"] if s["code"] == "documents")
    assert step["done"] is False
    assert [e["field"] for e in step["errors"]] == ["items.nid_copy"]


def test_a_complete_form_can_be_submitted_and_is_then_gone(citizen, world):  # noqa: F811
    c = api(citizen)
    app_id, _ = start(citizen)
    fill(c, app_id, world, citizen)
    body = form(c, app_id)
    assert body["can_submit"] is True and body["step"] == "declaration"
    assert body["can_submit"] == c.get(f"{C}applications/{app_id}/").json()["valid"]
    assert c.post(f"{C}applications/{app_id}/submit/").status_code == 200
    assert c.get(f"{C}my-applications/{app_id}/form/").status_code == 404


def test_another_citizens_form_is_not_found(citizen, make_citizen):  # noqa: F811
    app_id, _ = start(citizen)
    other = api(make_citizen())
    assert other.get(f"{C}my-applications/{app_id}/form/").status_code == 404
    assert Application.objects.filter(pk=app_id).exists()
