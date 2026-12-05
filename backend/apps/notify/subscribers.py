"""One asynchronous subscriber per catalogued event code; the rules decide what, if anything, is
sent. An event without an active rule costs one query and does nothing."""

import logging
from collections.abc import Callable
from typing import Any

from apps.core import events

from . import catalogue, services

logger = logging.getLogger(__name__)

HANDLERS: dict[str, Callable[..., None]] = {}


def _make(code: str) -> Callable[..., None]:
    def handle(*, code: str, payload: dict[str, Any], log_id: int) -> None:
        services.handle_event(log_id)

    handle.__qualname__ = f"notify.handle[{code}]"
    return handle


def _provider_fault(*, code: str, payload: dict[str, Any], log_id: int) -> None:
    """X8.2: the real gateway refused our messages. The administrators are told in the app (the
    rule does that) and the operator's mailbox gets one e-mail, so a broken key is noticed even
    when nobody is looking at the portal."""
    services.handle_event(log_id)
    try:
        services.alert_provider_fault(payload)
    except Exception:
        logger.exception("could not send the SMS provider-fault alert")


def register() -> None:
    for code in catalogue.codes():
        if code not in HANDLERS:
            HANDLERS[code] = _make(code)
        events.subscriber(code, asynchronous=True)(HANDLERS[code])
    # X8.2: the provider fault needs the alert by e-mail as well, so it has its own handler
    if "sms.provider_fault" in HANDLERS:
        events.unregister("sms.provider_fault", HANDLERS["sms.provider_fault"])
        HANDLERS["sms.provider_fault"] = _provider_fault
        events.subscriber("sms.provider_fault", asynchronous=True)(HANDLERS["sms.provider_fault"])


def unregister() -> None:
    """Switch the subscribers off (tests)."""
    for code, handler in HANDLERS.items():
        events.unregister(code, handler)
