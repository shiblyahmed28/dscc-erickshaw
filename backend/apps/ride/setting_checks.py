"""What the settings registry cannot say about one value alone (registered in ``apps.py``)."""

from typing import Any

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError

from .models import ServiceArea

RADIUS, MAX_RADIUS = "RIDE_SEARCH_RADIUS_M", "RIDE_SEARCH_MAX_RADIUS_M"
AREAS = "RIDE_SERVICE_AREAS"
KEYS = (AREAS, RADIUS, MAX_RADIUS)


def check(key: str, value: Any) -> None:
    if key == AREAS:
        # one mistyped code would put every trip outside the service area
        unknown = set(value) - set(ServiceArea.objects.values_list("code", flat=True))
        if unknown:
            _refuse(key, "known area codes, not " + ", ".join(sorted(unknown)))
    elif key == RADIUS and value > int(settings_store.get_value(MAX_RADIUS)):
        _refuse(key, f"at most {MAX_RADIUS}")
    elif key == MAX_RADIUS and value < int(settings_store.get_value(RADIUS)):
        _refuse(key, f"at least {RADIUS}")


def _refuse(key: str, why: str) -> None:
    raise BusinessRuleError.from_code("SETTING_INVALID", key=key, why=why)
