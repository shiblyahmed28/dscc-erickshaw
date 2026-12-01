"""Personal-data helpers: NID validation, AES-256-GCM encryption and keyed hashing.

Hard rule (AGENTS.md §5.2, ADR-X01): staff see the NID in full (``plain_nid``), but a plain NID is
never logged, cached, put in a URL or an error message, and never stored: only ``encrypt`` output,
``nid_hash`` and the last four digits are stored (audit rows keep the encrypted form too, see
``apps.core.audit``).

Stored blob = ``key_id (1 byte) ‖ nonce (12 bytes) ‖ ciphertext ‖ GCM tag``. The key id names
the key used, so a new key can be introduced (``PII_KEY_ID``) while old blobs stay readable through
``PII_OLD_KEYS``.
"""

import base64
import binascii
import hashlib
import hmac
import logging
import os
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
logger = logging.getLogger(__name__)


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


def seal(blob: bytes) -> str:
    """An encrypted NID blob as text (base64), for JSON that is stored: audit rows, document
    snapshots. The NID stays encrypted at rest; ``unseal`` gives the number back for display."""
    return base64.b64encode(bytes(blob)).decode("ascii")


def seal_nid(nid: str) -> str:
    return seal(encrypt(nid))


def unseal(text: str) -> str:
    """The NID inside a ``seal`` value; ``ValueError`` when it cannot be read."""
    try:
        return decrypt(base64.b64decode(text, validate=True))
    except binascii.Error as exc:
        raise ValueError("sealed value is not base64") from exc


def plain_nid(holder: Any) -> str:
    """The full NID of a person or staff profile (anything with ``nid_encrypted``), or an empty
    string when none is stored. Revision X (ADR-X01): staff see the NID in full, so this is the one
    display path; the number still never goes into a URL, a log line or a cache key."""
    blob = getattr(holder, "nid_encrypted", None)
    if not blob:
        return ""
    try:
        return decrypt(bytes(blob))
    except ValueError:
        # one unreadable blob (an unknown key id, a damaged row) must not break a whole list or
        # PDF; the log line names the record, never data
        logger.warning(
            "stored NID could not be decrypted for %s %s",
            type(holder).__name__,
            getattr(holder, "pk", "?"),
        )
        return ""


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


def national_nid_hash(nid: str) -> str:
    """X2.6 (ADR-X29): the hash the national hub knows a NID by: HMAC-SHA256 with the national
    pepper, which every city shares and which must differ from this server's own pepper (so the
    hub's hashes never equal the stored ``nid_hash``). Only this value leaves the server."""
    pepper = getattr(settings, "NATIONAL_NID_PEPPER", "")
    if not pepper:
        raise ImproperlyConfigured("NATIONAL_NID_PEPPER is not set (see .env.example).")
    if pepper == settings.PII_HASH_PEPPER:
        raise ImproperlyConfigured("NATIONAL_NID_PEPPER must differ from PII_HASH_PEPPER.")
    return hmac.new(pepper.encode("utf-8"), nid.encode("ascii"), hashlib.sha256).hexdigest()


def code_hash(code: str) -> str:
    """Keyed hash (HMAC-SHA256, hex) of a one-time code such as a chassis sale code. The code is
    normalised first (no spaces or dashes, upper case, Bangla digits as ASCII), and the key is
    separated from the NID hash by a prefix, so a code can never equal a NID's hash."""
    if not settings.PII_HASH_PEPPER:
        raise ImproperlyConfigured("PII_HASH_PEPPER is not set (see .env.example).")
    text = normalise_nid(code).upper()
    return hmac.new(
        settings.PII_HASH_PEPPER.encode("utf-8"), b"code:" + text.encode("utf-8"), hashlib.sha256
    ).hexdigest()
