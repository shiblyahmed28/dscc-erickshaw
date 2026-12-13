"""``HOMEPAGE_STATUS_RATE`` (a System setting, default ``10/min``): per address, read at each
request so an edit applies at once."""

from typing import Any

from rest_framework.throttling import SimpleRateThrottle

from apps.core import settings_store

DEFAULT_RATE = "10/min"


class StatusCheckThrottle(SimpleRateThrottle):
    scope = "homepage_status"

    def get_rate(self) -> str:
        return str(
            settings_store.get_value("HOMEPAGE_STATUS_RATE", default=DEFAULT_RATE) or DEFAULT_RATE
        )

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class HomepageReadThrottle(SimpleRateThrottle):
    """The public content and its pictures: ``API_RATE_HOMEPAGE`` (default 600/min) per address,
    instead of the 60/min every other anonymous endpoint gets."""

    scope = "homepage_read"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
