"""Counter cash and bank deposit: there is no provider, so there is nothing to redirect to and
nothing to query. The finance services record these payments directly (cash is SUCCESS at once;
a bank slip waits PENDING until a tax officer verifies it)."""

from decimal import Decimal
from typing import Any

from .base import (
    CallbackResult,
    ChannelNotAvailable,
    InitiateResult,
    QueryResult,
    ReturnResult,
)


class ManualGateway:
    def __init__(self, channel: str) -> None:
        self.channel = channel

    def initiate(self, invoice: Any, **kwargs: Any) -> InitiateResult:
        raise ChannelNotAvailable(f"{self.channel} is recorded by staff, not paid online")

    def handle_return(self, params: dict[str, Any]) -> ReturnResult:
        raise ChannelNotAvailable(f"{self.channel} has no return page")

    def verify_callback(self, body: dict[str, Any], headers: dict[str, str]) -> CallbackResult:
        return CallbackResult(valid=False)

    def query(self, payment: Any) -> QueryResult:
        """What staff already recorded: SUCCESS once verified, else PENDING (a bank slip)."""
        status = "SUCCESS" if payment.status in ("SUCCESS", "REVERSED") else "PENDING"
        return QueryResult(
            status=status,
            gateway_txn_id=payment.gateway_txn_id,
            amount=Decimal(payment.amount),
            merchant_ref=payment.payment_no,
        )

    def refund(self, payment: Any, amount: Decimal, reason: str) -> Any:
        raise NotImplementedError("refunds arrive in P4.3")
