# ruff: noqa: F811
"""X2.6 done-when checks on the e-rickshaw path: another city's registrations count toward this
city's limit, a hub that is down lets the counter application go on with a flag (ALLOW) or refuses
it (BLOCK), the approval panel shows the counts per city, and a status change reports to the hub."""

from types import SimpleNamespace
from unittest import mock

import pytest
from django.test import override_settings

from apps.core.exceptions import BusinessRuleError
from apps.person import nid_limits
from apps.workflow import limits, transitions
from apps.workflow.approval_serializers import ApprovalTaskDetailSerializer
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import world  # noqa: F401  (fixture)
from apps.workflow.tests.test_limits import (
    app_row,
    owner_of,
    register,
    set_mode,
    submit_for,
)
from integrations.intercc import mock as hub

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _hub_clean():
    hub.reset()
    yield
    hub.reset()


def test_a_sixth_erickshaw_is_blocked_in_block_mode_and_warned_in_warn_mode(world):
    owner = owner_of(world, "six")
    for _ in range(5):
        register(owner, world.zone)
    set_mode("BLOCK")
    with pytest.raises(BusinessRuleError) as e:
        submit_for(world, owner)
    assert e.value.code == "STEP_INVALID"
    assert e.value.data["steps"]["owner"][0]["code"] == "NID_LIMIT_EXCEEDED"
    set_mode("WARN")
    assert "OVER_NID_LIMIT" in submit_for(world, owner).flags


def test_registrations_in_another_city_count_toward_this_citys_limit(world):
    owner = owner_of(world, "dncc")
    for _ in range(3):
        register(owner, world.zone)
    hub.set_count(nid_limits.national_hash(owner), 2, city="DNCC")
    check = limits.check_nid(owner)
    assert check.count == 5 and check.cities == {"DNCC": 2} and check.breakdown["other_cc"] == 2
    set_mode("BLOCK")
    with pytest.raises(BusinessRuleError) as e:
        submit_for(world, owner)
    # the owner step refuses, and the officer reads the counts per city in the message
    assert e.value.code == "STEP_INVALID"
    error = e.value.data["steps"]["owner"][0]
    assert error["code"] == "NID_LIMIT_EXCEEDED"
    assert "other city corporations: DNCC 2" in error["message_en"]
    assert "DNCC ২" in error["message_bn"]
    assert not Application.objects.filter(applicant_person=owner, state="SUBMITTED").exists()


def test_hub_down_in_allow_mode_the_application_goes_on_with_a_flag(world):
    owner = owner_of(world, "down")
    hub.set_down(True)
    app = submit_for(world, owner)
    assert app.state != "DRAFT" and "HUB_UNAVAILABLE" in app.flags


@override_settings(HUB_FAIL_MODE="BLOCK")
def test_hub_down_in_block_mode_the_application_is_refused(world):
    owner = owner_of(world, "downblock")
    hub.set_down(True)
    with pytest.raises(BusinessRuleError) as e:
        submit_for(world, owner)
    assert e.value.code == "STEP_INVALID"
    assert e.value.data["steps"]["owner"][0]["code"] == "NID_HUB_UNAVAILABLE"


def test_the_approval_panel_shows_the_counts_per_city(world):
    owner = owner_of(world, "panel")
    for _ in range(4):
        register(owner, world.zone)
    hub.set_count(nid_limits.national_hash(owner), 1, city="CCC")
    app = app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    task = SimpleNamespace(
        application=app, step=SimpleNamespace(is_final=True), limit_warning_acknowledged=False
    )
    nid = ApprovalTaskDetailSerializer().get_limits(task)["nid"]
    assert nid["cities"] == {"CCC": 1} and nid["count"] == 5 and nid["exceeds"] is True
    assert nid["hub_ok"] is True and nid["hub_warning"] is False and nid["ack_required"] is True


@override_settings(HUB_ENABLED=True)
def test_a_status_change_reports_the_applicant_after_commit(
    world, django_capture_on_commit_callbacks
):
    owner = owner_of(world, "report")
    app = app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    with (
        mock.patch("apps.person.tasks.report_nid_counts.delay") as delay,
        django_capture_on_commit_callbacks(execute=True),
    ):
        transitions.set_state(app, "RETURNED")
    assert delay.call_args_list == [mock.call(str(owner.pk))]


def test_the_counter_warning_names_the_other_cities(world):
    from apps.workflow import steps

    owner = owner_of(world, "warncity")
    for _ in range(3):
        register(owner, world.zone)
    hub.set_count(nid_limits.national_hash(owner), 2, city="DNCC")
    app = world.draft()
    result = steps.validate_owner(app, {"mode": "existing", "person_id": str(owner.pk)})
    warn = next(w for w in result.warnings if w["flag"] == "OVER_NID_LIMIT")
    assert "other city corporations: DNCC 2" in warn["message_en"]
    assert result.data["nid_cities"] == {"DNCC": 2}


@override_settings(HUB_ENABLED=True)
def test_a_registration_status_change_reports_the_owner(world, django_capture_on_commit_callbacks):
    from apps.fleet import registration_services

    owner = owner_of(world, "suspend")
    reg = register(owner, world.zone)
    with (
        mock.patch("apps.person.tasks.report_nid_counts.delay") as delay,
        django_capture_on_commit_callbacks(execute=True),
    ):
        registration_services.cancel_registration(
            actor=None, registration=reg, reason="end of life"
        )
    assert mock.call(str(owner.pk)) in delay.call_args_list


@override_settings(HUB_ENABLED=True)
def test_a_transfer_also_reports_the_seller(world, django_capture_on_commit_callbacks):
    seller = owner_of(world, "seller")
    buyer = owner_of(world, "buyer")
    app = app_row(buyer, world.zone, "UNDER_DSCC_VERIFICATION")
    app.form_data = {"requested_by": str(seller.pk), "request": {"new_owner_id": str(buyer.pk)}}
    app.save()
    with (
        mock.patch("apps.person.tasks.report_nid_counts.delay") as delay,
        django_capture_on_commit_callbacks(execute=True),
    ):
        transitions.set_state(app, "RETURNED")
    assert sorted(c.args[0] for c in delay.call_args_list) == sorted(
        [str(seller.pk), str(buyer.pk)]
    )


def test_the_nightly_scan_neither_flags_nor_clears_while_the_hub_is_down(world):
    owner = owner_of(world, "scan")
    owner.owner_profile.over_limit_flag = True
    owner.owner_profile.save()
    hub.set_down(True)
    result = limits.scan_owners()
    assert result["skipped"] >= 1 and result["cleared"] == 0
    owner.owner_profile.refresh_from_db()
    assert owner.owner_profile.over_limit_flag is True


def test_the_automatic_check_warns_when_the_hub_is_down(world):
    from apps.workflow.checks import _nid_limit

    owner = owner_of(world, "chk")
    app = app_row(owner, world.zone, "UNDER_DSCC_VERIFICATION")
    hub.set_down(True)
    status, detail = _nid_limit(app)
    assert status == "WARN" and detail["hub_ok"] is False and detail["cities"] == {}


@override_settings(HUB_DOWN_SECONDS=60)
def test_after_a_failure_the_hub_is_not_asked_again_for_a_while(world):
    from django.core.cache import cache

    cache.clear()
    owner = owner_of(world, "downmark")
    hub.set_down(True)
    assert limits.check_nid(owner).hub_ok is False
    hub.set_down(False)
    assert limits.check_nid(owner).hub_ok is False  # still marked down
    cache.clear()
    assert limits.check_nid(owner).hub_ok is True
