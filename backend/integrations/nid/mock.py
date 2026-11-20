"""Mock NID service for development and tests: NIDs ending in ``0000`` fail, all others pass."""

import time

from django.conf import settings

from .base import NidVerification


class MockNidVerifier:
    def verify(self, nid: str, dob: str, name: str) -> NidVerification:
        delay = float(getattr(settings, "NID_MOCK_DELAY_SECONDS", 0.3))
        if delay > 0:
            time.sleep(delay)  # looks like a network call
        return NidVerification(ok=not nid.endswith("0000"), reference="MOCK")
