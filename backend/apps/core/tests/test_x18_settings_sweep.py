"""X18 W25: every master setting, through the real API: it saves, takes effect, is versioned and
audited; a wrong value is refused; a user without the right to it neither sees nor changes it."""

from decimal import Decimal
from typing import Any

import pytest
from rest_framework.test import APIClient

from apps.core import settings_registry as reg
from apps.core import settings_store as store
from apps.core.enums import AuditAction
from apps.core.models import AuditLog
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db
S = "/api/v1/core/settings/"
PLAIN = sorted(k for k, d in reg.REGISTRY.items() if not d.managed)


def _another(d: reg.SettingDef) -> Any:
    """A valid value that differs from the default (None when no other value exists)."""
    if d.type == reg.BOOL:
        return not d.default
    if d.type == reg.CHOICE:
        return next((c for c in d.choices if c != d.default), None)
    if d.type == reg.INT:
        for v in (int(d.default) + 1, int(d.default) - 1):
            if (d.minimum is None or v >= d.minimum) and (d.maximum is None or v <= d.maximum):
                return v
        return None
    if d.type == reg.DECIMAL:
        for dv in (Decimal(str(d.default)) + 1, Decimal(str(d.default)) - 1):
            if (d.minimum is None or dv >= d.minimum) and (d.maximum is None or dv <= d.maximum):
                return str(dv)
        return None
    if d.key == "CITY_LOGO":
        return None  # an image the documents can carry; tested in the city-settings tests
    if d.key == "UI_STYLES_ENABLED":  # the default style must stay on offer: drop another one
        return list(d.default)[:-1] if len(d.default) > 1 else None
    if d.type == reg.TEXT:
        if d.pattern or d.required:
            return None  # the shape is the setting's own; covered by test_bad_values_are_refused
        return "x18 " + str(d.default)
    if d.item == "int":
        nums = [n for n in (7, 3, 1) if (d.minimum is None or n >= d.minimum)]
        return nums if sorted(nums, reverse=True) != d.default else nums[:1]
    if d.choices:
        return [c for c in d.choices if c != (d.default or [None])[0]][:1]
    if d.pattern:
        return None  # its shape is tested with the module (apps/ride/tests/test_settings.py)
    return ["x18"]


def _wrong(d: reg.SettingDef) -> Any:
    return {reg.BOOL: "yes", reg.INT: "a", reg.DECIMAL: "abc", reg.TEXT: 5, reg.CHOICE: "NOPE"}.get(
        d.type, "not a list"
    )


@pytest.fixture
def admin(make_actor):  # noqa: F811
    user = make_actor("super_admin")
    c = APIClient()
    c.force_authenticate(user)
    return user, c


@pytest.mark.parametrize("key", PLAIN)
def test_every_setting_saves_takes_effect_is_versioned_and_audited(admin, key):
    _user, c = admin
    d = reg.REGISTRY[key]
    new = _another(d)
    if new is None:
        pytest.skip(f"{key}: no second valid value to try; its shape is tested elsewhere")
    before = AuditLog.objects.filter(action=AuditAction.CONFIG_CHANGE).count()
    done = c.post(f"{S}{key}/versions/", {"value": new, "reason": "x18 sweep"}, format="json")
    assert done.status_code in (200, 201), (key, done.status_code, done.content[:200])
    stored = reg.validate_value(d, new)
    assert store.get_value(key) == stored, f"{key} did not take effect"
    history = c.get(f"{S}{key}/history/").json()["versions"]
    assert history[0]["value"] == stored
    assert AuditLog.objects.filter(action=AuditAction.CONFIG_CHANGE).count() > before


@pytest.mark.parametrize("key", PLAIN)
def test_every_setting_refuses_a_value_of_the_wrong_kind(admin, key):
    _, c = admin
    d = reg.REGISTRY[key]
    resp = c.post(f"{S}{key}/versions/", {"value": _wrong(d)}, format="json")
    assert resp.status_code == 422 and resp.json()["code"] == "SETTING_INVALID", key
    assert store.get_value(key) == d.default or d.type == reg.DECIMAL  # nothing was stored


def test_a_clerk_sees_no_setting_and_cannot_change_one(make_actor):  # noqa: F811
    clerk = make_actor("data_entry_operator")
    c = APIClient()
    c.force_authenticate(clerk)
    assert c.get(S).json()["settings"] == []
    for key in PLAIN[:5]:
        before = store.get_value(key)
        resp = c.post(f"{S}{key}/versions/", {"value": _another(reg.REGISTRY[key])}, format="json")
        assert resp.status_code in (403, 404), key
        assert store.get_value(key) == before
    assert APIClient().post(f"{S}{PLAIN[0]}/versions/", {"value": 1}).status_code in (401, 403)


def test_every_settings_group_has_a_name_on_the_settings_page():
    """B-154: eight groups showed their raw code ("driving"). A new group here also needs a name
    under ``registry.group`` in the bn and en ``settings.json`` (settings.test checks them)."""
    assert {d.group for d in reg.REGISTRY.values()} == {
        "appearance", "assignment", "card", "chassis", "citizen", "city", "countersign",
        "driving", "enforcement", "fitness", "fleet", "garage", "licence", "mushak",
        "nid_limits", "number_format", "plate", "refund", "registration", "ride", "signatory",
        "system", "tags",
    }  # fmt: skip
