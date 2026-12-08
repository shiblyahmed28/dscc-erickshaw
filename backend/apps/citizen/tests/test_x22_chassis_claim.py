# ruff: noqa: F811  (fixtures are imported and used by name)
"""X2.2: the citizen finds a chassis by number and sale code, silently and rate limited."""

import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.fleet import chassis_services as cs
from apps.person.models import Person
from apps.workflow.models import Application
from apps.workflow.tests.test_chassis_selection import a_chassis

from .conftest import api
from .test_application import C, citizen, start  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def sold(world, no, motor, code="SALE-4711", **over):
    chassis = a_chassis(world, no, motor, **over)
    return cs.set_sale(actor=world.actor, chassis=chassis, sale_code=code)


def check(user, number, code=""):
    return api(user).post(C + "chassis/", {"chassis_no": number, "sale_code": code}, format="json")


def test_the_right_number_and_code_show_only_the_maker_and_the_model(citizen, world):
    chassis = sold(world, "CLM-1001", "CLM-M1001")
    r = check(citizen, "clm 1001", "sale-4711")
    assert r.status_code == 200
    body = r.json()
    assert body["found"] is True and body["chassis_master_id"] == str(chassis.pk)
    assert body["manufacturer_name_en"] == "Sample Motors" and body["model"] == "S4"
    assert set(body) == {
        "found",
        "chassis_master_id",
        "claim_token",
        "manufacturer_name_bn",
        "manufacturer_name_en",
        "model",
    }
    assert "CLMM1001" not in str(body)  # not the motor number


def test_a_wrong_code_an_unknown_chassis_and_every_other_case_answer_the_same(citizen, world):
    from apps.fleet.models import ChassisMaster
    from apps.fleet.tests.factories import make_row_vehicle

    sold(world, "CLM-2001", "CLM-M2001")
    a_chassis(world, "CLM-2002", "CLM-M2002")  # never sold
    cs.block_chassis(actor=world.actor, chassis=sold(world, "CLM-2003", "CLM-M2003"), reason="x")
    registered = sold(world, "CLM-2005", "CLM-M2005")
    ChassisMaster.objects.filter(pk=registered.pk).update(
        status="USED", used_by_vehicle=make_row_vehicle()
    )
    unapproved = sold(world, "CLM-2006", "CLM-M2006")
    ChassisMaster.objects.filter(pk=unapproved.pk).update(approval_status="SUBMITTED")
    cases = [
        ("CLM-2001", "WRONG-CODE"),  # wrong code
        ("CLM-2001", ""),  # no code
        ("CLM-9999", "SALE-4711"),  # unknown chassis
        ("CLM-2002", "SALE-4711"),  # not sold yet
        ("CLM-2003", "SALE-4711"),  # blocked
        ("CLM-2005", "SALE-4711"),  # already registered
        ("CLM-2006", "SALE-4711"),  # not approved
    ]
    answers = [check(citizen, number, code) for number, code in cases]
    assert {r.status_code for r in answers} == {200}
    assert len({str(r.json()) for r in answers}) == 1, [r.json() for r in answers]
    body = answers[0].json()
    assert body["found"] is False and set(body) == {"found", "message_bn", "message_en"}
    assert "CLM" not in str(body)


def test_the_neutral_text_is_the_one_from_the_dscc_settings(citizen, world):
    from apps.core import settings_store

    refusal = check(citizen, "NOPE-0001", "x").json()
    assert refusal["message_en"] == settings_store.get_value("CITIZEN_NEUTRAL_REFUSAL_TEXT_EN")


def test_a_citizen_whose_nid_is_the_recorded_buyer_needs_no_code(citizen, world):
    chassis = a_chassis(world, "CLM-3001", "CLM-M3001")
    assert check(citizen, "CLM-3001").json()["found"] is False  # not sold: nobody may claim it
    person = Person.objects.get(pk=citizen.person_id)
    chassis.sold_to_nid_hash = person.nid_hash
    chassis.save()
    # X10.3 audit: an unverified link is only a typed NID and date of birth
    citizen.person_link_verified = False
    citizen.save(update_fields=["person_link_verified"])
    assert check(citizen, "CLM-3001").json()["found"] is False
    citizen.person_link_verified = True
    citizen.save(update_fields=["person_link_verified"])
    assert check(citizen, "CLM-3001").json()["found"] is True


def test_the_unverified_buyer_is_refused_but_never_counted_as_a_guess(citizen, world):
    """X10.3 audit, block A3 (ADR-X44 point 6): the recorded buyer whose account link is not
    verified yet gets the neutral refusal, but their own tries never freeze their own chassis."""
    from apps.core import settings_store
    from apps.fleet.models import ChassisClaimAttempt

    chassis = a_chassis(world, "CLM-3003", "CLM-M3003")
    chassis.sold_to_nid_hash = Person.objects.get(pk=citizen.person_id).nid_hash
    chassis.save()
    citizen.person_link_verified = False
    citizen.save(update_fields=["person_link_verified"])
    tries = int(settings_store.get_value("CHASSIS_FAILED_ATTEMPTS_FREEZE")) + 1
    for _ in range(tries):
        assert check(citizen, "CLM-3003").json()["found"] is False
    chassis.refresh_from_db()
    assert chassis.frozen_at is None
    assert not ChassisClaimAttempt.objects.filter(chassis=chassis, counted=True).exists()
    # (a stranger's wrong code still counts: the X5.4 freeze tests)


