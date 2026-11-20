"""Throttles for the public citizen-signup endpoint (SECURITY.md §4)."""

import hashlib
from typing import Any

from rest_framework.throttling import SimpleRateThrottle


class _RateInSeconds(SimpleRateThrottle):
    """`rate = "<requests>/<seconds>"`, so windows like 10 minutes can be expressed."""

    def parse_rate(self, rate: str | None) -> tuple[int | None, int | None]:
        if rate is None:
            return (None, None)
        num, seconds = rate.split("/")
        return int(num), int(seconds)


class SignupEmailThrottle(_RateInSeconds):
    scope = "signup_email"
    rate = "3/600"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        email = str(request.data.get("email", "")).strip().lower()
        if not email:
            return None
        digest = hashlib.sha256(email.encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}


class SignupIPThrottle(_RateInSeconds):
    scope = "signup_ip"
    rate = "20/3600"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
