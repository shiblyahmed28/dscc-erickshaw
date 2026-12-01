"""National NID hub adapter (X2.6, ADR-X29): HTTP when ``HUB_ENABLED``, otherwise the in-memory
mock (the default in development and tests)."""

from django.conf import settings

from .base import HubUnavailable, InterCcRegistry, Totals
from .http import HttpInterCcRegistry
from .mock import MockInterCcRegistry


def get_registry() -> InterCcRegistry:
    if getattr(settings, "HUB_ENABLED", False):
        return HttpInterCcRegistry()
    return MockInterCcRegistry()


__all__ = [
    "HttpInterCcRegistry",
    "HubUnavailable",
    "InterCcRegistry",
    "MockInterCcRegistry",
    "Totals",
    "get_registry",
]
