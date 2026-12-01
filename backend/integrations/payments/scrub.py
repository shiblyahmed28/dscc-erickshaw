"""Strip secrets from anything stored or logged (SECURITY.md §4): tokens, passwords, keys,
signatures and authorisation headers never reach ``raw_*`` fields, logs or API responses. The
payer's mobile number (``msisdn``) is not a secret and stays (ADR-X01)."""

import re
from typing import Any

_SECRET_KEY = re.compile(
    r"(pass(word|wd)?|secret|token|authorization|auth|bearer|api[_-]?key|app[_-]?key"
    r"|private[_-]?key|merchant[_-]?key|(^|[_-])key($|[_-])|cert|store[_-]?(id|passwd)"
    r"|signature|sign|hash|cookie|otp|pin|credential)",
    re.IGNORECASE,
)
MASK = "***"


def scrub(value: Any) -> Any:
    """A copy of ``value`` with every secret-looking field replaced (recursively)."""
    if isinstance(value, dict):
        return {k: (MASK if _SECRET_KEY.search(str(k)) else scrub(v)) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [scrub(v) for v in value]
    return value
