"""``ASSISTANT_RATE`` (a master setting, default ``30/min``): per signed-in user, or per address
for a visitor who is not signed in. Read at each request so an edit applies at once."""

from typing import Any

from rest_framework.throttling import SimpleRateThrottle

from apps.core import settings_store

DEFAULT_RATE = "30/min"


class AssistantThrottle(SimpleRateThrottle):
    scope = "assistant"

    def get_rate(self) -> str:
        return str(settings_store.get_value("ASSISTANT_RATE", default=DEFAULT_RATE) or DEFAULT_RATE)

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        user = request.user
        ident = (
            str(user.pk) if getattr(user, "is_authenticated", False) else self.get_ident(request)
        )
        return self.cache_format % {"scope": self.scope, "ident": ident}
