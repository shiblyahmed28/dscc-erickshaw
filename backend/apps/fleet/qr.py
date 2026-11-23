"""QR codes (R2.2, ADR-R-004): the code holds only a link ``{PUBLIC_BASE_URL}/q/{token}``.

The token is 22 characters of ``secrets.token_urlsafe(16)`` (128 bits): unguessable, no data in it,
resolved on the server only for a signed-in staff member. There is no signature in the URL any
more; a re-issue revokes the old token, so a copied plate stops resolving.
"""

import secrets

from django.conf import settings

TOKEN_BYTES = 16  # token_urlsafe(16) → 22 characters


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def qr_url(token: str) -> str:
    return f"{settings.PUBLIC_BASE_URL.rstrip('/')}/q/{token}"
