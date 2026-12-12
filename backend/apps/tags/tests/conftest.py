import pytest

from apps.core import settings_services as setting_services
from apps.tags import keys, simulator
from apps.tags.enums import TagKind


@pytest.fixture(autouse=True)
def _fresh_keys():
    keys.reset_cache()
    yield
    keys.reset_cache()


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes):
        n["i"] += 1
        user = django_user_model.objects.create_user(
            f"tag{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(user, *codes)
        return user

    return make


@pytest.fixture
def actor(staff):
    return staff("tags.view", "tags.manage_batches", "tags.block", "tags.verify")


@pytest.fixture
def chips(actor, db):
    """Three personalised simulated chassis chips, made through the real supplier flow."""
    return list(
        simulator.make_batch(actor=actor, kind=TagKind.CHASSIS_CHIP, quantity=3).tags.order_by(
            "uid"
        )
    )


@pytest.fixture
def set_setting(actor):
    """``set_setting("TAG_TAMPER_POLICY", "WARN")`` for the length of one test."""

    def put(code, value):
        setting_services.change_setting(actor=actor, key=code, value=value, reason="test")

    return put
