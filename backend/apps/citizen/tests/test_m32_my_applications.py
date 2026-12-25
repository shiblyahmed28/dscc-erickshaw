# ruff: noqa: F811  (the fixtures are imported from test_clarification)
"""M3.2: ``/citizen/my-applications/`` — the app's list, page and booking card agree with the web's
tracker, and say what the citizen may do now."""

import json
from datetime import time, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.citizen import my_applications
from apps.police.models import InspectionSlot, PoliceDivision, PoliceDivisionWard
from apps.workflow import approvals, simulation
from apps.workflow.enums import ApplicationState
from apps.workflow.models import Application

from .conftest import api
from .test_application import C
from .test_clarification import (  # noqa: F401  (fixtures)
    admin_officer,
    chain,
    online,
    reviewer,
    submitted_online,
)

pytestmark = pytest.mark.django_db
MY = f"{C}my-applications/"


def test_the_list_and_the_page_say_what_the_web_says(make_citizen, world):
    citizen, app_id = submitted_online(make_citizen, world)
    c = api(citizen)
    tracker = c.get(f"{C}applications/{app_id}/tracker/").json()
    (row,) = c.get(MY).json()
    assert row["id"] == app_id and row["target"] == f"/applications/{app_id}"
    assert (row["status_bn"], row["status_en"]) == (
        tracker["label"]["bn"], tracker["label"]["en"],
    )  # fmt: skip
    assert (row["service_bn"], row["colour"], row["finished"]) == ("নতুন নিবন্ধন", "amber", False)
    assert row["next_step"] == tracker["next_step"]
    body = c.get(f"{MY}{app_id}/").json()
    assert {k: body[k] for k in row} == row
    assert [(s["name_bn"], s["progress"]) for s in body["steps"]] == [
        (s["name_bn"], s["progress"]) for s in tracker["steps"] if s["progress"] != "SKIPPED"
    ]
    assert body["waiting_for_bn"] == "আপনি" and body["waiting_since"]
    assert body["events"][0]["title_bn"] == "আবেদন শুরু হয়েছে"
    assert body["documents"] and body["documents"][0]["name_bn"]
    assert body["can_withdraw"] is True and body["can_resubmit"] is False
    assert body["has_booking"] is False and body["questions"] == []
    assert body["upload"]["max_mb"] > 0 and "pdf" in body["upload"]["extensions"]


def test_the_page_offers_the_answer_and_the_resubmission_only_while_they_are_asked(online):
    o = online
    c = api(o["citizen"])
    page = f"{MY}{o['id']}/"
    item = approvals.request_clarification(
        actor=o["officer"], task=o["task"], question="Which garage do you use?"
    )
    body = c.get(page).json()
    assert body["questions"] == [{"id": str(item.pk), "question": "Which garage do you use?"}]
    assert body["can_resubmit"] is False and body["can_withdraw"] is False
    assert o["officer"].email not in json.dumps(body)
    answer = c.post(
        f"{C}applications/{o['id']}/clarifications/{item.pk}/answer/",
        {"answer": "Sample Garage"},
        format="json",
    )
    assert answer.status_code == 200
    assert c.get(page).json()["questions"] == []
    o["task"].refresh_from_db()
    approvals.return_for_correction(
        actor=o["officer"], task=o["task"], reason="Your NID copy is unreadable"
    )
    body = c.get(page).json()
    assert body["can_resubmit"] is True and body["return_reason"] == "Your NID copy is unreadable"
    assert body["next_step"]["code"] == "ANSWER_RETURN"
    # every kind of document offered is one the server takes
    from apps.citizen.serializers import AddDocumentSerializer

    offered = {d["code"] for d in body["document_types"]}
    assert all(
        AddDocumentSerializer(data={"doc_type": code, "file_id": item.pk}).is_valid()
        for code in offered
    )


def test_the_booking_card_offers_a_time_until_one_is_asked_for(
    make_citizen, world, django_user_model
):
    citizen, app_id = submitted_online(make_citizen, world)
    admin = admin_officer(django_user_model)
    app = Application.objects.get(pk=app_id)
    assert simulation.pay(app, admin)
    c = api(citizen)
    card = f"{MY}{app_id}/booking/"
    assert c.get(f"{MY}{app_id}/").json()["has_booking"] is True
    PoliceDivisionWard.objects.filter(ward=world.ward).delete()
    unmapped = c.get(card).json()  # a request would be refused, so none is offered
    assert unmapped["can_pick"] is unmapped["can_propose"] is False and unmapped["notice_bn"]
    call_command("seed_police", verbosity=0)
    division = PoliceDivision.objects.get(code="WARI")
    PoliceDivisionWard.objects.update_or_create(ward=world.ward, defaults={"division": division})
    place = division.places.first()
    assert place is not None
    slot = InspectionSlot.objects.create(
        place=place,
        date=timezone.localdate() + timedelta(days=1),
        start_time=time(10, 0),
        end_time=time(11, 0),
        capacity=1,
    )
    body = c.get(card).json()
    assert body["can_pick"] is body["can_propose"] is True and body["notice_bn"] == ""
    assert [s["id"] for s in body["slots"]] == [str(slot.pk)]
    assert body["max_dates"] == 3 and body["booking"] is None and body["can_cancel"] is False
    asked = c.post(
        f"{C}applications/{app_id}/booking/", {"slot": str(slot.pk)}, format="json"
    )  # the web's own address
    assert asked.status_code in (200, 201), asked.content
    body = c.get(card).json()
    assert body["can_pick"] is body["can_propose"] is False and body["slots"] == []
    assert body["can_cancel"] is True and body["booking"]["scheduled_on"] == str(slot.date)
    assert body["booking"]["status_bn"] == "পুলিশের অপেক্ষায়"


def test_every_state_has_a_colour_and_a_status(online):
    app = Application.objects.get(pk=online["id"])
    user = online["citizen"]
    for state in ApplicationState.values:
        Application.objects.filter(pk=app.pk).update(state=state)
        app.refresh_from_db()
        body = my_applications.detail(app, user)
        assert body["status_bn"] and body["status_en"], state
        assert body["colour"] in {"green", "amber", "red", "grey"}


def test_another_citizen_finds_nothing(online, make_citizen):
    stranger = api(make_citizen())
    assert stranger.get(MY).json() == []
    for tail in ("", "booking/"):
        assert stranger.get(f"{MY}{online['id']}/{tail}").status_code == 404
        assert stranger.get(f"{MY}not-an-id/{tail}").status_code == 404
