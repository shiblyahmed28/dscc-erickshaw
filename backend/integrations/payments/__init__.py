"""Payment gateways by channel (ARCHITECTURE.md §6): the mock in development, real adapters only
when enabled with credentials, manual recording for the counter and bank deposits."""

from typing import Any

from django.conf import settings

from .base import (
    CallbackResult,
    ChannelNotAvailable,
    InitiateResult,
    PaymentDocsRequired,
    PaymentGateway,
    PaymentGatewayError,
    QueryResult,
    ReturnResult,
)
from .bkash import BkashGateway
from .manual import ManualGateway
from .mock import MockGateway
from .nagad import NagadGateway
from .rocket import RocketGateway
from .sslcommerz import SslcommerzGateway

ONLINE = (
    "BKASH",
    "NAGAD",
    "ROCKET",
    "SSLCOMMERZ",
    # W3.1: more buttons; each is the labelled mock until its real adapter exists (phase I)
    "EKPAY",
    "JANATA",
    "DHAKA_BANK",
    "BRAC",
    "MTB",
    "COMMUNITY",
    "SHIMANTO",
    "DBBL_NEXUS",
)
_REAL = {
    "BKASH": BkashGateway,
    "NAGAD": NagadGateway,
    "ROCKET": RocketGateway,
    "SSLCOMMERZ": SslcommerzGateway,
}


def get_gateway(channel: str) -> Any:
    """The gateway for ``channel``. In ``PAYMENT_MODE=mock`` every online channel is the mock
    (labelled with its own name); otherwise the real adapter, which refuses unless enabled."""
    if channel in ("COUNTER", "BANK"):
        return ManualGateway(channel)
    if settings.PAYMENT_MODE == "mock" and (channel == "MOCK" or channel in ONLINE):
        return MockGateway(channel)
    if channel == "MOCK":
        raise ChannelNotAvailable("the test payment channel exists only in PAYMENT_MODE=mock")
    if channel in _REAL:
        gateway = _REAL[channel]()
        if not gateway.enabled():
            raise ChannelNotAvailable(f"{channel} is not enabled")
        return gateway
    raise ChannelNotAvailable(f"unknown channel {channel}")


def validate_payment_mode(mode: str, *, allow_mock: bool) -> None:
    """Production must not run the mock gateway (anyone could mark an invoice paid): refuse to
    start unless the operator explicitly allows it for a demo (``PAYMENT_ALLOW_MOCK=true``)."""
    if mode not in ("mock", "live"):
        raise ValueError(f"PAYMENT_MODE must be 'mock' or 'live', not {mode!r}")
    if mode == "mock" and not allow_mock:
        raise ValueError(
            "PAYMENT_MODE=mock lets anyone mark an invoice paid: use PAYMENT_MODE=live, or set "
            "PAYMENT_ALLOW_MOCK=true for a demo install."
        )


def available_online_channels() -> list[str]:
    """The online channels a payer may choose now: all four in mock mode, otherwise the enabled."""
    if settings.PAYMENT_MODE == "mock":
        return list(ONLINE)
    return [c for c in ONLINE if c in _REAL and _REAL[c]().enabled()]


__all__ = [
    "ONLINE",
    "CallbackResult",
    "ChannelNotAvailable",
    "InitiateResult",
    "ManualGateway",
    "MockGateway",
    "PaymentDocsRequired",
    "PaymentGateway",
    "PaymentGatewayError",
    "QueryResult",
    "ReturnResult",
    "available_online_channels",
    "get_gateway",
    "validate_payment_mode",
]
