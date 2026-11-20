"""Small bilingual helpers for the API (the UI formats numbers in src/shared/i18n/format.ts)."""

_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def bn_digits(value: object) -> str:
    """``12`` -> ``১২``: Bangla digits for numbers placed inside Bangla messages."""
    return str(value).translate(_BN_DIGITS)
