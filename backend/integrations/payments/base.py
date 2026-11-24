"""Payment gateway adapter contract (ARCHITECTURE.md §6, P4.2).

Every channel sits behind ``PaymentGateway``. The finance services never talk to a provider
directly and never recompute an amount: they pass the invoice balance in and compare the
provider's own figure (``QueryResult``) with it before an invoice is marked paid.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol


class PaymentGatewayError(Exception):
    """A provider call failed (network, bad response). Carries no secret."""


class PaymentDocsRequired(PaymentGatewayError):
    """A real adapter part that must be written from the provider's official documentation
    (``TODO(PAYMENT-DOCS)``). Raised instead of guessing endpoints, fields or signatures."""


class ChannelNotAvailable(PaymentGatewayError):
    """The channel is switched off or has no credentials."""


@dataclass
class InitiateResult:
    payment_ref: str  # the provider's own reference for this attempt, if it gave one
    redirect_url: str | None = None  # where to send the payer (hosted checkout)
    instructions: str | None = None  # text for channels without a redirect (bank deposit)
    gateway_txn_id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ReturnResult:
    """What the browser came back with (never trusted on its own: ``query`` decides)."""

    merchant_ref: str
    outcome: str  # SUCCESS | FAILED | CANCELLED | UNKNOWN
    gateway_txn_id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class CallbackResult:
    valid: bool  # signature / origin checks passed
    merchant_ref: str = ""
    outcome: str = "UNKNOWN"
    gateway_txn_id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class QueryResult:
    """The provider's server-side answer about one payment."""

    status: str  # SUCCESS | FAILED | CANCELLED | PENDING
    gateway_txn_id: str | None = None
    amount: Decimal | None = None
    currency: str = "BDT"
    merchant_ref: str = ""
    paid_at: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)


class PaymentGateway(Protocol):
    channel: str

    def initiate(
        self,
        invoice: Any,
        *,
        amount: Decimal,
        merchant_ref: str,
        return_url: str,
        cancel_url: str,
        payer: Any,
    ) -> InitiateResult: ...

    def handle_return(self, params: dict[str, Any]) -> ReturnResult: ...

    def verify_callback(self, body: dict[str, Any], headers: dict[str, str]) -> CallbackResult: ...

    def query(self, payment: Any) -> QueryResult: ...

    def refund(self, payment: Any, amount: Decimal, reason: str) -> Any:  # P4.3
        ...
