"""Per-citizen limits (docs/prompts/P3.1 §4): 5 new drafts a day, 30 uploads an hour."""

from typing import Any

from rest_framework.throttling import SimpleRateThrottle

from apps.iam.throttles import _RateInSeconds


class _PerUser(_RateInSeconds):
    def get_cache_key(self, request: Any, view: Any) -> str | None:
        if not getattr(request.user, "is_authenticated", False):
            return None
        return self.cache_format % {"scope": self.scope, "ident": str(request.user.pk)}


class CitizenStepThrottle(_PerUser):
    """X1.1: citizen Form-1 steps, submit and wizard lookups (``CITIZEN_STEP_RATE``, read at each
    request so a test or a server can change it). Each answer to a step can say something, so
    the number of tries is limited per citizen."""

    scope = "citizen_step"

    def get_rate(self) -> str:
        from django.conf import settings

        return str(settings.CITIZEN_STEP_RATE)

    def parse_rate(self, rate: str | None) -> tuple[int | None, int | None]:
        return SimpleRateThrottle.parse_rate(self, rate)


class DraftCreateThrottle(_PerUser):
    scope = "citizen_draft"
    rate = "5/86400"


class UploadThrottle(_PerUser):
    scope = "citizen_upload"
    rate = "30/3600"


class VehicleRequestThrottle(_PerUser):
    """Requests about one's own vehicle. A buyer or a new driver is named by NID, so the number
    of tries is limited: the answer must not be usable to find which NIDs are known."""

    scope = "citizen_vehicle_request"
    rate = "10/3600"


class ProfileLinkThrottle(_PerUser):
    """Limits NID-linking attempts so the refusal cannot be used to probe which NIDs are known."""

    scope = "citizen_link"
    rate = "5/3600"
