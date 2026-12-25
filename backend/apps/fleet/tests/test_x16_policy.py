# ruff: noqa: F811  (fixtures are imported and used by name)
"""X16: the chassis protections are switches; what must never be switchable is not."""

import re
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_store
from apps.core.models import AuditLog, EventLog, Setting
from apps.fleet import chassis_policy, chassis_services, protection, sales
from apps.fleet.enums import ChassisApproval
from apps.fleet.models import ChassisClaimAttempt, ChassisMaster, Manufacturer

from .chassis_helpers import add
from .test_manufacturer_portal import (  # noqa: F401  (fixtures and helpers)
    acme,
    admin,
    do_import,
    images_zip,
    maker_user,
    row,
    rows_xlsx,
    user,
)
from .test_x54_chassis import (  # noqa: F401  (fixtures and helpers)
    approved,
    claim,
    code_of,
    frozen,
    printed,
    sell,
    sold,
    three,
    used,
)

pytestmark = pytest.mark.django_db

PROTECTIONS = tuple(chassis_policy.SWITCHES)  # the eight policy fields


def switch(name: str, on: bool) -> None:
    key = chassis_policy.SWITCHES[name][0]
    settings_store.save_current(key, on, group="chassis", actor=None, reason="test")


def all_off() -> None:
    for name in PROTECTIONS:
        switch(name, False)


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


# ------------------------------------------------------------------ the policy module


def test_every_protection_is_on_and_unknown_numbers_are_refused_by_default():
    policy = chassis_policy.read()
    assert all(getattr(policy, name) for name in PROTECTIONS)
    assert policy.allow_unknown is False and policy.switched_off == []


def test_the_policy_is_read_once_inside_a_pinned_operation():
    with chassis_policy.pinned() as pinned:
        assert pinned.sale_code is True
        switch("sale_code", False)  # an administrator changes it half-way through
        assert chassis_policy.active().sale_code is True  # this operation keeps its reading
        assert chassis_policy.active() is pinned
    assert chassis_policy.active().sale_code is False  # the next operation sees the change


def test_a_dependent_switch_counts_only_while_its_parent_is_on():
    switch("sale_code", False)
    policy = chassis_policy.read()
    assert policy.freeze_on_failed_attempts is True and policy.freezes_failed_attempts is False


def test_only_this_module_reads_the_chassis_switches():
    """No other code reads a CHASSIS_PROTECT_* or CHASSIS_ALLOW_UNKNOWN setting: a check asks the
    policy. (The registry, the policy module, the notification text and the tests may name them.)"""
    root = Path(__file__).resolve().parents[2]
    # any literal of a switch key (get_value, row, a constant passed on), not only get_value("…")
    pattern = re.compile(r"[\"']CHASSIS_(PROTECT_[A-Z_]+|ALLOW_UNKNOWN)[\"']")
    allowed = {
        "core/settings_registry.py",
        "fleet/chassis_policy.py",
    }
    offenders = []
    for path in root.rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if "/tests/" in rel or "/migrations/" in rel or rel in allowed:
            continue
        if pattern.search(path.read_text(encoding="utf-8")):
            offenders.append(rel)
    assert offenders == []


# ------------------------------------------------------------------ sale code and freezing


def test_with_the_sale_code_off_the_number_alone_finds_an_approved_free_chassis(sold):
    assert claim(code="") is None  # the sale code is on: a number is not enough
    switch("sale_code", False)
    assert claim(code="").pk == sold.chassis.pk
    assert claim(chassis_no="no-such-chassis") is None  # not found: refused as ever


@pytest.mark.parametrize("held", ["blocked", "used", "unapproved", "frozen", "reserved"])
def test_a_chassis_that_cannot_be_used_is_refused_with_every_protection_off(sold, held):
    """Never switchable: used, frozen, not approved, blocked and reserved chassis are not picked."""
    from apps.fleet.tests.factories import make_row_vehicle

    all_off()
    chassis = sold.chassis
    if held == "blocked":
        chassis_services.block_chassis(actor=None, chassis=chassis, reason="x")
    elif held == "used":
        ChassisMaster.objects.filter(pk=chassis.pk).update(
            status="USED", used_by_vehicle=make_row_vehicle()
        )
    elif held == "unapproved":
        ChassisMaster.objects.filter(pk=chassis.pk).update(approval_status="SUBMITTED")
    elif held == "frozen":
        protection.freeze(chassis_id=chassis.pk, reason="DUPLICATE_SERIAL")
    else:
        ChassisMaster.objects.filter(pk=chassis.pk).update(
            status="RESERVED", reserved_by_application_id=uuid.uuid4()
        )
    assert claim(code="") is None


