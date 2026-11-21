"""Rate limit of the public verify endpoint: 60 requests a minute per IP (docs/prompts/P3.4 §4)."""

from typing import Any

from apps.iam.throttles import _RateInSeconds


class VerifyThrottle(_RateInSeconds):
    scope = "public_verify"
    rate = "60/60"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
