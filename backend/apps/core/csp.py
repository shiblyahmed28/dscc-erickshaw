"""The Content-Security-Policy of the three web apps (X18, G-009).

nginx asks ``/api/v1/core/csp-headers/`` before it serves a page of the officer, citizen or field
app (``auth_request``) and copies the two headers it gets back onto the page. The mode is a System
setting an administrator changes (``SECURITY_CSP_MODE``): ``OFF`` sends nothing, ``REPORT_ONLY``
(the default) lets the browser report what the policy would block without blocking it, ``ENFORCE``
blocks. A browser reports to ``/api/v1/core/csp-report/`` (logged, never stored with personal data).
"""

from __future__ import annotations

from urllib.parse import urlsplit

from django.conf import settings

from . import settings_store

OFF, REPORT_ONLY, ENFORCE = "OFF", "REPORT_ONLY", "ENFORCE"
REPORT_PATH = "/api/v1/core/csp-report/"
TILE_ORIGIN = "https://tile.openstreetmap.org"


def _origin(url: str) -> str:
    parts = urlsplit(url or "")
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def mode() -> str:
    value = settings_store.get_value("SECURITY_CSP_MODE", default=REPORT_ONLY)
    return value if value in (OFF, REPORT_ONLY, ENFORCE) else REPORT_ONLY


def policy() -> str:
    """The policy text: same-origin by default, plus the sign-in server, the file store and the
    map tiles the apps really use. No inline script and no ``eval``."""
    keycloak = _origin(settings.KEYCLOAK_PUBLIC_URL)
    files = _origin(settings.S3_PUBLIC_ENDPOINT)
    self_ = "'self'"
    sources = " ".join(x for x in ("'self'", files) if x)
    connect = " ".join(x for x in ("'self'", keycloak, files) if x)
    parts = [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",  # React sets style attributes on elements
        f"img-src {sources} data: blob: {TILE_ORIGIN}",
        "font-src 'self' data:",
        f"connect-src {connect}",
        f"frame-src {keycloak or self_}",
        f"form-action 'self' {keycloak}".strip(),
        "frame-ancestors 'self'",
        "base-uri 'self'",
        "object-src 'none'",
        f"report-uri {REPORT_PATH}",
    ]
    return "; ".join(parts)


def headers() -> dict[str, str]:
    """The headers nginx copies: ``X-CSP-Enforce`` and ``X-CSP-Report`` (empty means not sent)."""
    chosen = mode()
    text = policy()
    return {
        "X-CSP-Enforce": text if chosen == ENFORCE else "",
        "X-CSP-Report": text if chosen == REPORT_ONLY else "",
    }
