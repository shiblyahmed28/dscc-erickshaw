"""Audit X10.5: what the assistant takes for an application number, amounts, and stored digits."""

from decimal import Decimal

import pytest

from apps.assistant.intents_citizen import _money, find_application_no
from apps.assistant.normalise import has_long_digit_run


def test_a_registration_number_is_not_an_application_number():
    assert find_application_no("when does DSCC-ER-2026-000001 expire?") is None
    assert find_application_no("status of APP-2026-000123") == "APP-2026-000123"


def test_amounts_keep_their_paisa():
    assert _money(Decimal("575.50"), "en") == "575.50"
    assert _money(Decimal("1500.00"), "en") == "1,500"


@pytest.mark.parametrize("text", ["0171,234,5678", "0171/234/5678", "0171-234-5678"])
def test_a_phone_number_is_seen_through_its_separators(text):
    assert has_long_digit_run(text)


def test_an_amount_is_not_taken_for_a_phone_number():
    assert not has_long_digit_run("1,50,000 taka on 12/05/2026", 8)