def test_another_citizens_nid_as_buyer_does_not_open_it(citizen, make_citizen, world):
    chassis = a_chassis(world, "CLM-3002", "CLM-M3002")
    chassis.sold_to_nid_hash = "a" * 64
    chassis.save()
    assert check(citizen, "CLM-3002").json()["found"] is False


def test_the_sale_code_is_kept_only_as_a_hash_and_never_audited(world):
    from apps.core.models import AuditLog

    chassis = sold(world, "CLM-4001", "CLM-M4001", code="TOPSECRET-77")
    assert "TOPSECRET" not in str(chassis.claim_code_hash) and len(chassis.claim_code_hash) == 64
    assert "TOPSECRET" not in str(list(AuditLog.objects.values_list("after", "before")))


@override_settings(CHASSIS_LOOKUP_RATE="3/min")
def test_every_try_counts_towards_the_limit_right_or_wrong(citizen, world):
    sold(world, "CLM-5001", "CLM-M5001")
    codes = [check(citizen, "CLM-5001", "bad").status_code for _ in range(3)]
    assert codes == [200, 200, 200]
    assert check(citizen, "CLM-5001", "SALE-4711").status_code == 429  # even the right code waits


@override_settings(CHASSIS_LOOKUP_RATE="2/min")
def test_the_limit_is_also_per_address(make_citizen, world):
    from rest_framework.test import APIClient

    users = [make_citizen() for _ in range(3)]
    statuses = []
    for user in users:
        c = APIClient(REMOTE_ADDR="10.9.8.7")
        c.force_authenticate(user)
        statuses.append(
            c.post(
                C + "chassis/", {"chassis_no": "NOPE-0002", "sale_code": "x"}, format="json"
            ).status_code
        )
    assert statuses == [200, 200, 429]


def test_a_citizen_cannot_use_the_officer_search(citizen, world):
    sold(world, "CLM-6001", "CLM-M6001")
    assert api(citizen).get(C + "chassis/", {"q": "CLM6001"}).status_code == 405


# the vehicle step ----------------------------------------------------------------------------


def put_vehicle(user, app_id, body):
    return api(user).put(f"{C}applications/{app_id}/steps/vehicle/", body, format="json")


def test_the_vehicle_step_needs_the_proof_of_the_check(citizen, make_citizen, world):
    chassis = sold(world, "CLM-7001", "CLM-M7001")
    app_id, _ = start(citizen)
    pick = {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": {}}
    refused = put_vehicle(citizen, app_id, pick).json()["errors"]
    assert [e["code"] for e in refused] == ["CITIZEN_NEUTRAL_REFUSAL"]
    token = check(citizen, "CLM-7001", "SALE-4711").json()["claim_token"]
    assert put_vehicle(citizen, app_id, {**pick, "claim_token": token}).json()["errors"] == []
    # another citizen's token, or one for another chassis, is the same refusal
    other = make_citizen()
    foreign = cs.claim_token(user_id=other.pk, chassis=chassis)
    again = put_vehicle(citizen, app_id, {**pick, "claim_token": foreign}).json()["errors"]
    assert [e["code"] for e in again] == ["CITIZEN_NEUTRAL_REFUSAL"]


def test_a_typed_chassis_is_refused_online_with_the_neutral_text(citizen, world):
    app_id, _ = start(citizen)
    r = put_vehicle(
        citizen,
        app_id,
        {"mode": "new", "vehicle": {"chassis_no": "TYPED-1", "motor_no": "TYPED-M1"}},
    )
    assert [e["code"] for e in r.json()["errors"]] == ["CITIZEN_NEUTRAL_REFUSAL"]
    assert not Application.objects.get(pk=app_id).form_data.get("vehicle", {}).get("vehicle")


def test_the_citizen_garage_list_shows_free_places_and_only_approved_ones(citizen, world):
    from apps.fleet.tests.factories import make_garage

    one_place = make_garage(world.ward, capacity=1, status="APPROVED")
    pending = make_garage(world.ward, capacity=5)  # PENDING by default
    rows = {g["id"]: g for g in api(citizen).get(C + "garages/approved/").json()}
    assert str(pending.pk) not in rows
    assert str(world.garage.pk) in rows and rows[str(world.garage.pk)]["free_places"] is None
    assert rows[str(one_place.pk)]["free_places"] == 1 and rows[str(one_place.pk)]["capacity"] == 1


def test_a_picked_chassis_whose_numbers_match_a_vehicle_never_reveals_that_vehicle(citizen, world):
    """The old typed-number leak test (X1.1 H3), now through the picked chassis."""
    from apps.fleet.tests.factories import make_row_vehicle

    chassis = sold(world, "CLM-8001", "CLM-M8001")
    other = make_row_vehicle(op_zone=world.zone, chassis_no=chassis.chassis_no, motor_no="OTHERM8")
    app_id, _ = start(citizen)
    token = check(citizen, "CLM-8001", "SALE-4711").json()["claim_token"]
    body = {"mode": "new", "chassis_master_id": str(chassis.pk), "claim_token": token}
    r = put_vehicle(citizen, app_id, {**body, "vehicle": {}})
    assert str(other.pk) not in str(r.json()) and "DUPLICATE_" not in str(r.json())
    stored = Application.objects.get(pk=app_id).form_data["vehicle"]
    assert stored["duplicate_vehicle_ids"] == [str(other.pk)]  # officers still see it
    detail = api(citizen).get(f"{C}applications/{app_id}/")
    assert str(other.pk) not in str(detail.json()) and "DUPLICATE_" not in str(detail.json())
