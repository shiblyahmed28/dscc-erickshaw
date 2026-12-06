"""W1.2: the settings registry, the versioned store and the per-group API."""

from datetime import date, timedelta

import pytest
import time_machine
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_registry as reg
from apps.core import settings_services as svc
from apps.core import settings_store as store
from apps.core.exceptions import BusinessRuleError
from apps.core.models import SETTING_BASE_DATE, AuditLog, Setting
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db
S = "/api/v1/core/settings/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def tomorrow() -> date:
    return timezone.localdate() + timedelta(days=1)


@pytest.fixture
def world(make_actor):  # noqa: F811
    return {
        "super": make_actor("super_admin"),
        "dscc": make_actor("dscc_admin"),
        "police": make_actor("police_admin"),
        "clerk": make_actor("data_entry_operator"),
    }


# ------------------------------------------------------------------ the registry


def test_the_registry_holds_every_key_the_prompt_lists_with_its_default():
    expected = {
        "INPUT_LANGUAGE": "BN_ONLY",
        "REG_FEE_DEADLINE_DAYS": 0,
        "REG_FEE_REMINDER_DAYS": 3,
        "REG_FEE_AUTO_CANCEL": False,
        "STRAIGHT_THROUGH_TO_CRO": False,
        "ZONE_SOURCE": "GARAGE",
        "FORM_EXPIRY_DAYS": 0,
        "DECISION_WARN_DAYS": [15, 7, 5],
        "CITIZEN_CAN_SEE_FORM4": True,
        "CITIZEN_CAN_DOWNLOAD_CARD": False,
        "CITIZEN_CAN_DOWNLOAD_BLUEBOOK": False,
        "SERVICE_DOCS_FREE": True,
        "DRIVER_LICENCE_REQUIRED_ITEMS": [],
        "FITNESS_VALIDITY_MONTHS": 12,
        "REINSPECTION_ALLOWED": False,
        "REINSPECTION_MAX": 1,
        "REINSPECTION_FEE_AGAIN": True,
        "COUNTERSIGN_SAME_OFFICER_ALLOWED": False,
        "COUNTERSIGN_SAME_DIVISION_ONLY": True,
        "TASK_ASSIGNMENT": "SHARED_QUEUE",
        "ESCALATE_ON_SLA": False,
        "NID_AUTO_CHECK": True,
        "BOOKING_MODE": "SLOTS_OR_PROPOSE",
    }
    for key, default in expected.items():
        d = reg.get_def(key)
        assert d is not None and d.default == default, key
    assert reg.REGISTRY["INPUT_LANGUAGE"].owner == "DSCC"
    assert reg.REGISTRY["BOOKING_MODE"].owner == "POLICE"
    assert {reg.REGISTRY[k].owner for k in ("CITIZEN_PORT", "OFFICER_PORT")} == {"SYSTEM"}


def test_every_default_is_valid_and_every_permission_is_in_the_catalogue():
    from apps.iam.registry import PERMISSION_CODES

    for d in reg.REGISTRY.values():
        assert reg.validate_value(d, d.default) == d.default or d.type == "json", d.key
        assert d.permission in PERMISSION_CODES, d.key
        assert d.label_bn and d.label_en, d.key


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("REG_FEE_AUTO_CANCEL", "yes"),
        ("REG_FEE_DEADLINE_DAYS", -1),
        ("REG_FEE_DEADLINE_DAYS", True),
        ("INPUT_LANGUAGE", "FR"),
        ("DECISION_WARN_DAYS", [15, "x"]),
        ("DECISION_WARN_DAYS", 5),
        ("DRIVER_LICENCE_REQUIRED_ITEMS", [1]),
        ("CITIZEN_PORT", 70000),
    ],
)
def test_bad_values_are_refused(key, bad):
    with pytest.raises(BusinessRuleError) as e:
        reg.validate_value(reg.REGISTRY[key], bad)
    assert e.value.code == "SETTING_INVALID"


def test_lists_are_normalised():
    assert reg.validate_value(reg.REGISTRY["DECISION_WARN_DAYS"], [5, 15, 7, 7]) == [15, 7, 5]


