# ruff: noqa: F811
"""X11 final review, block F2: the chassis claim ends with the sale it was given for, and a race
at submit tells a citizen nothing about the other person."""

from datetime import date

import pytest
from django.core.cache import cache

from apps.citizen.tests.conftest import api
from apps.citizen.tests.test_application import C, citizen, fill, start  # noqa: F401
from apps.citizen.tests.test_x22_chassis_claim import check, put_vehicle, sold
from apps.fleet import chassis_services as cs
from apps.fleet.models import ChassisMaster
from apps.person import services as person_services
from apps.person.models import Person
from apps.person.tests.factories import fake_nid
from apps.workflow.models import Application
from apps.workflow.tests import factories as f

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def test_a_new_sale_ends_the_earlier_claim(citizen, world):
    """A buyer who gave the chassis back must not register it after it was sold to someone else."""
    chassis = sold(world, "RVW-1001", "RVW-M1001")
    app_id, _ = start(citizen)
    token = check(citizen, "RVW-1001", "SALE-4711").json()["claim_token"]
    pick = {
        "mode": "new",
        "chassis_master_id": str(chassis.pk),
        "vehicle": {},
        "claim_token": token,
    }
    assert put_vehicle(citizen, app_id, pick).json()["errors"] == []
    cs.set_sale(actor=world.actor, chassis=chassis, sale_code="SALE-9922")
    again = put_vehicle(citizen, app_id, pick).json()["errors"]
    assert [e["code"] for e in again] == ["CITIZEN_NEUTRAL_REFUSAL"]
    fresh = check(citizen, "RVW-1001", "SALE-9922").json()["claim_token"]
    assert put_vehicle(citizen, app_id, {**pick, "claim_token": fresh}).json()["errors"] == []


def test_the_claim_token_carries_no_stored_hash(citizen, world):
    """The holder can decode a signed token, so the sale code's hash must not be in it."""
    from django.core import signing

    chassis = sold(world, "RVW-1002", "RVW-M1002")
    token = check(citizen, "RVW-1002", "SALE-4711").json()["claim_token"]
    data = signing.loads(token, salt=cs.CLAIM_SALT)
    stored = ChassisMaster.objects.get(pk=chassis.pk).claim_code_hash
    assert stored
    assert stored not in str(data) and str(data["s"]) not in stored


def test_a_nid_registered_during_the_submit_is_refused_neutrally(citizen, world, monkeypatch):
    """The step check passed, then someone else registered the driver's NID: the citizen gets the
    neutral text, not that person's id and name."""
    nid = fake_nid()
    app_id, _ = start(citizen)
    c = api(citizen)
    person = f.person_input(nid=nid, name_bn="চালক")
    fill(
        c,
        app_id,
        world,
        citizen,
        drivers={"drivers": [{"shift": "DAY", "who": "new", "person": person}]},
    )
    real = person_services.create_person
    others: list[Person] = []

    def raced(**kwargs):
        if kwargs.get("nid") == nid and not others:
            others.append(
                real(
                    actor=world.actor,
                    name_bn="গোপন মানুষ",
                    name_en="Hidden",
                    nid=nid,
                    date_of_birth=date(1990, 1, 1),
                )
            )
        return real(**kwargs)

    monkeypatch.setattr(person_services, "create_person", raced)
    r = c.post(f"{C}applications/{app_id}/submit/")
    assert others, r.content
    text = str(r.json())
    assert r.status_code == 422 and r.json()["code"] == "CITIZEN_NEUTRAL_REFUSAL", text
    assert str(others[0].pk) not in text and "গোপন" not in text and "PERSON_EXISTS" not in text
    assert Application.objects.get(pk=app_id).submitted_at is None
