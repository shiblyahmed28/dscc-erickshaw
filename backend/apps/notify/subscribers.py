"""One asynchronous subscriber per catalogued event code; the rules decide what, if anything, is
sent. An event without an active rule costs one query and does nothing."""

from collections.abc import Callable
from typing import Any

from apps.core import events

from . import catalogue, services

HANDLERS: dict[str, Callable[..., None]] = {}


def _make(code: str) -> Callable[..., None]:
    def handle(*, code: str, payload: dict[str, Any], log_id: int) -> None:
        services.handle_event(log_id)

    handle.__qualname__ = f"notify.handle[{code}]"
    return handle


def register() -> None:
    for code in catalogue.codes():
        if code not in HANDLERS:
            HANDLERS[code] = _make(code)
        events.subscriber(code, asynchronous=True)(HANDLERS[code])


def unregister() -> None:
    """Switch the subscribers off (tests)."""
    for code, handler in HANDLERS.items():
        events.unregister(code, handler)