# ------------------------------------------------------------------ X9.1 H.4 (4): the module tabs


def test_a_setting_shows_under_the_module_that_uses_it():
    """A setting of module A must not sit under module B's tab (the X3 audit medium).

    The three the audit named, and the module each belongs to:

    * the **chassis limits** — read by ``manufacturing`` and ``fleet`` (the Manufacturer module),
    * the **refund switches** — read by ``finance/refunds.py`` (the Finance module),
    * the **driving-exam settings** — the driving licence module (X6.1/X6.2 moved them).

    The module decides the tab the setting shows under **and** the permission that may change it
    (``settings.dscc.<group>``), so a setting that sits in the wrong group is governed by the wrong
    people.
    """
    from apps.core import modules as m

    for key in (
        "CHASSIS_MAX_SPEED_LIMITER_KMH",
        "CHASSIS_MAX_HORN_DB",
        "CHASSIS_FAILED_ATTEMPTS_FREEZE",
        "CHASSIS_FAILED_WINDOW_HOURS",
        "CHASSIS_SALE_CODE_LENGTH",
    ):
        definition = reg.REGISTRY[key]
        assert definition.module == m.MANUFACTURER, key
        assert definition.group == "chassis" and definition.permission == "settings.dscc.chassis"

    for key in ("REFUND_ENABLED_TREASURY", "REFUND_REQUIRES_TWO_PEOPLE"):
        definition = reg.REGISTRY[key]
        assert definition.module == m.FINANCE, key
        assert definition.group == "refund" and definition.permission == "settings.dscc.refund"

    for key in ("DL_EXAM_PASS_PERCENT", "DL_MAX_ATTEMPTS", "DL_RETAKE_WAIT_DAYS"):
        assert reg.REGISTRY[key].module == m.DRIVING, key


def test_the_moved_settings_keep_their_values_and_their_reader():
    """Moving a setting changes the tab and the permission — **not** the value it holds."""
    from apps.core import modules as m

    assert reg.REGISTRY["CHASSIS_MAX_SPEED_LIMITER_KMH"].default == "25"
    assert reg.REGISTRY["CHASSIS_MAX_HORN_DB"].default == "40"
    assert reg.REGISTRY["CHASSIS_FAILED_ATTEMPTS_FREEZE"].default == 5
    assert reg.REGISTRY["CHASSIS_FAILED_WINDOW_HOURS"].default == 24
    assert reg.REGISTRY["CHASSIS_SALE_CODE_LENGTH"].default == 10
    assert reg.REGISTRY["REFUND_ENABLED_TREASURY"].default is False
    assert reg.REGISTRY["REFUND_REQUIRES_TWO_PEOPLE"].default is True
    # the reader of every moved setting is in the module the setting now belongs to
    assert reg.REGISTRY["CHASSIS_MAX_HORN_DB"].module == m.MANUFACTURER
    assert reg.REGISTRY["REFUND_ENABLED_TREASURY"].module == m.FINANCE


def test_the_new_groups_have_a_permission_and_a_module():
    """Every group needs its own permission, and that permission sits in the group's module."""
    from apps.core.modules import MODULE_CODES
    from apps.iam.registry import PERMISSIONS

    by_code = {p.code: p.module for p in PERMISSIONS}
    for code, module in (
        ("settings.dscc.chassis", "manufacturer"),
        ("settings.dscc.refund", "finance"),
    ):
        assert code in by_code, code
        assert by_code[code] == module and module in MODULE_CODES


def test_seed_settings_is_idempotent_and_leaves_changes_alone():
    call_command("seed_settings", verbosity=0)
    first = Setting.objects.count()
    assert first > 20
    assert store.get_value("BOOKING_MODE") == "SLOTS_OR_PROPOSE"
    Setting.objects.filter(code="BOOKING_MODE").update(value="SLOTS_ONLY")
    call_command("seed_settings", verbosity=0)
    assert Setting.objects.count() == first and store.get_value("BOOKING_MODE") == "SLOTS_ONLY"
    # the structured settings with their own page are not created here
    assert not Setting.objects.filter(code="PLATE_LAYOUT").exists()


