# ruff: noqa: F811  (fixtures are imported and used by name)
"""X18 W10: the chassis protections in EVERY combination (2**8 = 256 states of the eight switches).

The single-switch tests of X16 show one switch at a time. This sweep sets each combination and
checks the rules that no switch may touch (``chassis_policy`` module docstring): a blocked, used,
unapproved, frozen or reserved chassis is never picked, with or without its sale code, and a
free approved chassis is found with its code; an old freeze survives every combination."""

import pytest

from apps.fleet import chassis_policy, chassis_services, protection
from apps.fleet.models import ChassisClaimAttempt, ChassisMaster

from .test_manufacturer_portal import acme, admin, maker_user, user  # noqa: F401
from .test_x16_policy import PROTECTIONS, switch
from .test_x54_chassis import approved, claim, frozen, printed, sold, three  # noqa: F401

pytestmark = pytest.mark.django_db

FIELDS = (
    "status",
    "approval_status",
    "frozen_at",
    "freeze_reason",
    "reserved_by_application_id",
    "used_by_vehicle_id",
    "blocked_reason",
)
HELD = ("blocked", "used", "unapproved", "frozen", "reserved")


def _hold(chassis: ChassisMaster, held: str) -> None:
    import uuid

    from apps.fleet.tests.factories import make_row_vehicle

    if held == "blocked":
        chassis_services.block_chassis(actor=None, chassis=chassis, reason="x18")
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


@pytest.mark.parametrize("mask", range(256))
def test_the_rules_no_switch_can_touch_hold_in_every_combination(sold, mask):
    for bit, name in enumerate(PROTECTIONS):
        switch(name, bool(mask >> bit & 1))
    assert len(chassis_policy.read().switched_off) == bin(~mask & 0xFF).count("1")
    chassis = sold.chassis
    original = ChassisMaster.objects.filter(pk=chassis.pk).values(*FIELDS).get()
    for held in HELD:
        _hold(chassis, held)
        for code in ("", sold.code):
            assert claim(code=code) is None, f"mask {mask:08b}: a {held} chassis was picked"
        ChassisMaster.objects.filter(pk=chassis.pk).update(**original)
        ChassisClaimAttempt.objects.all().delete()
    # the free approved chassis is found with its code in every combination
    assert claim(code=sold.code).pk == chassis.pk


@pytest.mark.parametrize("mask", [0, 1, 0x55, 0xAA, 0xFE, 0xFF])
def test_an_old_freeze_survives_whatever_the_switches_become(sold, mask):
    protection.freeze(chassis_id=sold.chassis.pk, reason="DUPLICATE_SERIAL")
    for bit, name in enumerate(PROTECTIONS):
        switch(name, bool(mask >> bit & 1))
    assert frozen(sold.chassis)
    assert claim(code=sold.code) is None
    protection.unfreeze(actor=None, chassis=sold.chassis, reason="checked")
    assert claim(code=sold.code).pk == sold.chassis.pk
