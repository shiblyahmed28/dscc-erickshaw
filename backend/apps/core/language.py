"""The Bangla input rule (W5.3): with the DSCC setting ``INPUT_LANGUAGE`` = ``BN_ONLY`` a Bangla
field of the application form refuses Latin letters. Digits, punctuation, spaces and Bangla
letters are fine; the English name, mobile number and NID are not Bangla fields."""

import re

from rest_framework import serializers

from . import settings_store

_LATIN = re.compile(r"[A-Za-zÀ-ɏ]")
CODE = "bangla_only"


def has_latin_letters(text: str) -> bool:
    return bool(_LATIN.search(text or ""))


def bangla_only() -> bool:
    return settings_store.get_value("INPUT_LANGUAGE", default="BN_ONLY") == "BN_ONLY"


def violates(text: str) -> bool:
    """True when ``text`` may not be saved in a Bangla field under the current setting."""
    return bool(text) and bangla_only() and has_latin_letters(text)


def validate_bangla(value: str) -> str:
    """A serializer field validator for a Bangla field."""
    if violates(value):
        raise serializers.ValidationError(
            "Write this in Bangla; Latin letters are not accepted.", code=CODE
        )
    return value
