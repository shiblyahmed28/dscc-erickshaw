# ruff: noqa: F811  (fixtures imported from the enforcement and finance tests)
"""M4.3: ``/citizen/mine/`` — the app's "vehicles and licences" tab says what the web's pages say,
hands out the papers themselves, and offers a licence renewal when it is due (B-074)."""

import base64
import json
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core import settings_store
from apps.core.models import AuditLog
from apps.enforcement.tests.test_x41 import (  # noqa: F401  (fixtures)
    api,
    citizen,
    fees,
    issued,
    masters,
    object_store,
    person,
    seeds,
    world,
)
from apps.licensing import services as licensing
from apps.licensing.jobs import reminder_days
from apps.licensing.models import Licence
from apps.person.tests.factories import make_person
from apps.workflow import licence_apps, renewals

pytestmark = pytest.mark.django_db
C = "/api/v1/citizen/"
MINE = f"{C}mine/"


@pytest.fixture
def owner(issued, citizen):
    return api(citizen(issued["owner"]))


@pytest.fixture
def licence(world, issued):
    return licensing.issue(actor=world.actor, kind="DRIVING", holder_person=issued["owner"])


def _due(licence: Licence, days: int) -> None:
    last_day = timezone.localdate() + timedelta(days=days)
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=last_day - timedelta(days=365), valid_until=last_day
    )


def _card(client, kind: str):
    [card] = [c for c in client.get(MINE).json()["cards"] if c["kind"] == kind]
    return card


def test_the_vehicle_card_says_what_the_web_page_says(owner, issued):
    [web] = owner.get(f"{C}vehicles/").json()
    reg, card = web["registration"], _card(owner, "VEHICLE")
    assert (card["id"], card["title_bn"]) == (web["id"], reg["plate_no_bn"])
    lines = {row["label_en"]: row["text_en"] for row in card["lines"]}
    assert lines["Registration number"] == reg["registration_no"]
    assert lines["Chassis number"] == web["chassis_no"]
    drivers = owner.get(f"{C}vehicles/{web['id']}/drivers/").json()
    assert lines["Driver"] == (", ".join(d["name_en"] for d in drivers) or "No driver")
    assert base64.b64decode(card["qr"]).startswith(b"\x89PNG")
    offered = {row["code"] for row in card["documents"]}
    assert offered == {
        code
        for code, key in (
            ("card", "has_card"),
            ("blue-book", "has_blue_book"),
            ("plate", "has_plate"),
        )
        if reg[key]
    }  # fmt: skip


def test_a_fitness_renewal_is_offered_when_it_can_start(owner, issued, monkeypatch):
    vehicle = issued["reg"].vehicle
    can = renewals.status(issued["reg"])["can_start"]
    assert (_card(owner, "VEHICLE")["renewal"] is not None) == can
    from apps.citizen import mine

    real = mine.CitizenVehicleSerializer._fitness
    monkeypatch.setattr(
        mine.CitizenVehicleSerializer,
        "_fitness",
        staticmethod(lambda v, r=None: {**real(v, r), "state": "EXPIRED"}),
    )
    card = _card(owner, "VEHICLE")
    assert card["id"] == str(vehicle.pk) and card["renewal"]["target"] == ""
    assert card["warning_bn"]  # it may not operate


def test_a_licence_card_and_its_pdf(owner, licence, object_store):
    card = _card(owner, "LICENCE")
    assert (card["number_en"], card["status_bn"], card["colour"]) == (
        licence.licence_no, "চালু", "green",
    )  # fmt: skip
    assert card["title_en"] == owner.get(f"{C}licences/").json()[0]["kind_label"]["en"]
    assert card["qr"] and [d["code"] for d in card["documents"]] == ["pdf"]
    pdf = owner.get(f"{MINE}licences/{licence.pk}/pdf/")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert AuditLog.objects.filter(entity_id=str(licence.pk), action="EXPORT").exists()


def test_a_licence_renewal_is_offered_from_the_first_reminder_day(owner, licence):
    """B-074: the holder was told to renew, and no page had a way to do it."""
    first = max(reminder_days(timezone.localdate()))
    _due(licence, first + 1)
    assert _card(owner, "LICENCE")["renewal"] is None
    assert owner.get(f"{C}licences/").json()[0]["renewal"]["can_start"] is False
    _due(licence, first)
    assert owner.get(f"{C}licences/").json()[0]["renewal"]["can_start"] is True
    assert _card(owner, "LICENCE")["renewal"]["target"] == ""
    made = owner.post(
        f"{C}licence-applications/",
        {"type": "LICENCE_RENEWAL", "renews": str(licence.pk)},
        format="json",
    )
    assert made.status_code == 201, made.content
    app_id = made.json()["id"]
    assert _card(owner, "LICENCE")["renewal"]["target"] == f"/applications/{app_id}"
    row = owner.get(f"{C}licences/").json()[0]["renewal"]
    assert row["can_start"] is False and row["application_id"] == app_id


def test_a_licence_that_ended_can_be_renewed_and_a_cancelled_one_cannot(world, licence):
    today = timezone.localdate()
    _due(licence, -1)
    licence.refresh_from_db()
    assert licence_apps.renewal_offer(licence, today)["can_start"] is True
    licensing.cancel(actor=world.actor, licence=licence, reason="false documents")
    licence.refresh_from_db()
    assert licence_apps.renewal_offer(licence, today)["can_start"] is False


def test_another_persons_cards_and_papers_stay_theirs(world, owner, issued, licence, citizen):
    other = api(citizen(make_person(world.actor, name_en="Someone Else")))
    assert other.get(MINE).json()["cards"] == []
    vehicle = issued["reg"].vehicle_id
    for path in (f"licences/{licence.pk}/pdf/", f"vehicles/{vehicle}/plate/", "licences/abc/pdf/"):
        assert other.get(f"{MINE}{path}").status_code == 404


def test_the_card_and_the_blue_book_follow_the_dscc_settings(owner, issued, monkeypatch):
    vehicle = issued["reg"].vehicle_id
    real = settings_store.get_value
    monkeypatch.setattr(
        settings_store,
        "get_value",
        lambda key, *a, **k: (
            False if key.startswith("CITIZEN_CAN_DOWNLOAD") else real(key, *a, **k)
        ),
    )
    for kind in ("card", "blue-book"):
        refused = owner.get(f"{MINE}vehicles/{vehicle}/{kind}/")
        assert refused.json()["code"] == "CITIZEN_DOWNLOAD_OFF", kind
    assert owner.get(f"{MINE}vehicles/{vehicle}/form-9/").status_code == 404


def test_the_answer_carries_no_nid(owner, issued, licence):
    from apps.core import pii

    assert pii.plain_nid(issued["owner"]) not in json.dumps(owner.get(MINE).json())


def test_services_that_change_a_registration_need_one(world, owner, citizen):
    names = [s["name_en"] for s in owner.get(MINE).json()["services"]]
    assert "Transfer ownership" in names and names[-1] == "Manufacturer licence"
    nobody = api(citizen(make_person(world.actor, name_en="Someone Else")))
    assert [s["name_en"] for s in nobody.get(MINE).json()["services"]] == ["Manufacturer licence"]
