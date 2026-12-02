"""X2.6 review: refuse to run with the national hub on and a missing or wrong national pepper (the
hub could never be asked and reports would fail without retry)."""

from typing import Any

from django.conf import settings
from django.core.checks import Error, Warning, register


@register()
def national_pepper(app_configs: Any = None, **kwargs: Any) -> list[Error]:
    if not getattr(settings, "HUB_ENABLED", False):
        return []
    pepper = getattr(settings, "NATIONAL_NID_PEPPER", "")
    if not pepper:
        return [Error("HUB_ENABLED is on but NATIONAL_NID_PEPPER is empty.", id="person.E001")]
    if pepper == settings.PII_HASH_PEPPER:
        return [Error("NATIONAL_NID_PEPPER must differ from PII_HASH_PEPPER.", id="person.E002")]
    return []


@register()
def hub_settings(app_configs: Any = None, **kwargs: Any) -> list[Any]:
    """X2 audit: a typo in HUB_FAIL_MODE must not fail open, and a hub switched on without its
    address or key would look "down" on every call. In production with the hub off, say so: the
    per-NID limits then count this city only (ADR-X29, DEPLOY.md §16)."""
    from apps.person.enums import HubFailMode

    out: list[Any] = []
    if getattr(settings, "HUB_ENABLED", False):
        mode = str(getattr(settings, "HUB_FAIL_MODE", "")).upper()
        if mode not in HubFailMode.values:
            out.append(Error("HUB_FAIL_MODE must be ALLOW or BLOCK.", id="person.E003"))
        if not getattr(settings, "HUB_URL", "") or not getattr(settings, "HUB_API_KEY", ""):
            out.append(
                Error("HUB_ENABLED is on but HUB_URL or HUB_API_KEY is empty.", id="person.E004")
            )
    elif str(getattr(settings, "SETTINGS_MODULE", "")).endswith(".prod"):
        out.append(
            Warning(
                "HUB_ENABLED is off: the per-NID limits count only this city's records.",
                hint="Set HUB_ENABLED=true, HUB_URL and HUB_API_KEY once the hub is agreed.",
                id="person.W001",
            )
        )
    return out
