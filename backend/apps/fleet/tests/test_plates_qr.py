"""Plate formats and QR signing (pure functions)."""

from datetime import UTC, datetime

import pytest

from apps.fleet import plates, qr

ISSUED = datetime(2026, 11, 21, 4, 30, tzinfo=UTC)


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


def test_a_signature_verifies_only_for_the_exact_token_number_and_time():
    token = qr.new_token()
    sig = qr.sign(token, "DSCC-ER-2026-000001", ISSUED)
    assert qr.verify(sig, token, "DSCC-ER-2026-000001", ISSUED)
    assert not qr.verify(sig, token, "DSCC-ER-2026-000002", ISSUED)
    assert not qr.verify(sig, qr.new_token(), "DSCC-ER-2026-000001", ISSUED)
    assert not qr.verify(sig, token, "DSCC-ER-2026-000001", ISSUED.replace(minute=31))


def test_changing_one_character_of_the_signature_or_garbage_fails_without_raising():
    token = qr.new_token()
    sig = qr.sign(token, "DSCC-ER-2026-000001", ISSUED)
    flipped = sig[:-3] + ("A" if sig[-3] != "A" else "B") + sig[-2:]
    assert not qr.verify(flipped, token, "DSCC-ER-2026-000001", ISSUED)
    for junk in ("", "x", "!!!!", sig[:10], sig + "AAAA"):
        assert not qr.verify(junk, token, "DSCC-ER-2026-000001", ISSUED)


def test_the_published_public_key_verifies_without_the_private_key():
    token = qr.new_token()
    sig = qr.sign(token, "R1", ISSUED)
    assert qr.verify(sig, token, "R1", ISSUED, public=qr.public_key_b64())
    other = "A" * 43  # a different 32-byte key
    assert not qr.verify(sig, token, "R1", ISSUED, public=other)


def test_the_qr_url_carries_the_token_and_the_signature():
    url = qr.qr_url("tok", "sig-_")
    assert url == "https://verify.test/verify/tok?s=sig-_"


def test_an_empty_key_is_refused_outside_debug(settings):
    qr._private_key.cache_clear()
    settings.QR_SIGNING_PRIVATE_KEY = ""
    settings.DEBUG = False
    from django.core.exceptions import ImproperlyConfigured

    with pytest.raises(ImproperlyConfigured):
        qr.private_key()
    settings.DEBUG = True  # development falls back to a fixed key
    assert qr.public_key_b64()
    qr._private_key.cache_clear()
