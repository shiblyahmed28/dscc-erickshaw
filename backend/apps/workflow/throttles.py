"""Per-user throttle for the chassis search in the vehicle step (R3.2): the search shows master
data, so it is limited like any lookup that could be used to list a register."""

from typing import Any

from apps.iam.throttles import _RateInSeconds


class ChassisLookupThrottle(_RateInSeconds):
    scope = "chassis_lookup"
    rate = "60/60"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        if not getattr(request.user, "is_authenticated", False):
            return None
        return self.cache_format % {"scope": self.scope, "ident": str(request.user.pk)}


class NidCheckThrottle(ChassisLookupThrottle):
    """The "Verify NID" button calls an outside service: 30 a minute per user."""

    scope = "nid_check"
    rate = "30/60"
