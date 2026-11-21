"""Inter-city-corporation registry adapter (ARCHITECTURE.md §6); the mock until P9.3."""

from .base import InterCcRegistry
from .mock import MockInterCcRegistry


def get_registry() -> InterCcRegistry:
    return MockInterCcRegistry()


__all__ = ["InterCcRegistry", "MockInterCcRegistry", "get_registry"]
