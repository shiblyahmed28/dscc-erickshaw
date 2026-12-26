from typing import Any

from rest_framework.throttling import SimpleRateThrottle


class _ByAddress(SimpleRateThrottle):
    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class PublicFareThrottle(_ByAddress):
    """The homepage's fare box works out a route at each call, so it is strict."""

    scope = "ride_public_fare"


class PublicPlacesThrottle(_ByAddress):
    """The landmarks of the fare box: read with each visit of the homepage."""

    scope = "homepage_read"


class SignInThrottle(_ByAddress):
    """Codes asked for and tried, per address; the code itself has its own limits per mobile."""

    scope = "ride_sign_in"


class RefreshThrottle(_ByAddress):
    scope = "ride_refresh"