# ------------------------------------------------------------------ versions


def test_a_change_from_tomorrow_leaves_todays_value_unchanged(world):
    call_command("seed_settings", verbosity=0)
    out = svc.change_setting(
        actor=world["super"],
        key="FITNESS_VALIDITY_MONTHS",
        value=6,
        effective_from=tomorrow(),
        reason="new rule",
    )
    assert out.plan.kind == "change" and out.setting is not None
    today = timezone.localdate()
    assert store.get_value("FITNESS_VALIDITY_MONTHS", on=today) == 12
    assert store.get_value("FITNESS_VALIDITY_MONTHS", on=tomorrow()) == 6
    assert store.get_value("FITNESS_VALIDITY_MONTHS") == 12
    rows = store.history("FITNESS_VALIDITY_MONTHS")
    assert [r.value for r in rows] == [6, 12]
    assert rows[1].effective_to == tomorrow() and rows[0].effective_to is None
    # tomorrow it is in force
    with time_machine.travel(f"{tomorrow().isoformat()} 09:00:00+06:00", tick=False):
        assert store.get_value("FITNESS_VALIDITY_MONTHS") == 6
    audit = AuditLog.objects.get(entity="core.setting", entity_id="FITNESS_VALIDITY_MONTHS")
    assert audit.after is not None
    assert audit.action == "CONFIG_CHANGE" and audit.after["reason"] == "new rule"


def test_a_change_without_a_date_starts_today_and_replaces_a_version_that_started_today(world):
    key = "REINSPECTION_MAX"
    svc.change_setting(actor=world["super"], key=key, value=2, reason="a")
    assert store.get_value(key) == 2
    svc.change_setting(actor=world["super"], key=key, value=3, reason="b")  # same day: corrected
    assert store.get_value(key) == 3
    rows = store.history(key)
    assert len(rows) == 2  # the initial 1 and the one that started today
    assert (
        rows[0].effective_from == timezone.localdate()
        and rows[1].effective_to == rows[0].effective_from
    )


def test_dry_run_and_the_past_and_unknown_keys(world):
    key = "ESCALATE_ON_SLA"
    out = svc.change_setting(
        actor=world["super"], key=key, value=True, effective_from=tomorrow(), dry_run=True
    )
    assert out.setting is None and out.plan.effective_from == tomorrow()
    assert not Setting.objects.filter(code=key).exists()  # nothing was written, not even version 1
    with pytest.raises(BusinessRuleError) as e:
        svc.change_setting(
            actor=world["super"],
            key=key,
            value=True,
            effective_from=timezone.localdate() - timedelta(days=1),
        )
    assert e.value.code == "SETTING_DATE_INVALID"
    with pytest.raises(BusinessRuleError) as e:
        svc.change_setting(actor=world["super"], key="NOPE", value=1)
    assert e.value.code == "SETTING_UNKNOWN"


def test_versions_of_one_key_cannot_overlap_in_the_database():
    Setting.objects.create(code="X_TEST", group="t", value=1, effective_from=date(2026, 1, 1))
    with pytest.raises(IntegrityError), transaction.atomic():
        Setting.objects.create(code="X_TEST", group="t", value=2, effective_from=date(2026, 3, 1))


def test_save_current_updates_today_in_place_and_opens_a_new_version_on_a_later_day():
    with time_machine.travel("2026-11-25 10:00:00+06:00", tick=False):
        store.save_current("LEGACY_TEST", {"v": 1}, group="t")
        store.save_current("LEGACY_TEST", {"v": 2}, group="t")  # the base started long ago: new
        assert store.get_value("LEGACY_TEST") == {"v": 2}
    with time_machine.travel("2026-11-25 18:00:00+06:00", tick=False):
        store.save_current("LEGACY_TEST", {"v": 3}, group="t")  # same day: updated in place
        assert len(store.history("LEGACY_TEST")) == 2
    with time_machine.travel("2026-11-26 10:00:00+06:00", tick=False):
        store.save_current("LEGACY_TEST", {"v": 4}, group="t")
    assert [r.value for r in store.history("LEGACY_TEST")] == [{"v": 4}, {"v": 3}, {"v": 1}]
    assert store.get_value("LEGACY_TEST", on=date(2026, 11, 25)) == {"v": 3}
    assert store.get_value("LEGACY_TEST", on=date(2026, 6, 1)) == {"v": 1}
    assert date(2026, 1, 1) == SETTING_BASE_DATE


