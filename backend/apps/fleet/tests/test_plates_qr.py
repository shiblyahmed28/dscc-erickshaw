"""Plate formats and QR links (pure functions)."""

import pytest

from apps.fleet import plates, qr


def test_plate_numbers_use_bangla_digits_and_pad_to_four():
    assert plates.plate_no_bn("গ", 1) == "ঢাকা দক্ষিণ-গ-০০০১"
    assert plates.plate_no_en("ga", 1) == "Dhaka South-GA-0001"
    assert plates.plate_no_bn("ক", 9999).endswith("-৯৯৯৯")


def test_a_serial_above_9999_grows_instead_of_wrapping():
    assert plates.plate_no_bn("গ", 10000).endswith("-১০০০০")
    assert plates.plate_no_en("GA", 123456).endswith("-123456")


@pytest.mark.parametrize(
    "text",
    ["গ-০০০১", "গ ০০০১", "গ\u2013০০০১", "ঢাকা দক্ষিণ-গ-০০০১", "  গ-0001 "],  # noqa: RUF001
)
def test_bangla_plate_spellings_normalise_to_one_key(text):
    assert plates.normalise(text) == "গ-0001"


@pytest.mark.parametrize("text", ["GA-0001", "ga 0001", "Dhaka South-GA-0001", "ga_0001"])
def test_english_plate_spellings_normalise_to_one_key(text):
    assert plates.normalise(text) == "GA-0001"


def test_only_an_area_and_a_serial_look_like_a_plate():
    assert plates.looks_like_plate("গ-০০০১") and plates.looks_like_plate("GA 12")
    assert not plates.looks_like_plate("WCH000121") and not plates.looks_like_plate("rahim")


def test_a_token_is_22_url_safe_characters_and_never_repeats():
    tokens = {qr.new_token() for _ in range(50)}
    assert len(tokens) == 50 and all(len(t) == 22 for t in tokens)


def test_the_qr_url_carries_only_the_opaque_token(settings):
    settings.PUBLIC_BASE_URL = "https://erickshaw.example/"
    assert qr.qr_url("tok") == "https://erickshaw.example/q/tok"
    assert "?" not in qr.qr_url("tok")  # no signature, no data in the link
