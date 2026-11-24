from django.conf import settings

from .base import NidCheck, NidChecker, NidServiceUnavailable, NidVerification, NidVerifier
from .mock import MockNidPortalChecker, MockNidVerifier

MODES = ("off", "manual", "api")


def get_verifier() -> NidVerifier:
    """The adapter for ``NID_VERIFY_MODE=api`` (the mock until the real service, P9.2)."""
    return MockNidVerifier()


def check_provider() -> str:
    """``mock`` or ``off`` (the "Verify NID" check of R3.3)."""
    provider = str(settings.NID_VERIFY_PROVIDER).lower()
    return provider if provider in ("mock", "off") else "off"


def get_checker() -> NidChecker:
    return MockNidPortalChecker()


def verify_mode() -> str:
    mode = str(settings.NID_VERIFY_MODE).lower()
    return mode if mode in MODES else "manual"


__all__ = [
    "MODES",
    "NidCheck",
    "NidChecker",
    "NidServiceUnavailable",
    "NidVerification",
    "NidVerifier",
    "check_provider",
    "get_checker",
    "get_verifier",
    "verify_mode",
]
