"""X12.1: the three UI styles. The default and the list on offer are settings that only an
administrator changes, the default is always on the list, and a user's own choice is saved on the
account."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.citizen.tests.conftest import make_citizen  # noqa: F401  (fixture)
from apps.core import appearance
from apps.core import settings_services as svc
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)

pytestmark = pytest.mark.django_db

PUBLIC = "/api/v1/core/appearance/"
PREFS = "/api/v1/iam/me/preferences/"


@pytest.fixture
def admin(make_actor):  # noqa: F811
    return make_actor("dscc_admin")


def signed_in(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def change(admin, key, value, **kw):
    return svc.change_setting(actor=admin, key=key, value=value, **kw)


def test_classic_is_the_default_and_all_three_are_on_offer_without_signing_in():
    response = APIClient().get(PUBLIC)
    assert response.status_code == 200
    assert response.json() == {
        "default": "classic",
        "enabled": ["classic", "nothi", "poth"],
        "user_switch": True,
        "fonts": {"classic": [], "nothi": [], "poth": []},  # nothing published yet (X12.2)
    }


def test_an_administrator_changes_the_default_and_the_list(admin):
    change(admin, "UI_STYLE_DEFAULT", "poth")
    change(admin, "UI_STYLES_ENABLED", ["poth", "classic", "poth"])
    change(admin, "UI_STYLE_USER_SWITCH", False)
    assert {k: v for k, v in appearance.public().items() if k != "fonts"} == {
        "default": "poth",
        "enabled": ["classic", "poth"],  # in the registry's order, once each
        "user_switch": False,
    }
    assert AuditLog.objects.filter(entity="core.setting", entity_id="UI_STYLE_DEFAULT").exists()


@pytest.mark.parametrize("enabled", [[], ["nothi", "poth"]])
def test_the_default_cannot_be_left_off_the_list(admin, enabled):
    with pytest.raises(BusinessRuleError) as e:
        change(admin, "UI_STYLES_ENABLED", enabled)
    assert e.value.code == "UI_STYLE_DEFAULT_NOT_ENABLED"


def test_a_style_that_is_not_offered_cannot_become_the_default(admin):
    change(admin, "UI_STYLES_ENABLED", ["classic", "nothi"])
    with pytest.raises(BusinessRuleError) as e:
        change(admin, "UI_STYLE_DEFAULT", "poth")
    assert e.value.code == "UI_STYLE_DEFAULT_NOT_ENABLED"


def test_a_scheduled_change_counts_too(admin):
    later = timezone.localdate() + timedelta(days=10)
    change(admin, "UI_STYLE_DEFAULT", "nothi", effective_from=later)
    # classic is today's default and nothi will be: neither may be dropped from today on
    for enabled in (["classic", "poth"], ["nothi", "poth"]):
        with pytest.raises(BusinessRuleError):
            change(admin, "UI_STYLES_ENABLED", enabled)
    change(admin, "UI_STYLES_ENABLED", ["classic", "nothi"])


def test_an_unknown_style_is_refused(admin):
    for key, value in (("UI_STYLE_DEFAULT", "neon"), ("UI_STYLES_ENABLED", ["classic", "neon"])):
        with pytest.raises(BusinessRuleError) as e:
            change(admin, key, value)
        assert e.value.code == "SETTING_INVALID"


def test_only_an_administrator_changes_the_appearance(make_actor):  # noqa: F811
    for role in ("police_admin", "data_entry_operator"):
        client = signed_in(make_actor(role))
        response = client.post(
            "/api/v1/core/settings/UI_STYLE_DEFAULT/versions/", {"value": "poth"}, format="json"
        )
        assert response.status_code in (403, 404), role
    assert appearance.public()["default"] == "classic"


@pytest.mark.parametrize("who", ["staff", "citizen"])
def test_a_user_saves_their_own_look_and_it_is_audited(make_actor, make_citizen, who):  # noqa: F811
    user = make_citizen() if who == "citizen" else make_actor("data_entry_operator")
    client = signed_in(user)
    assert client.get(PREFS).json()["ui_style"] == ""

    response = client.patch(PREFS, {"ui_style": "poth"}, format="json")

    assert response.status_code == 200
    assert response.json()["ui_style"] == "poth"
    assert signed_in(user).get(PREFS).json()["ui_style"] == "poth"  # another browser
    row = AuditLog.objects.get(entity="iam.user", entity_id=str(user.pk))
    assert row.before == {"ui_style": ""} and row.after == {"ui_style": "poth"}

    client.patch(PREFS, {"ui_style": "poth"}, format="json")  # no change, no second row
    assert AuditLog.objects.filter(entity="iam.user", entity_id=str(user.pk)).count() == 1

    assert client.patch(PREFS, {"ui_style": ""}, format="json").json()["ui_style"] == ""


def test_a_look_that_is_not_on_offer_is_refused(admin, make_actor):  # noqa: F811
    user = make_actor("data_entry_operator")
    client = signed_in(user)
    assert client.patch(PREFS, {"ui_style": "neon"}, format="json").status_code == 400

    change(admin, "UI_STYLES_ENABLED", ["classic", "nothi"])
    refused = client.patch(PREFS, {"ui_style": "poth"}, format="json")
    assert (refused.status_code, refused.json()["code"]) == (422, "UI_STYLE_NOT_AVAILABLE")

    change(admin, "UI_STYLE_USER_SWITCH", False)
    refused = client.patch(PREFS, {"ui_style": "nothi"}, format="json")
    assert refused.json()["code"] == "UI_STYLE_NOT_AVAILABLE"
    # going back to the default is always allowed
    assert client.patch(PREFS, {"ui_style": ""}, format="json").status_code == 200
    user.refresh_from_db()
    assert user.ui_style == ""


def test_preferences_need_a_signed_in_user():
    anonymous = APIClient()
    assert anonymous.get(PREFS).status_code == 401
    assert anonymous.patch(PREFS, {"ui_style": "poth"}, format="json").status_code == 401