def test_an_old_freeze_stays_after_every_freeze_switch_is_turned_off(sold):
    for _ in range(5):
        claim(code="WRONG-CODE")
    assert frozen(sold.chassis)
    switch("freeze_on_failed_attempts", False)
    switch("freeze_on_duplicate", False)
    switch("sale_code", False)
    assert frozen(sold.chassis)  # turning a switch off stops new freezes, it lifts no old one
    assert claim(code="") is None
    protection.unfreeze(actor=None, chassis=sold.chassis, reason="checked")
    assert claim(code="").pk == sold.chassis.pk


def test_with_the_freeze_switch_off_wrong_codes_are_counted_but_freeze_nothing(sold):
    switch("freeze_on_failed_attempts", False)
    for _ in range(8):
        assert claim(code="WRONG-CODE") is None
    assert not frozen(sold.chassis)
    assert ChassisClaimAttempt.objects.filter(chassis=sold.chassis, counted=True).count() == 8
    switch("freeze_on_failed_attempts", True)
    claim(code="WRONG-CODE")  # the switch is back on: the next wrong code freezes it
    assert frozen(sold.chassis)


def test_a_duplicate_is_not_frozen_with_its_switch_off_but_is_still_reported(sold):
    from apps.fleet.tests.factories import make_row_vehicle

    other = make_row_vehicle()
    switch("freeze_on_duplicate", False)
    assert (
        protection.freeze_for_duplicate(chassis=sold.chassis, duplicate_vehicle_ids=[other.pk])
        is False
    )
    assert not frozen(sold.chassis)
    switch("freeze_on_duplicate", True)
    assert (
        protection.freeze_for_duplicate(chassis=sold.chassis, duplicate_vehicle_ids=[other.pk])
        is True
    )
    assert frozen(sold.chassis)


# ------------------------------------------------------------------ quota and components


def test_with_the_quota_switch_off_entry_goes_past_the_quota_and_still_counts(user, acme, three):
    switch("quota", False)
    rows = [add(user, acme, n) for n in "1234"]  # a fourth chassis on a quota of three
    assert used(three) == (3, "CLOSED")  # the places that were left are counted and shown
    assert [r.quota_licence_id for r in rows] == [three.pk, three.pk, three.pk, None]
    switch("quota", True)
    assert code_of(lambda: add(user, acme, "5")) == "CHASSIS_QUOTA_FULL"
    assert ChassisMaster.objects.count() == 4


def test_with_the_components_switch_off_the_serials_and_the_plate_photo_are_optional(
    user, acme, three
):
    assert code_of(lambda: add(user, acme, "1", controller_no=" ")) == (
        "CHASSIS_COMPONENTS_REQUIRED"
    )
    switch("components", False)
    chassis = add(user, acme, "2", controller_no="", speedometer_no="", plate_photo=None)
    assert chassis.controller_no == ""


def test_with_the_components_switch_off_a_chassis_without_serials_can_also_be_submitted(
    user, acme, three
):
    """The review of X16 (H1): "required at entry and at submit": waiving them at entry only
    left a chassis that could never reach DSCC."""
    from apps.fleet import submissions

    switch("components", False)
    chassis = add(user, acme, "2", controller_no="", speedometer_no="", plate_photo=None)
    missing = submissions.missing_for_submit(chassis)
    assert not [m for m in missing if "controller" in m or "serial" in m]
    assert "photo chassis_plate" not in missing
    switch("components", True)
    again = submissions.missing_for_submit(chassis)
    assert any("controller" in m for m in again)
    assert "photo chassis_plate" in again


def test_with_the_manufacturer_licence_switch_off_a_chassis_of_an_expired_maker_can_be_picked(
    sold, acme
):
    Manufacturer.objects.filter(pk=acme.pk).update(
        licence_valid_to=timezone.localdate() - timedelta(days=1)
    )
    chassis = ChassisMaster.objects.select_related("manufacturer").get(pk=sold.chassis.pk)
    assert chassis_services.unselectable_reason(chassis) == "CHASSIS_LICENCE_INVALID"
    switch("manufacturer_licence", False)
    assert chassis_services.unselectable_reason(chassis) == ""


# ------------------------------------------------------------------ the settings page