def test_the_registration_number_format_is_a_versioned_setting(world):
    from apps.fleet import numbering_format as nf

    with time_machine.travel("2026-11-25 10:00:00+06:00", tick=False):
        nf.save_format(actor=world["super"], data={"separator": "-"})
    with time_machine.travel("2026-11-26 10:00:00+06:00", tick=False):
        nf.save_format(actor=world["super"], data={"separator": "/"})
        assert nf.get_format().separator == "/"
        assert store.get_value(nf.KEY, on=date(2026, 11, 25))["separator"] == "-"
    # the first save made version 1 (from the base date); the second closed it and opened version 2
    assert [r.effective_from for r in store.history(nf.KEY)] == [
        date(2026, 11, 26),
        SETTING_BASE_DATE,
    ]


def test_the_number_format_can_be_scheduled_from_a_later_day(world):
    from apps.fleet import numbering_format as nf

    with time_machine.travel("2026-11-25 10:00:00+06:00", tick=False):
        nf.save_format(actor=world["super"], data={"separator": "-"})
        nf.save_format(
            actor=world["super"], data={"separator": "/"}, effective_from=date(2026, 12, 1)
        )
        assert nf.get_format().separator == "-"  # today's format is unchanged
        assert nf.get_format(date(2026, 12, 1)).separator == "/"
        with pytest.raises(BusinessRuleError):  # never in the past
            nf.save_format(
                actor=world["super"], data={"separator": "."}, effective_from=date(2026, 11, 1)
            )
        # a not-yet-started version is corrected in place
        nf.save_format(
            actor=world["super"], data={"separator": "."}, effective_from=date(2026, 12, 1)
        )
        assert nf.get_format(date(2026, 12, 1)).separator == "."
    with time_machine.travel("2026-12-02 10:00:00+06:00", tick=False):
        assert nf.get_format().separator == "."
    audit = AuditLog.objects.filter(entity="fleet.number_format").order_by("-id").first()
    assert audit is not None and audit.after is not None
    assert audit.after["effective_from"] == "2026-12-01"


# ------------------------------------------------------------------ the API per group


def keys(resp):
    return {e["key"] for e in resp.json()["settings"]}


def test_each_admin_sees_only_their_own_settings(world):
    dscc = keys(api(world["dscc"]).get(S))
    police = keys(api(world["police"]).get(S))
    everyone = keys(api(world["super"]).get(S))
    assert "INPUT_LANGUAGE" in dscc and "FORMAT" in dscc  # managed ones are listed too
    assert "BOOKING_MODE" not in dscc and "CITIZEN_PORT" not in dscc
    assert (
        "BOOKING_MODE" in police and "INPUT_LANGUAGE" not in police and "CITIZEN_PORT" not in police
    )
    assert {"INPUT_LANGUAGE", "BOOKING_MODE", "CITIZEN_PORT"} <= everyone
    assert keys(api(world["clerk"]).get(S)) == set()
    assert api(world["dscc"]).get(S).json()["owners"] == ["DSCC"]
    assert api(world["super"]).get(S).json()["owners"] == ["DSCC", "POLICE", "SYSTEM"]


def test_the_wrong_admin_gets_a_404_never_a_value(world):
    body = {"value": "SLOTS_ONLY", "reason": "x"}
    assert api(world["dscc"]).get(f"{S}BOOKING_MODE/history/").status_code == 404
    assert (
        api(world["dscc"]).post(f"{S}BOOKING_MODE/versions/", body, format="json").status_code
        == 404
    )
    assert api(world["police"]).get(f"{S}INPUT_LANGUAGE/history/").status_code == 404
    assert (
        api(world["police"])
        .post(f"{S}CITIZEN_PORT/versions/", {"value": 9000}, format="json")
        .status_code
        == 404
    )
    assert (
        api(world["dscc"])
        .post(f"{S}CITIZEN_PORT/versions/", {"value": 9000}, format="json")
        .status_code
        == 404
    )
    assert api(world["clerk"]).get(f"{S}INPUT_LANGUAGE/history/").status_code == 404
    assert api(world["super"]).get(f"{S}BOOKING_MODE/history/").status_code == 200
    assert APIClient().get(S).status_code in (401, 403)


