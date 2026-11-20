from django.conf import settings

from .base import NidVerification, NidVerifier
from .mock import MockNidVerifier

MODES = ("off", "manual", "api")


def get_verifier() -> NidVerifier:
    """The adapter for ``NID_VERIFY_MODE=api`` (the mock until the real service, P9.2)."""
    return MockNidVerifier()


def verify_mode() -> str:
    mode = str(settings.NID_VERIFY_MODE).lower()
    return mode if mode in MODES else "manual"


__all__ = ["MODES", "NidVerification", "NidVerifier", "get_verifier", "verify_mode"]
