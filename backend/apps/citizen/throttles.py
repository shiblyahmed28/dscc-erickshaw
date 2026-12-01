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


class CitizenNidTryThrottle(_PerUser):
    """X1.1 review M3: each new driver's NID can be tested by the neutral answer, so steps that
    send one are limited much more tightly than other steps (``CITIZEN_NID_TRY_RATE``). A step
    without a typed NID is not counted."""

    scope = "citizen_nid_try"

    def get_rate(self) -> str:
        from django.conf import settings

        return str(settings.CITIZEN_NID_TRY_RATE)

    def parse_rate(self, rate: str | None) -> tuple[int | None, int | None]:
        return SimpleRateThrottle.parse_rate(self, rate)

    def allow_request(self, request: Any, view: Any) -> bool:
        saved = _saved_nid_hashes(request, getattr(view, "kwargs", {}).get("pk"))
        if not _sends_a_nid(request.data, saved):
            return True
        return super().allow_request(request, view)


class _ChassisLookupRate(_RateInSeconds):
    def get_rate(self) -> str:
        from django.conf import settings

        return str(settings.CHASSIS_LOOKUP_RATE)

    def parse_rate(self, rate: str | None) -> tuple[int | None, int | None]:
        return SimpleRateThrottle.parse_rate(self, rate)


class ChassisLookupUserThrottle(_ChassisLookupRate):
    """X2.2: the citizen's chassis-and-sale-code check, per signed-in user (``CHASSIS_LOOKUP_RATE``,
    10/min). Every try counts, right or wrong, so the answer cannot be used to guess a code."""

    scope = "chassis_claim_user"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        if not getattr(request.user, "is_authenticated", False):
            return None
        return self.cache_format % {"scope": self.scope, "ident": str(request.user.pk)}


class ChassisLookupIPThrottle(_ChassisLookupRate):
    """The same check per address, so many accounts from one place share the limit."""

    scope = "chassis_claim_ip"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


def _saved_nid_hashes(request: Any, pk: Any) -> set[str]:
    """The NID hashes of the drivers already saved on the citizen's own draft. Since X2.1 the
    browser gets a saved NID back in full and sends it again with every save of the step; an
    unchanged NID tests nothing new, so it is not counted (ADR-X17 stays true)."""
    from apps.workflow.models import Application

    user = getattr(request, "user", None)
    if not pk or not getattr(user, "pk", None):
        return set()
    app = Application.objects.filter(pk=pk, created_by=user).only("form_data").first()
    drivers = ((app.form_data or {}).get("drivers") or {}) if app else {}
    rows = drivers.get("drivers") if isinstance(drivers, dict) else None
    out: set[str] = set()
    for entry in rows or []:
        person = entry.get("person") if isinstance(entry, dict) else None
        if isinstance(person, dict) and person.get("nid_hash"):
            out.add(str(person["nid_hash"]))
    return out


def _sends_a_nid(body: Any, saved: set[str] | None = None) -> bool:
    """True when the body carries a driver NID that is not one already saved on the draft."""
    from apps.core import pii

    drivers = body.get("drivers") if hasattr(body, "get") else None
    if not isinstance(drivers, list):
        return False
    for entry in drivers:
        person = entry.get("person") if isinstance(entry, dict) else None
        nid = person.get("nid") if isinstance(person, dict) else None
        if not nid:
            continue
        if not saved:
            return True
        try:
            if pii.nid_hash(pii.normalise_nid(str(nid))) not in saved:
                return True
        except ValueError:
            return True
    return False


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