def test_changing_through_the_api_with_history_and_dry_run(world):
    c = api(world["police"])
    url = f"{S}BOOKING_MODE/versions/"
    dry = c.post(
        f"{url}?dry_run=true",
        {"value": "SLOTS_ONLY", "effective_from": tomorrow().isoformat()},
        format="json",
    )
    assert dry.status_code == 200 and dry.json()["plan"]["kind"] == "change"
    assert store.get_value("BOOKING_MODE", on=tomorrow()) == "SLOTS_OR_PROPOSE"
    made = c.post(
        url,
        {"value": "SLOTS_ONLY", "effective_from": tomorrow().isoformat(), "reason": "new"},
        format="json",
    )
    assert made.status_code == 201 and made.json()["setting"]["next"]["value"] == "SLOTS_ONLY"
    hist = c.get(f"{S}BOOKING_MODE/history/").json()
    assert [v["value"] for v in hist["versions"]] == ["SLOTS_ONLY", "SLOTS_OR_PROPOSE"]
    bad = c.post(url, {"value": "NOPE"}, format="json")
    assert bad.status_code == 422 and bad.json()["code"] == "SETTING_INVALID"
    assert (
        c.post(
            url, {"value": "SLOTS_ONLY", "effective_from": "2020-01-01"}, format="json"
        ).status_code
        == 422
    )


def test_structured_settings_are_changed_from_their_own_pages(world):
    resp = api(world["dscc"]).post(f"{S}FORMAT/versions/", {"value": {}}, format="json")
    assert resp.status_code == 422 and resp.json()["code"] == "SETTING_MANAGED"


# ------------------------------------------------------------------ roles


def test_dscc_admin_lacks_the_police_and_system_settings_and_police_admin_has_the_police_ones(rbac):  # noqa: F811
    from apps.iam.models import Role
    from apps.iam.registry import DSCC_EXCLUDED, POLICE_SETTINGS

    held = lambda code: set(  # noqa: E731
        Role.objects.get(code=code).role_permissions.values_list("permission__code", flat=True)
    )
    assert not held("dscc_admin") & DSCC_EXCLUDED
    assert "settings.dscc.registration" in held("dscc_admin") and "settings.system" in held(
        "super_admin"
    )
    assert held("police_admin") >= POLICE_SETTINGS and not any(
        p.startswith("settings.dscc.") for p in held("police_admin")
    )
    # an old grant is taken away again by the next seed
    from apps.iam.models import Permission, RolePermission

    RolePermission.objects.create(
        role=Role.objects.get(code="dscc_admin"),
        permission=Permission.objects.get(code="settings.system"),
    )
    call_command("seed_roles", verbosity=0)
    assert "settings.system" not in held("dscc_admin")


def test_every_setting_key_is_held_by_exactly_the_roles_of_its_owner(rbac):  # noqa: F811
    """Phase W1 audit: the permission of every key reaches the owner's admin and nobody else's
    (DSCC admin: DSCC keys; police admin: Police keys; only the super admin: System keys)."""
    from apps.core.settings_registry import REGISTRY
    from apps.iam.models import Role

    def held(code: str) -> set[str]:
        return set(
            Role.objects.get(code=code).role_permissions.values_list("permission__code", flat=True)
        )

    dscc, police, superuser = held("dscc_admin"), held("police_admin"), held("super_admin")
    for d in REGISTRY.values():
        assert d.permission, d.key
        assert d.permission in superuser, d.key
        assert (d.permission in dscc) is (d.owner == "DSCC"), d.key
        assert (d.permission in police) is (d.owner == "POLICE"), d.key
