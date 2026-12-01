import base64

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from apps.core import pii
from apps.core.exceptions import BusinessRuleError

KEY_B = base64.b64encode(b"B" * 32).decode()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("৯৯৯১২৩৪৫৬৭", "9991234567"),
        (" 999 123-4567 ", "9991234567"),
        ("9991234567890", "9991234567890"),
        ("99912345678901234", "99912345678901234"),
        ("৯৯৯ ১২৩৪-৫৬৭", "9991234567"),
    ],
)
def test_normalise_and_validate_accept_bangla_digits_and_separators(raw, expected):
    assert pii.normalise_nid(raw) == expected
    assert pii.validate_nid(raw) == expected


def test_an_empty_value_is_refused():
    with pytest.raises(BusinessRuleError):
        pii.validate_nid("")


@pytest.mark.parametrize(
    "raw", ["123", "99912345", "999123456789", "99912345678901", "abcdefghij", "99912x4567"]
)
def test_invalid_lengths_and_characters_are_refused_without_echoing_the_value(raw):
    with pytest.raises(BusinessRuleError) as e:
        pii.validate_nid(raw)
    assert e.value.code == "NID_INVALID_FORMAT"
    assert raw not in e.value.message_en and raw not in str(e.value.data)


def test_encrypt_decrypt_round_trip_with_a_fresh_nonce():
    a, b = pii.encrypt("9991234567"), pii.encrypt("9991234567")
    assert a != b  # random nonce
    assert pii.decrypt(a) == pii.decrypt(b) == "9991234567"
    assert b"9991234567" not in a and a[0] == 1  # key id first, no plaintext


def test_tampering_is_detected():
    blob = bytearray(pii.encrypt("9991234567"))
    blob[-1] ^= 0x01
    with pytest.raises(ValueError, match="integrity"):
        pii.decrypt(bytes(blob))
    with pytest.raises(ValueError, match="malformed"):
        pii.decrypt(b"short")


def test_key_ids_allow_rotation():
    old = pii.encrypt("9991234567")
    new_key = {"PII_ENCRYPTION_KEY": KEY_B, "PII_KEY_ID": 2}
    with override_settings(**new_key), pytest.raises(ValueError, match="unknown key"):
        pii.decrypt(old)  # old key not configured
    with override_settings(**new_key, PII_OLD_KEYS=f"1:{settings.PII_ENCRYPTION_KEY}"):
        assert pii.decrypt(old) == "9991234567"  # still readable
        fresh = pii.encrypt("9991234567")
        assert fresh[0] == 2 and pii.decrypt(fresh) == "9991234567"


def test_hash_is_stable_keyed_and_hex():
    h = pii.nid_hash("9991234567")
    assert h == pii.nid_hash("9991234567") and len(h) == 64 and h != pii.nid_hash("9991234568")
    with override_settings(PII_HASH_PEPPER="another-pepper"):
        assert pii.nid_hash("9991234567") != h


def test_missing_or_bad_keys_fail_loudly():
    with override_settings(PII_ENCRYPTION_KEY=""), pytest.raises(ImproperlyConfigured):
        pii.encrypt("x")
    with override_settings(PII_ENCRYPTION_KEY="not base64!!"), pytest.raises(ImproperlyConfigured):
        pii.encrypt("x")
    with (
        override_settings(PII_ENCRYPTION_KEY=base64.b64encode(b"short").decode()),
        pytest.raises(ImproperlyConfigured),
    ):
        pii.encrypt("x")
    with override_settings(PII_KEY_ID=0), pytest.raises(ImproperlyConfigured):
        pii.encrypt("x")
    with override_settings(PII_HASH_PEPPER=""), pytest.raises(ImproperlyConfigured):
        pii.nid_hash("9991234567")


def test_plain_nid_and_seal_round_trip():
    """ADR-X01: staff see the full NID; stored JSON keeps it only sealed."""

    class Holder:
        nid_encrypted = pii.encrypt("19876543210987654")

    assert pii.plain_nid(Holder()) == "19876543210987654"
    assert pii.plain_nid(object()) == ""
    sealed = pii.seal_nid("1987654321")
    assert "1987654321" not in sealed and pii.unseal(sealed) == "1987654321"
    with pytest.raises(ValueError):
        pii.unseal("not base64!")


def test_an_unreadable_blob_shows_no_nid_and_raises_nothing(caplog):
    """X2.1 review M1: one damaged row must not break a whole list or PDF."""

    class Holder:
        pk = "p-1"
        nid_encrypted = b"x"

    assert pii.plain_nid(Holder()) == ""
    assert "could not be decrypted for Holder p-1" in caplog.text
