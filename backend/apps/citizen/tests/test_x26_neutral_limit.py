"""X2.6, rule 19: a citizen over the per-NID limit (counting the other cities on the national hub)
gets the one neutral refusal: no count, no limit, no city, no breakdown."""

import json

import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.core import rules
from apps.core.models import RegulatoryRule
from apps.person import nid_limits
from apps.person.models import Person
from apps.workflow.models import Application
from integrations.intercc import mock as hub

from .conftest import api
from .test_application import C, citizen, fill, start  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _hub_clean():
    hub.reset()
    yield
    hub.reset()


def _block(limit: int = 5) -> None:
    RegulatoryRule.objects.filter(code="MAX_REG_PER_NID", effective_to__isnull=True).update(
        value={"limit": limit, "mode": "BLOCK"}
    )
    rules.bump_version()


def _assert_neutral(body: dict) -> None:
    text = json.dumps(body, ensure_ascii=False)
    for leak in (
        "DNCC", "CCC", "other_cc", "nid_breakdown", "nid_count", "cities", "NID_LIMIT_EXCEEDED",
    ):  # fmt: skip
        assert leak not in text, leak


def test_over_the_limit_through_another_city_the_citizen_sees_only_the_neutral_text(
    citizen,  # noqa: F811
    world,
):
    me = Person.objects.get(pk=citizen.person_id)
    c = api(citizen)
    app_id, _ = start(citizen)
    # the limit fills after the form was bought (B-104: before that no form is sold)
    hub.set_count(nid_limits.national_hash(me), 5, city="DNCC")
    _block()
    cache.clear()
    fill(c, app_id, world, citizen)
    owner = c.put(f"{C}applications/{app_id}/steps/owner/", {}, format="json")
    assert owner.status_code == 200
    codes = [e["code"] for e in owner.json()["errors"]]
    assert codes == ["CITIZEN_NEUTRAL_REFUSAL"]
    _assert_neutral(owner.json())
    r = c.post(f"{C}applications/{app_id}/submit/")
    assert r.status_code == 422
    _assert_neutral(r.json())
    assert Application.objects.get(pk=app_id).state == "FORM_BOUGHT"


def test_no_form_is_sold_to_a_citizen_who_is_at_the_limit(citizen, world):  # noqa: F811
    """B-104: refused before the form fee, with the neutral text and nothing left behind."""
    me = Person.objects.get(pk=citizen.person_id)
    hub.set_count(nid_limits.national_hash(me), 5, city="DNCC")
    _block()
    r = api(citizen).post(f"{C}applications/", {"type": "NEW"}, format="json")
    assert r.status_code == 422 and r.json()["code"] == "CITIZEN_NEUTRAL_REFUSAL"
    _assert_neutral(r.json())
    assert not Application.objects.filter(applicant_person=me).exists()


def test_in_warn_mode_the_citizen_sees_a_neutral_warning_and_the_officer_gets_the_flag(
    citizen,  # noqa: F811
    world,
):
    me = Person.objects.get(pk=citizen.person_id)
    hub.set_count(nid_limits.national_hash(me), 5, city="DNCC")
    c = api(citizen)
    app_id, _ = start(citizen)
    fill(c, app_id, world, citizen)
    owner = c.put(f"{C}applications/{app_id}/steps/owner/", {}, format="json").json()
    flags = [w["flag"] for w in owner["warnings"]]
    assert "OVER_NID_LIMIT" not in flags and flags.count("NEEDS_REVIEW") == 1
    assert (
        "5" not in next(w for w in owner["warnings"] if w["flag"] == "NEEDS_REVIEW")["message_en"]
    )
    _assert_neutral(owner)
    done = c.post(f"{C}applications/{app_id}/submit/")
    assert done.status_code == 200, done.content
    assert "OVER_NID_LIMIT" in Application.objects.get(pk=app_id).flags


@override_settings(HUB_FAIL_MODE="BLOCK")
def test_hub_down_in_block_mode_the_citizen_sees_only_the_neutral_text(
    citizen,  # noqa: F811
    world,
):
    c = api(citizen)
    app_id, _ = start(citizen)
    hub.set_down(True)
    cache.clear()
    fill(c, app_id, world, citizen)
    r = c.post(f"{C}applications/{app_id}/submit/")
    assert r.status_code == 422
    _assert_neutral(r.json())
    assert "NID_HUB_UNAVAILABLE" not in json.dumps(r.json())


def test_a_counter_application_of_the_citizen_shows_no_counts_or_cities():
    """The officer's owner step keeps the counts in the form; the citizen's view drops them and
    turns the limit warnings into one neutral line."""
    from apps.citizen.serializers import CitizenApplicationSerializer, citizen_warnings

    warnings = citizen_warnings(
        [
            {"flag": "OVER_NID_LIMIT", "message_bn": "৫/৫", "message_en": "5/5 (DNCC 2)"},
            {"flag": "HUB_UNAVAILABLE", "message_bn": "হাব", "message_en": "hub"},
            {"flag": "NID_UNVERIFIED", "message_bn": "ক", "message_en": "x"},
        ]
    )
    assert [w["flag"] for w in warnings] == ["NID_UNVERIFIED", "NEEDS_REVIEW"]
    _assert_neutral({"w": warnings})
    app = Application(
        application_no="APP-X26-1",
        type="NEW",
        form_data={
            "owner": {
                "person_id": "x",
                "nid_count": 6,
                "nid_breakdown": {"other_cc": 2},
                "nid_cities": {"DNCC": 2},
            }
        },
    )
    owner = CitizenApplicationSerializer().get_form_data(app)["owner"]
    assert owner == {"person_id": "x"}


def test_officer_limit_errors_on_a_counter_application_become_the_neutral_refusal():
    from apps.citizen.serializers import citizen_errors

    errors = citizen_errors(
        [
            {"code": "NID_LIMIT_EXCEEDED", "field": "person", "message_bn": "৬/৫ DNCC ২",
             "message_en": "6/5 (other city corporations: DNCC 2)"},
            {"code": "NID_HUB_UNAVAILABLE", "field": "person", "message_bn": "হাব",
             "message_en": "hub"},
            {"code": "STEP_INVALID", "field": "x", "message_bn": "ক", "message_en": "k"},
        ]
    )  # fmt: skip
    assert [e["code"] for e in errors] == [
        "CITIZEN_NEUTRAL_REFUSAL",
        "CITIZEN_NEUTRAL_REFUSAL",
        "STEP_INVALID",
    ]
    _assert_neutral({"e": errors})
    assert "hub" not in json.dumps(errors[:2])


def test_a_transfer_shows_the_citizen_no_count_of_the_buyer():
    from apps.citizen.serializers import CitizenApplicationSerializer

    app = Application(
        application_no="APP-X26-2",
        type="TRANSFER",
        form_data={"request": {"new_owner_id": "y", "nid_count": 7}},
    )
    assert CitizenApplicationSerializer().get_form_data(app)["request"] == {"new_owner_id": "y"}
