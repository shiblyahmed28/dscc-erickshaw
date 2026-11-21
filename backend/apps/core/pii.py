"""Personal-data helpers: NID validation, AES-256-GCM encryption, keyed hashing and masking.

Hard rule (AGENTS.md §5.2): a plain NID is never logged, cached, put in a URL, an error message, an
audit row or a test snapshot. Only ``encrypt`` output, ``nid_hash`` and the last four digits are
stored. ``decrypt`` is called only by the audited reveal service and by the NID verification
service (to pass the number to the verifier).

Stored blob = ``key_id (1 byte) ‖ nonce (12 bytes) ‖ ciphertext ‖ GCM tag``. The key id names
the key used, so a new key can be introduced (``PII_KEY_ID``) while old blobs stay readable through
``PII_OLD_KEYS``.
"""

import base64
import binascii
import hashlib
import hmac
import os
from collections.abc import Iterable
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

REDACTED = "<redacted>"
NID_LENGTHS = (10, 13, 17)
_NONCE_BYTES = 12
_SEPARATORS = {" ", "-", chr(0x200C), chr(0x200D), chr(0xA0)}  # incl. zero-width / no-break
_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def redact(value: Any, keys: Iterable[str]) -> Any:
    """Copy of ``value`` with each dict entry whose key is in ``keys`` set to ``"<redacted>"``.

    Works recursively through dicts and lists; key matching is case-insensitive. The input is not
    modified.
    """
    wanted = {k.lower() for k in keys}

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: (REDACTED if str(k).lower() in wanted else walk(v)) for k, v in node.items()}
        if isinstance(node, list | tuple):
            return [walk(v) for v in node]
        return node

    return walk(value)


# ------------------------------------------------------------------ NID format


def normalise_nid(raw: str) -> str:
    """ASCII digits only: Bangla digits converted, spaces and dashes dropped (anything else stays,
    so validation rejects it)."""
    text = str(raw).strip().translate(_BANGLA_DIGITS)
    return "".join(ch for ch in text if ch not in _SEPARATORS)


def validate_nid(raw: str) -> str:
    """The normalised NID, or ``NID_INVALID_FORMAT`` (the message never echoes the value)."""
    from .exceptions import BusinessRuleError  # late: exceptions -> audit -> pii

    nid = normalise_nid(raw)
    if not (nid.isascii() and nid.isdigit() and len(nid) in NID_LENGTHS):
        raise BusinessRuleError.from_code("NID_INVALID_FORMAT")
    return nid


def mask_optional_nid(last4: str) -> str:
    """Masked NID, or an empty string for a person registered without a NID."""
    return mask_nid(last4) if last4 else ""


def mask_nid(last4: str) -> str:
    """Display form built from the stored last four digits only."""
    return f"•••••• {last4}" if last4 else "••••••"


def mask_mobile(mobile: str) -> str:
    """``01712344521`` → ``017••••4521``; short values are fully masked."""
    digits = str(mobile or "")
    if len(digits) < 8:
        return "•" * len(digits)
    return f"{digits[:3]}{'•' * (len(digits) - 7)}{digits[-4:]}"


# ------------------------------------------------------------------ keys


def _decode_key(text: str, where: str) -> bytes:
    try:
        key = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ImproperlyConfigured(f"{where} must be base64.") from exc
    if len(key) != 32:
        raise ImproperlyConfigured(f"{where} must decode to 32 bytes (AES-256).")
    return key


def _current_key() -> tuple[int, bytes]:
    if not settings.PII_ENCRYPTION_KEY:
        raise ImproperlyConfigured("PII_ENCRYPTION_KEY is not set (see .env.example).")
    key_id = int(settings.PII_KEY_ID)
    if not 1 <= key_id <= 255:
        raise ImproperlyConfigured("PII_KEY_ID must be between 1 and 255.")
    return key_id, _decode_key(settings.PII_ENCRYPTION_KEY, "PII_ENCRYPTION_KEY")


def _key_for(key_id: int) -> bytes | None:
    current_id, current = _current_key()
    if key_id == current_id:
        return current
    for item in filter(None, (p.strip() for p in str(settings.PII_OLD_KEYS).split(","))):
        old_id, _, text = item.partition(":")
        if old_id.strip() == str(key_id):
            return _decode_key(text.strip(), "PII_OLD_KEYS")
    return None


# ------------------------------------------------------------------ encrypt / hash


def encrypt(plain: str) -> bytes:
    """Encrypt a string with the current key (fresh random nonce every call)."""
    key_id, key = _current_key()
    nonce = os.urandom(_NONCE_BYTES)
    return bytes([key_id]) + nonce + AESGCM(key).encrypt(nonce, plain.encode("utf-8"), None)


def decrypt(blob: bytes) -> str:
    """Decrypt a blob made by ``encrypt``. Raises ``ValueError`` when it was tampered with or its
    key is unknown; the message never contains data."""
    data = bytes(blob)
    if len(data) < 1 + _NONCE_BYTES + 16:
        raise ValueError("encrypted value is malformed")
    key = _key_for(data[0])
    if key is None:
        raise ValueError("encrypted value uses an unknown key id")
    try:
        return (
            AESGCM(key).decrypt(data[1 : 1 + _NONCE_BYTES], data[1 + _NONCE_BYTES :], None).decode()
        )
    except InvalidTag as exc:
        raise ValueError("encrypted value failed its integrity check") from exc


def nid_hash(nid: str) -> str:
    """Keyed hash (HMAC-SHA256, hex) of an already normalised NID: same NID, same hash."""
    if not settings.PII_HASH_PEPPER:
        raise ImproperlyConfigured("PII_HASH_PEPPER is not set (see .env.example).")
    return hmac.new(
        settings.PII_HASH_PEPPER.encode("utf-8"), nid.encode("ascii"), hashlib.sha256
    ).hexdigest()
