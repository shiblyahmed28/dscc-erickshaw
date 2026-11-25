"""Absolute links into the two portals (W1.3, ADR-W-010).

The citizen and the officer portal run on two origins (two ports in development).
``PUBLIC_BASE_URL`` stays the origin of the API and of payment callbacks (reachable from both);
the portal links use ``CITIZEN_BASE_URL`` and ``OFFICER_BASE_URL``, which default to it when
they are not set, so a single-origin installation keeps working.
"""

from django.conf import settings


def _clean(url: object) -> str:
    return str(url).rstrip("/")


def public_base() -> str:
    return _clean(settings.PUBLIC_BASE_URL)


def citizen_base() -> str:
    return _clean(getattr(settings, "CITIZEN_BASE_URL", "") or settings.PUBLIC_BASE_URL)


def officer_base() -> str:
    return _clean(getattr(settings, "OFFICER_BASE_URL", "") or settings.PUBLIC_BASE_URL)


def portal_base(path: str) -> str:
    """The origin a path belongs to: ``/officer/...``, ``/field/...`` and ``/q/...`` are the
    officer portal's, ``/citizen/...`` the citizen portal's, everything else (API, receipts) the
    public one."""
    if path.startswith(("/officer", "/field", "/q/")):
        return officer_base()
    if path.startswith("/citizen"):
        return citizen_base()
    return public_base()


def allowed_origins() -> list[str]:
    """Both portal origins and the public one, without duplicates (for redirects and CORS)."""
    seen: list[str] = []
    for origin in (public_base(), citizen_base(), officer_base()):
        if origin not in seen:
            seen.append(origin)
    return seen
