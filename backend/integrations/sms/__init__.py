"""SMS adapter (ARCHITECTURE.md §6): the mock until a provider is chosen."""

from .base import SmsSender
from .mock import MockSmsSender


def get_sender() -> SmsSender:
    return MockSmsSender()


__all__ = ["MockSmsSender", "SmsSender", "get_sender"]
