import io
from datetime import date
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.core.exceptions import BusinessRuleError
from apps.finance import fees
from apps.finance.enums import FeeCode
from apps.finance.models import FeeType

pytestmark = pytest.mark.django_db
D = date.fromisoformat


@pytest.fixture
def seeded():
    call_command("seed_fees", verbosity=0)


def run_seed() -> str:
    out = io.StringIO()
    call_command("seed_fees", stdout=out)
    # the first line is the fee count; a second line appears only when the tax setting was missing
    return out.getvalue().strip().splitlines()[0]


def test_seed_creates_every_fee_code_and_is_idempotent():
    # W10.1 added FINE; X3.2 the 12 licence fees (REVISION_X §5)
    assert run_seed() == "seed_fees: 29 created"
    assert run_seed() == "seed_fees: 0 created"
    assert set(FeeType.objects.values_list("code", flat=True)) == set(FeeCode.values)


def test_seed_amounts_references_and_pending_fees(seeded):
    expected = {
        "REG_2P": "8000.00",
        "REG_4P": "10000.00",
        "RENEW_2P": "4000.00",
        "RENEW_4P": "5000.00",
        "FITNESS": "1000.00",
        "FORM": "100.00",
    }
    for code, amount in expected.items():
        row = FeeType.objects.get(code=code)
        assert str(row.amount) == amount and row.is_active
    assert FeeType.objects.get(code="REG_2P").gazette_ref == "S.R.O. 384-Law/2026, Schedule II"
    assert FeeType.objects.get(code="FORM").effective_from == D("2026-11-03")
    transfer = FeeType.objects.get(code="TRANSFER")  # W8.1: 500 + VAT by default
    assert (str(transfer.amount), transfer.is_active, transfer.vat_applicable) == (
        "500.00",
        True,
        True,
    )
    for code in ("DUP_PLATE", "DUP_BLUE_BOOK", "LATE_RENEWAL"):
        row = FeeType.objects.get(code=code)
        assert row.amount == 0 and row.is_active is False and "DSCC" in row.note_en and row.note_bn
    assert {FeeType.objects.get(code=c).passenger_capacity for c in ("REG_2P", "RENEW_2P")} == {2}
    assert FeeType.objects.get(code="FITNESS").passenger_capacity is None


def test_lookups_return_decimal_quotes(seeded):
    quote = fees.get_fee("REG_4P", on=D("2026-11-20"))
    assert quote.amount == Decimal("10000.00") and isinstance(quote.amount, Decimal)
    assert quote.gazette_ref.startswith("S.R.O.") and quote.fee_type_id
    assert fees.fee_for_registration(2, D("2026-11-20")).amount == Decimal("8000.00")
    assert fees.fee_for_renewal(2, D("2026-11-20")).amount == Decimal("4000.00")
    assert fees.fee_for_renewal(4, D("2026-11-20")).amount == Decimal("5000.00")
    assert fees.get_fee("REG_2P", capacity=2).code == "REG_2P"


def test_lookup_by_date_uses_the_version_in_effect(seeded):
    old = FeeType.objects.get(code="REG_2P")
    FeeType.objects.filter(pk=old.pk).update(effective_to=D("2026-12-01"))
    FeeType.objects.create(
        code="REG_2P",
        name_bn="ক",
        name_en="x",
        amount=Decimal("9000"),
        effective_from=D("2026-12-01"),
    )
    fees.bump_version()
    assert fees.get_fee("REG_2P", on=D("2026-11-30")).amount == Decimal("8000.00")
    assert fees.get_fee("REG_2P", on=D("2026-12-01")).amount == Decimal("9000.00")
    with pytest.raises(BusinessRuleError):  # before the first version
        fees.get_fee("REG_2P", on=D("2026-10-01"))
    assert fees.get_fee("FORM", on=D("2026-11-03")).amount == 100
    with pytest.raises(BusinessRuleError):
        fees.get_fee("FORM", on=D("2026-11-02"))  # the form fee starts on 2026-11-03


def test_inactive_and_unknown_fees_are_not_configured(seeded):
    for code in ("DUP_PLATE", "LATE_RENEWAL", "NOT_A_FEE"):
        with pytest.raises(BusinessRuleError) as e:
            fees.get_fee(code)
        assert e.value.code == "FEE_NOT_CONFIGURED"


@pytest.mark.parametrize("capacity", [0, 1, 3, 5, None])
def test_only_two_and_four_passenger_capacities_are_valid(seeded, capacity):
    for fn in (fees.fee_for_registration, fees.fee_for_renewal):
        with pytest.raises(BusinessRuleError) as e:
            fn(capacity)
        assert e.value.code == "FEE_CAPACITY_INVALID"


def test_a_capacity_that_does_not_match_the_code_is_refused(seeded):
    with pytest.raises(BusinessRuleError) as e:
        fees.get_fee("REG_4P", capacity=2)
    assert e.value.code == "FEE_CAPACITY_INVALID"


def test_changes_are_visible_at_once_through_the_cache(seeded):
    assert fees.get_fee("FITNESS").amount == Decimal("1000.00")
    row = FeeType.objects.get(code="FITNESS")
    row.amount = Decimal("1200")
    row.save()
    assert fees.get_fee("FITNESS").amount == Decimal("1200.00")
    row.delete()
    with pytest.raises(BusinessRuleError):
        fees.get_fee("FITNESS")


def test_overlapping_versions_are_refused_by_the_database(seeded):
    with pytest.raises(IntegrityError), transaction.atomic():
        FeeType.objects.create(
            code="REG_2P",
            name_bn="ক",
            name_en="x",
            amount=Decimal("1"),
            effective_from=D("2026-12-01"),
        )
    # touching ranges are fine: close the open version, then start the next one on the same day
    FeeType.objects.filter(code="REG_2P").update(effective_to=D("2026-12-01"))
    FeeType.objects.create(
        code="REG_2P",
        name_bn="ক",
        name_en="x",
        amount=Decimal("9000"),
        effective_from=D("2026-12-01"),
    )


def test_other_constraints(seeded):
    base = {"name_bn": "ক", "name_en": "x", "effective_from": D("2030-01-01")}
    for kwargs in (
        {"amount": Decimal("-1")},
        {"amount": Decimal("1"), "passenger_capacity": 3},
        {"amount": Decimal("1"), "effective_to": D("2029-01-01")},
    ):
        with pytest.raises(IntegrityError), transaction.atomic():
            FeeType.objects.create(code="FORM", **base, **kwargs)


def test_amounts_keep_two_decimals():
    row = FeeType.objects.create(
        code="FORM",
        name_bn="ক",
        name_en="x",
        amount=Decimal("99.999"),
        effective_from=D("2030-01-01"),
    )
    row.refresh_from_db()
    assert row.amount == Decimal("100.00")