def super_admin(django_user_model, grant):
    root = django_user_model.objects.create_user(
        "root16@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(root, "settings.dscc.chassis", "chassis.view", "page.settings")
    return root


def test_a_switch_change_is_versioned_audited_and_announced(
    django_user_model, grant, django_capture_on_commit_callbacks
):
    root = super_admin(django_user_model, grant)
    key = chassis_policy.SWITCHES["sale_code"][0]
    with django_capture_on_commit_callbacks(execute=True):
        out = api(root).post(
            f"/api/v1/core/settings/{key}/versions/",
            {"value": False, "reason": "demo day"},
            format="json",
        )
    assert out.status_code == 201, out.content
    assert Setting.objects.filter(code=key).count() >= 1
    assert AuditLog.objects.filter(entity="core.setting", entity_id=key).exists()
    event = EventLog.objects.get(code="chassis.protection_changed")
    assert event.payload["key"] == key and event.payload["before"] is True
    assert event.payload["after"] is False and event.payload["off"] == [key]
    entry = next(
        s for s in api(root).get("/api/v1/core/settings/").json()["settings"] if s["key"] == key
    )
    assert entry["protection"] is True and entry["current"]["reason"] == "demo day"


def test_a_change_that_leaves_the_value_as_it_was_announces_nothing(
    django_user_model, grant, django_capture_on_commit_callbacks
):
    root = super_admin(django_user_model, grant)
    key = chassis_policy.SWITCHES["quota"][0]
    with django_capture_on_commit_callbacks(execute=True):
        api(root).post(
            f"/api/v1/core/settings/{key}/versions/",
            {"value": True, "reason": "same"},
            format="json",
        )
    assert not EventLog.objects.filter(code="chassis.protection_changed").exists()


def test_turn_all_protection_off_is_one_change_with_one_announcement(
    django_user_model, grant, django_capture_on_commit_callbacks
):
    root = super_admin(django_user_model, grant)
    with django_capture_on_commit_callbacks(execute=True):
        out = api(root).post(
            "/api/v1/fleet/chassis-policy/turn-all-off/", {"reason": "pilot"}, format="json"
        )
    assert out.status_code == 200, out.content
    body = out.json()
    assert sorted(body["changed"]) == sorted(chassis_policy.PROTECTION_KEYS)
    assert all(v is False for v in body["protections"].values())
    assert body["allow_unknown"] is False and len(body["off"]) == 8
    assert chassis_policy.read().nothing_protected
    events = EventLog.objects.filter(code="chassis.protection_changed")
    assert events.count() == 1 and events.get().payload["key"] == "ALL"
    # nothing is "turned on" by it, and a second press changes nothing
    again = api(root).post("/api/v1/fleet/chassis-policy/turn-all-off/", {}, format="json")
    assert again.json()["changed"] == []


def test_only_the_administrator_of_the_chassis_settings_may_change_or_turn_off(
    django_user_model, grant
):
    clerk = django_user_model.objects.create_user(
        "clerk16@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(clerk, "chassis.view", "page.settings")
    key = chassis_policy.SWITCHES["chip"][0]
    assert (
        api(clerk).post("/api/v1/fleet/chassis-policy/turn-all-off/", {}, format="json").status_code
        == 403
    )
    assert (
        api(clerk)
        .post(f"/api/v1/core/settings/{key}/versions/", {"value": False}, format="json")
        .status_code
        == 404
    )  # what you may not use does not exist for you
    assert chassis_policy.read().chip is True
    # a chassis officer may see the state (the banner) but not change it
    state = api(clerk).get("/api/v1/fleet/chassis-policy/")
    assert state.status_code == 200 and state.json()["off"] == []


def test_a_manufacturer_user_does_not_see_the_policy(django_user_model, grant):
    """The review of X16 (M4): the manufacturer portal shows nothing about DSCC's policy."""
    maker = django_user_model.objects.create_user(
        "maker16@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(maker, "page.manufacturer")
    assert api(maker).get("/api/v1/fleet/chassis-policy/").status_code in (403, 404)


def test_the_banner_lists_what_is_off(django_user_model, grant):
    root = super_admin(django_user_model, grant)
    assert chassis_policy.banner() is None
    switch("chip", False)
    switch("quota", False)
    banner = chassis_policy.banner()
    assert {o["key"] for o in banner["off"]} == {
        chassis_policy.SWITCHES["chip"][0],
        chassis_policy.SWITCHES["quota"][0],
    }
    assert api(root).get("/api/v1/fleet/chassis-policy/").json()["off"] != []


def test_a_sale_by_the_manufacturer_still_works_with_the_sale_code_switch_off(
    user, acme, approved, printed
):
    """The sale record (who bought it, the code on the invoice) is kept; only the citizen's check
    stops asking for the code."""
    switch("sale_code", False)
    _, code, document = sell(user, acme, approved)
    assert code and document.startswith(b"%PDF")
    assert sales.reprint(maker=acme, chassis=approved) is not None
    approved.refresh_from_db()
    assert approved.approval_status == ChassisApproval.APPROVED


# ------------------------------------------------------------------ the independent review of X16


def test_the_bulk_import_follows_the_quota_and_components_switches(user, acme, three):
    content = rows_xlsx(
        [row(n, controller_no="", battery_serial="", speedometer_serial="") for n in range(1, 5)]
    )
    said = str(do_import(user, content, dry_run=True).json()["errors"])
    assert "controller_no: required" in said and "over the quota" not in said
    whole = do_import(user, rows_xlsx([row(1)]), dry_run=True).json()["errors"]
    assert "chassis plate photo: required" in str(whole)
    switch("components", False)
    said = str(do_import(user, content, dry_run=True).json()["errors"])
    assert "required" not in said and "over the quota" in said  # four rows, three places
    switch("quota", False)
    assert do_import(user, content).status_code == 200
    assert ChassisMaster.objects.count() == 4


def test_a_check_by_number_alone_ends_when_the_sale_code_is_asked_again(sold):
    chassis = sold.chassis
    citizen = uuid.uuid4()

    def valid(token) -> bool:
        return chassis_services.claim_valid(token, user_id=citizen, chassis=chassis)

    with_code = chassis_services.claim_token(user_id=citizen, chassis=chassis)
    switch("sale_code", False)
    by_number = chassis_services.claim_token(user_id=citizen, chassis=chassis)
    assert valid(by_number) and valid(with_code)
    switch("sale_code", True)
    assert valid(with_code) and not valid(by_number)


def test_staff_see_why_the_exact_number_cannot_be_used(user, acme, three):
    chassis = add(user, acme, "1001")
    ChassisMaster.objects.filter(pk=chassis.pk).update(approval_status=ChassisApproval.REJECTED)
    [hit] = chassis_services.lookup_for_application(chassis.chassis_no)
    assert (hit["selectable"], hit["reason"]) == (False, "CHASSIS_NOT_APPROVED")
    assert chassis_services.lookup_for_application(chassis.chassis_no[:-1]) == []


def test_a_draft_entered_past_the_quota_can_be_submitted_when_the_switch_is_on_again(
    user, acme, three, monkeypatch
):
    """The quota is checked at entry only: turning it on later must not strand a draft."""
    from apps.fleet import submissions

    monkeypatch.setattr(submissions, "missing_for_submit", lambda chassis: [])
    switch("quota", False)
    rows = [add(user, acme, n) for n in "1234"]
    switch("quota", True)
    done = submissions.submit(actor=user, maker=acme, chassis_ids=[r.pk for r in rows])
    assert len(done) == 4 and used(three) == (3, "CLOSED")
    assert [r.quota_licence_id for r in done].count(None) == 1  # counted once, never past the total


def test_an_entry_reads_the_switches_once(user, acme, three, monkeypatch):
    reads: list[int] = []
    real = chassis_policy.read

    def counted():
        reads.append(1)
        return real()

    monkeypatch.setattr(chassis_policy, "read", counted)
    add(user, acme, "1")
    assert len(reads) == 1


def test_a_vehicle_and_a_master_entry_of_one_number_wait_for_each_other(user, acme, three):
    """Two tables, so no unique index: both writers take the same lock on the number."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from apps.fleet import services as fleet_services

    with CaptureQueriesContext(
        connection,
    ) as entry:
        chassis = add(user, acme, "1")
    with CaptureQueriesContext(connection) as typed:
        fleet_services.lock_serials(chassis.chassis_no, chassis.motor_no)

    def locks(queries):
        return {q["sql"] for q in queries if "pg_advisory_xact_lock" in q["sql"]}

    assert len(locks(typed)) == 2 and locks(typed) <= locks(entry)


def test_a_later_dated_switch_is_announced_on_the_day_it_starts(
    django_capture_on_commit_callbacks, admin
):
    from apps.core import settings_services

    key = "CHASSIS_PROTECT_QUOTA"
    start = timezone.localdate() + timedelta(days=3)
    told = EventLog.objects.filter(code="chassis.protection_changed")
    with django_capture_on_commit_callbacks(execute=True):
        settings_services.change_setting(
            actor=admin, key=key, value=False, effective_from=start, reason="from next week"
        )
    assert not told.exists()  # nothing has changed yet
    with django_capture_on_commit_callbacks(execute=True):
        assert chassis_policy.announce_started(start - timedelta(days=1)) == []
        assert chassis_policy.announce_started(start) == [key]
    assert told.get().payload["key"] == key and told.get().payload["after"] is False
    assert chassis_policy.announce_started(start) == []  # once


def test_a_change_made_for_today_is_not_announced_twice(django_capture_on_commit_callbacks, admin):
    from apps.core import settings_services

    with django_capture_on_commit_callbacks(execute=True):
        settings_services.change_setting(
            actor=admin, key="CHASSIS_PROTECT_QUOTA", value=False, reason="now"
        )
        assert chassis_policy.announce_started() == []
    assert EventLog.objects.filter(code="chassis.protection_changed").count() == 1
