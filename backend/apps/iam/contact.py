"""Citizen contact points (W2.1, ADR-W-016): a Bangladesh mobile number or an email address.

Pure functions, no database. A mobile is stored in the international form ``+8801XXXXXXXXX``; an
email is lower-cased and refused when its domain is on the disposable-domain list
(``disposable_domains.txt``, one domain per line, no MX lookup).
"""

import re
from functools import lru_cache
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

PLACEHOLDER_DOMAIN = "mobile.dscc.invalid"
MOBILE_RE = re.compile(r"^01[3-9]\d{8}$")
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_LIST = Path(__file__).with_name("disposable_domains.txt")


class ContactError(ValueError):
    """The contact is not usable; ``code`` is a message code (``CONTACT_INVALID``, ...)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def normalise_mobile(raw: str) -> str:
    """``01712345678``, ``+8801712345678``, ``8801712345678`` or Bangla digits → ``+880…``.
    An empty input returns an empty string (mobile is optional at draft time)."""
    text = str(raw).translate(_BN_DIGITS)
    digits = re.sub(r"[\s\-().]", "", text)
    if not digits:
        return ""
    if digits.startswith("+880"):
        digits = "0" + digits[4:]
    elif digits.startswith("880") and len(digits) == 13:
        digits = "0" + digits[3:]
    if not MOBILE_RE.match(digits):
        raise ContactError("CONTACT_INVALID")
    return "+880" + digits[1:]


@lru_cache(maxsize=1)
def disposable_domains() -> frozenset[str]:
    lines = _LIST.read_text(encoding="utf-8").splitlines()
    return frozenset(
        line.strip().lower() for line in lines if line.strip() and not line.startswith("#")
    )


def local_mobile(normalised: str) -> str:
    """``+8801712345678`` → ``01712345678``: the form citizens type, and the Keycloak username."""
    return "0" + normalised[4:]


def normalise_email(raw: str) -> str:
    email = str(raw).strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        raise ContactError("CONTACT_INVALID") from None
    domain = email.rsplit("@", 1)[1]
    if domain == PLACEHOLDER_DOMAIN:  # the reserved placeholder of mobile-only accounts
        raise ContactError("CONTACT_INVALID")
    if domain in disposable_domains() or any(
        domain.endswith("." + d) for d in disposable_domains()
    ):
        raise ContactError("EMAIL_DISPOSABLE")
    return email


def classify(raw: str) -> tuple[str, str]:
    """``(channel, normalised)``: ``("EMAIL", "a@b.com")`` or ``("SMS", "+8801712345678")``."""
    text = str(raw).strip()
    if "@" in text:
        return "EMAIL", normalise_email(text)
    return "SMS", normalise_mobile(text)


def mask(channel: str, normalised: str) -> str:
    """A form safe to show or log: ``+88017•••••678`` or ``r•••@gmail.com``."""
    if channel == "EMAIL":
        name, _, domain = normalised.partition("@")
        return f"{name[:1]}•••@{domain}"
    return f"{normalised[:6]}•••••{normalised[-3:]}"


def placeholder_email(mobile: str) -> str:
    """``iam_user.email`` is required and unique; a mobile-only account gets this reserved-domain
    address (never mailed: ``has_real_email`` is False for it)."""
    return f"m{mobile.lstrip('+')}@{PLACEHOLDER_DOMAIN}"


def has_real_email(email: str) -> bool:
    return bool(email) and not email.endswith("@" + PLACEHOLDER_DOMAIN)
