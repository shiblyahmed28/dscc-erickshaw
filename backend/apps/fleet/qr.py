"""QR tokens: Ed25519 signing and verification (docs/SECURITY.md §4, ADR-009).

The signed text is ``"{token}|{registration_no}|{issued_at_iso}"``. The QR content is
``{QR_VERIFY_BASE_URL}{token}?s={base64url(signature)}``. The public key is published so the offline
field app (P6.1) can verify without the server; the private key never leaves the settings.
"""

import base64
import hashlib
import logging
import secrets
from datetime import datetime
from functools import lru_cache
from urllib.parse import quote

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

logger = logging.getLogger(__name__)
TOKEN_BYTES = 16  # token_urlsafe(16) → 22 characters


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


@lru_cache(maxsize=4)
def _private_key(raw: str, debug: bool) -> Ed25519PrivateKey:
    if raw:
        seed = base64.b64decode(raw)
        if len(seed) != 32:
            raise ImproperlyConfigured("QR_SIGNING_PRIVATE_KEY must be base64 of 32 bytes.")
    elif debug:
        # development convenience only: never used when DEBUG is off (production refuses to start)
        logger.warning("QR_SIGNING_PRIVATE_KEY is empty: using the fixed development key")
        seed = hashlib.sha256(b"dscc-dev-qr-signing-key").digest()
    else:
        raise ImproperlyConfigured("QR_SIGNING_PRIVATE_KEY is not set.")
    return Ed25519PrivateKey.from_private_bytes(seed)


def private_key() -> Ed25519PrivateKey:
    return _private_key(settings.QR_SIGNING_PRIVATE_KEY, bool(settings.DEBUG))


def public_key_b64() -> str:
    """Raw 32-byte Ed25519 public key, base64url (published at /public/qr-public-key/)."""
    raw = (
        private_key()
        .public_key()
        .public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    )
    return _b64u(raw)


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def signed_text(token: str, registration_no: str, issued_at: datetime) -> bytes:
    return f"{token}|{registration_no}|{issued_at.isoformat()}".encode()


def sign(token: str, registration_no: str, issued_at: datetime) -> str:
    return _b64u(private_key().sign(signed_text(token, registration_no, issued_at)))


def verify(
    signature: str,
    token: str,
    registration_no: str,
    issued_at: datetime,
    *,
    public: str | None = None,
) -> bool:
    """True only for an exact signature of this token, registration number and issue time."""
    try:
        key = (
            Ed25519PublicKey.from_public_bytes(_unb64u(public))
            if public
            else private_key().public_key()
        )
        key.verify(_unb64u(signature), signed_text(token, registration_no, issued_at))
    except InvalidSignature, ValueError:
        return False
    return True


def qr_url(token: str, signature: str) -> str:
    return f"{settings.QR_VERIFY_BASE_URL}{token}?s={quote(signature)}"
