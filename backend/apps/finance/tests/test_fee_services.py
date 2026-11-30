from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import fees
from apps.finance.models import FeeType
from apps.finance.services import change_fee, delete_future_fee, edit_future_fee

pytestmark = pytest.mark.django_db
REF = "Fee notice 9/2026"


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed_fees", verbosity=0)


def days(n):
    return timezone.localdate() + timedelta(days=n)


def rows(code):
    return list(FeeType.objects.filter(code=code).order_by("effective_from"))


def test_a_future_fee_change_keeps_todays_price_and_records_reference_and_reason(admin_user):
    change_fee(
        actor=admin_user,
        code="REG_2P",
        amount="9000",
        effective_from=days(31),
        gazette_ref=REF,
        reason="Revised schedule",
    )
    assert fees.get_fee("REG_2P").amount == Decimal("8000.00")
    assert fees.get_fee("REG_2P", on=days(31)).amount == Decimal("9000.00")
    assert fees.get_fee("REG_2P", on=days(30)).amount == Decimal("8000.00")
    old, new = rows("REG_2P")
    assert (
        old.effective_to == days(31) and new.passenger_capacity == 2 and new.name_en == old.name_en
    )
    row = AuditLog.objects.get(entity="finance.fee_type")
    assert row.before["amount"] == "8000.00" and row.after["amount"] == "9000.00"
    assert (
        row.after["gazette_ref"] == REF
        and row.after["reason"] == "Revised schedule"
        and row.actor_user == admin_user
    )


@pytest.mark.parametrize("bad", [-1, "-0.01", "abc", 12.5, True, "1.234", None, "NaN"])
def test_invalid_amounts_are_refused(admin_user, bad):
    with pytest.raises(BusinessRuleError) as e:
        change_fee(
            actor=admin_user,
            code="REG_2P",
            amount=bad,
            effective_from=days(5),
            gazette_ref=REF,
            reason="x",
        )
    assert e.value.code == "FEE_AMOUNT_INVALID" and len(rows("REG_2P")) == 1


def test_amounts_accept_zero_and_two_decimals_as_strings_or_decimals(admin_user):
    change_fee(
        actor=admin_user,
        code="FITNESS",
        amount="1250.50",
        effective_from=days(5),
        gazette_ref=REF,
        reason="x",
    )
    change_fee(
        actor=admin_user,
        code="FITNESS",
        amount=Decimal("0"),
        effective_from=days(9),
        gazette_ref=REF,
        reason="free",
    )
    assert fees.get_fee("FITNESS", on=days(6)).amount == Decimal("1250.50")
    assert fees.get_fee("FITNESS", on=days(10)).amount == Decimal("0.00")


def test_reference_reason_and_code_are_checked(admin_user):
    for kwargs, code in (
        ({"gazette_ref": ""}, "REFERENCE_REQUIRED"),
        ({"reason": ""}, "REASON_REQUIRED"),
        ({"code": "NOPE"}, "FEE_NOT_CONFIGURED"),
    ):
        args = {
            "actor": admin_user,
            "code": "REG_2P",
            "amount": "1",
            "effective_from": days(5),
            "gazette_ref": REF,
            "reason": "x",
            **kwargs,
        }
        with pytest.raises(BusinessRuleError) as e:
            change_fee(**args)
        assert e.value.code == code


def test_a_pending_fee_is_activated_with_a_change(admin_user):
    with pytest.raises(BusinessRuleError):
        fees.get_fee("DUP_PLATE")
    change_fee(
        actor=admin_user,
        code="DUP_PLATE",
        amount="500",
        effective_from=days(1),
        gazette_ref="DSCC decision 3/2026",
        reason="Decided",
        is_active=True,
    )
    old, new = rows("DUP_PLATE")
    assert (
        old.is_active is False and new.is_active is True and new.note_en == "" and new.note_bn == ""
    )
    assert old.note_en  # the history keeps the pending note
    with pytest.raises(BusinessRuleError):
        fees.get_fee("DUP_PLATE")  # still pending today
    assert fees.get_fee("DUP_PLATE", on=days(1)).amount == Decimal("500.00")


def test_a_change_keeps_a_pending_fee_pending_unless_switched_on(admin_user):
    change_fee(
        actor=admin_user,
        code="LATE_RENEWAL",
        amount="300",
        effective_from=days(1),
        gazette_ref=REF,
        reason="priced but not live",
    )
    assert rows("LATE_RENEWAL")[-1].is_active is False and rows("LATE_RENEWAL")[-1].note_en


def test_same_day_and_back_dating_rules_apply_to_fees(admin_user, super_admin_user):
    change_fee(
        actor=admin_user,
        code="FITNESS",
        amount="1100",
        effective_from=days(0),
        gazette_ref=REF,
        reason="from today",
    )
    assert fees.get_fee("FITNESS").amount == Decimal("1100.00")
    with pytest.raises(BusinessRuleError) as e:
        change_fee(
            actor=admin_user,
            code="FITNESS",
            amount="1200",
            effective_from=days(0),
            gazette_ref=REF,
            reason="again",
        )
    assert e.value.code == "VERSION_START_EXISTS"
    with pytest.raises(BusinessRuleError) as e:
        change_fee(
            actor=admin_user,
            code="REG_4P",
            amount="11000",
            effective_from=days(-2),
            gazette_ref=REF,
            reason="late",
        )
    assert e.value.code == "VERSION_PAST_LOCKED"
    change_fee(
        actor=super_admin_user,
        code="REG_4P",
        amount="11000",
        effective_from=days(-2),
        gazette_ref=REF,
        reason="Correction",
    )
    assert fees.get_fee("REG_4P", on=days(-1)).amount == Decimal("11000.00")


def test_dry_run_changes_nothing(admin_user):
    out = change_fee(
        actor=admin_user,
        code="REG_2P",
        amount="9000",
        effective_from=days(31),
        gazette_ref=REF,
        reason="preview",
        dry_run=True,
    )
    assert out.fee is None and out.plan.effective_from == days(31) and len(rows("REG_2P")) == 1
    assert AuditLog.objects.filter(entity="finance.fee_type").count() == 0


def test_edit_and_delete_future_fee_versions(admin_user):
    change_fee(
        actor=admin_user,
        code="REG_2P",
        amount="9000",
        effective_from=days(31),
        gazette_ref=REF,
        reason="first",
    )
    current, future = rows("REG_2P")
    with pytest.raises(BusinessRuleError) as e:
        edit_future_fee(actor=admin_user, fee=current, amount="1", reason="x")
    assert e.value.code == "VERSION_IN_EFFECT"
    edit_future_fee(
        actor=admin_user,
        fee=future,
        amount="9500",
        effective_from=days(40),
        gazette_ref="Amended",
        reason="adjusted",
    )
    assert fees.get_fee("REG_2P", on=days(45)).amount == Decimal("9500.00") and fees.get_fee(
        "REG_2P", on=days(35)
    ).amount == Decimal("8000.00")
    with pytest.raises(BusinessRuleError):
        edit_future_fee(actor=admin_user, fee=future, amount="-5", reason="bad")
    delete_future_fee(actor=admin_user, fee=future, reason="withdrawn")
    assert len(rows("REG_2P")) == 1 and rows("REG_2P")[0].effective_to is None
    assert fees.get_fee("REG_2P", on=days(100)).amount == Decimal("8000.00")
    with pytest.raises(BusinessRuleError):
        delete_future_fee(actor=admin_user, fee=rows("REG_2P")[0], reason="no")
