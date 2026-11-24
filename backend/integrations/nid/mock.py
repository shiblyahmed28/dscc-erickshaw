"""Mock NID service for development and tests: NIDs ending in ``0000`` fail, all others pass."""

import time

import requests
from django.conf import settings

from .base import NidCheck, NidServiceUnavailable, NidVerification


class MockNidVerifier:
    def verify(self, nid: str, dob: str, name: str) -> NidVerification:
        delay = float(getattr(settings, "NID_MOCK_DELAY_SECONDS", 0.3))
        if delay > 0:
            time.sleep(delay)  # looks like a network call
        return NidVerification(ok=not nid.endswith("0000"), reference="MOCK")


class MockNidPortalChecker:
    """Calls the separate mock NID portal (``nidmock/``, ``POST /api/v1/verify/``). The NID goes in
    the request body only: never in a URL, a log line or an error message."""

    provider = "mock"

    def check(self, nid: str, fields: dict[str, str]) -> NidCheck:
        url = f"{str(settings.NIDMOCK_URL).rstrip('/')}/api/v1/verify/"
        try:
            response = requests.post(
                url,
                json={"nid": nid, **{k: v for k, v in fields.items() if v}},
                headers={"X-API-Key": settings.NIDMOCK_API_KEY},
                timeout=float(settings.NIDMOCK_TIMEOUT_SECONDS),
            )
            if response.status_code != 200:
                raise NidServiceUnavailable(f"HTTP {response.status_code}")
            body = response.json()
            result = str(body["result"])
        except NidServiceUnavailable:
            raise
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            raise NidServiceUnavailable(type(exc).__name__) from exc
        if result not in ("VERIFIED", "PARTIAL", "NOT_FOUND", "BLOCKED"):
            raise NidServiceUnavailable("unknown result")
        return NidCheck(
            result=result,
            matched=tuple(str(m) for m in body.get("matched", [])),
            mismatched=tuple({k: str(v) for k, v in m.items()} for m in body.get("mismatched", [])),
            checked_at=str(body.get("checked_at", "")),
            provider=self.provider,
        )
