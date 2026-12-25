# ruff: noqa: F811  (fixtures are imported and used by name)
"""X16: the citizen's chassis step with the sale code on and off, and the typed chassis."""

import pytest
from django.core.cache import cache

from apps.core import settings_store
from apps.core.models import AuditLog
from apps.fleet import chassis_services as cs
from apps.fleet.models import ChassisMaster
from apps.workflow.tests.test_chassis_selection import a_chassis

from .conftest import api
from .test_application import C, citizen, start  # noqa: F401  (fixtures)
from .test_x22_chassis_claim import check, sold

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def switch(key: str, on: bool) -> None:
    settings_store.save_current(key, on, group="chassis", actor=None, reason="test")


def test_the_step_asks_for_the_code_only_while_it_is_protected(citizen):
    body = api(citizen).get(C + "chassis-policy/").json()
    assert body == {"sale_code_required": True, "manual_allowed": False, "makers": []}
    switch("CHASSIS_PROTECT_SALE_CODE", False)
    switch("CHASSIS_ALLOW_UNKNOWN", True)
    body = api(citizen).get(C + "chassis-policy/").json()
    # the names of the known makers come with the form for typing a chassis, and only then
    assert [body["sale_code_required"], body["manual_allowed"]] == [False, True]
    assert all(set(m) == {"bn", "en"} for m in body["makers"])


def test_with_the_code_off_a_citizen_picks_by_number_and_every_lookup_is_written_down(
    citizen, world
):
    chassis = a_chassis(world, "X16-1001", "X16-M1001")
    assert check(citizen, "x16 1001").json()["found"] is False  # the code is on: refused
    switch("CHASSIS_PROTECT_SALE_CODE", False)
    body = check(citizen, "x16 1001").json()
    assert body["found"] is True and body["chassis_master_id"] == str(chassis.pk)
    assert set(body) == {
        "found",
        "chassis_master_id",
        "claim_token",
        "manufacturer_name_bn",
        "manufacturer_name_en",
        "model",
    }
    rows = AuditLog.objects.filter(entity="fleet.chassis_lookup")
    assert rows.count() == 1  # only lookups made while the number is the only key are logged


def test_with_the_code_off_not_found_and_held_look_the_same_to_a_citizen(citizen, world):
    switch("CHASSIS_PROTECT_SALE_CODE", False)
    held = sold(world, "X16-2001", "X16-M2001")
    cs.block_chassis(actor=world.actor, chassis=held, reason="x")
    ChassisMaster.objects.filter(pk=held.pk).update(frozen_at=None)
    answers = [check(citizen, n).json() for n in ("X16-9999", "X16-2001")]
    assert answers[0] == answers[1] and answers[0]["found"] is False
    assert set(answers[0]) == {"found", "message_bn", "message_en"}  # no "manual" hint either
    assert AuditLog.objects.filter(entity="fleet.chassis_lookup").count() == 2


def test_the_counter_search_says_whether_a_typed_chassis_may_be_offered(
    django_user_model, grant, world
):
    clerk = django_user_model.objects.create_user(
        "counter16@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(clerk, "application.create_counter")
    url = "/api/v1/workflow/wizard/chassis/?q=ZZZZ"
    off = api(clerk).get(url)
    assert off.status_code == 200 and off.json()["manual_allowed"] is False
    switch("CHASSIS_ALLOW_UNKNOWN", True)
    assert api(clerk).get(url).json()["manual_allowed"] is True
