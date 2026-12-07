"""Throttles for the public citizen-signup endpoint (SECURITY.md §4)."""

from typing import Any

from rest_framework.throttling import SimpleRateThrottle


class _RateInSeconds(SimpleRateThrottle):
    """`rate = "<requests>/<seconds>"`, so windows like 10 minutes can be expressed."""

    def parse_rate(self, rate: str | None) -> tuple[int | None, int | None]:
        if rate is None:
            return (None, None)
        num, seconds = rate.split("/")
        return int(num), int(seconds)


class SignupIPThrottle(_RateInSeconds):
    scope = "signup_ip"

    def get_rate(self) -> str:
        from django.conf import settings

        return f"{int(settings.SIGNUP_MAX_PER_IP_PER_HOUR)}/3600"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
