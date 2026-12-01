"""X2.6 review: refuse to run with the national hub on and a missing or wrong national pepper (the
hub could never be asked and reports would fail without retry)."""

from typing import Any

from django.conf import settings
from django.core.checks import Error, register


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
