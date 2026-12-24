# ruff: noqa: F811
"""M4 (X1.1 review): a driver change asked in the portal never says anything about a person."""

import pytest

from apps.person.tests.factories import fake_nid
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w81 import fees, free_the_vehicle, issued  # noqa: F401
from apps.workflow.tests.test_w81_extras import a_driver, api, mine, owner_login  # noqa: F401

pytestmark = pytest.mark.django_db


def ask(client, issued, payload):
    return client.post(
        mine(issued, "service-requests"),
        {"type": "DRIVER_CHANGE", "payload": payload},
        format="json",
    )


def test_m4_adding_a_driver_gives_one_answer_whoever_the_nid_belongs_to(issued, owner_login):
    from datetime import date

    from django.utils import timezone

    free_the_vehicle(issued)
    child = a_driver(issued, born=date(timezone.localdate().year - 10, 1, 1))
    client = api(owner_login)
    unknown = ask(client, issued, {"action": "ADD", "driver_nid": fake_nid(), "shift": "DAY"})
    from apps.core import pii

    nid = pii.decrypt(bytes(child.nid_encrypted))
    young = ask(client, issued, {"action": "ADD", "driver_nid": nid, "shift": "DAY"})
    for r in (unknown, young):
        assert r.status_code == 422 and r.json()["code"] == "CITIZEN_NEUTRAL_REFUSAL", r.json()
    assert unknown.json()["message_en"] == young.json()["message_en"]
    assert "data" not in young.json() or not young.json()["data"]


def test_m4_removing_a_driver_does_not_tell_whether_a_person_exists(issued, owner_login):
    client = api(owner_login)
    stranger = a_driver(issued)
    exists = ask(client, issued, {"action": "REMOVE", "driver_person_id": str(stranger.pk)})
    missing = ask(
        client,
        issued,
        {"action": "REMOVE", "driver_person_id": "00000000-0000-0000-0000-000000000001"},
    )
    assert exists.json()["code"] == missing.json()["code"] == "CITIZEN_NEUTRAL_REFUSAL"


def test_m4_a_bad_shift_is_still_explained_before_any_lookup(issued, owner_login):
    r = ask(api(owner_login), issued, {"action": "ADD", "driver_nid": fake_nid(), "shift": "NOON"})
    assert r.json()["code"] == "DRIVER_CHANGE_INVALID_SHIFT"


def test_a_taken_shift_on_the_own_vehicle_is_explained_for_any_nid(issued, owner_login):
    """X11 (I-40): the owner reads that the shift is taken; the answer is the same for a known
    and an unknown NID, so it says nothing about the person."""
    from apps.core import pii

    client = api(owner_login)
    taken = issued["reg"].vehicle.assignments.first()
    known = pii.plain_nid(a_driver(issued))
    answers = [
        ask(client, issued, {"action": "ADD", "driver_nid": nid, "shift": taken.shift}).json()
        for nid in (known, fake_nid())
    ]
    assert answers[0]["code"] == "ASSIGNMENT_VEHICLE_SHIFT_TAKEN", answers[0]
    assert answers[0]["message_bn"] == answers[1]["message_bn"]


def test_an_open_driver_change_is_explained(issued, owner_login):
    from apps.core import pii

    free_the_vehicle(issued)
    client = api(owner_login)
    body = {"action": "ADD", "driver_nid": pii.plain_nid(a_driver(issued)), "shift": "DAY"}
    assert ask(client, issued, body).status_code == 201
    assert ask(client, issued, body).json()["code"] == "REQUEST_OPEN_EXISTS"
