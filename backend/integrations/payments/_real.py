"""Shared shape of the real provider adapters (P4.2).

DSCC has no merchant accounts yet, and this project never guesses a provider's endpoints, field
names or signature scheme. Each real adapter therefore has its configuration, its enable switch
and its place in the registry, and every request builder / response parser / signature check is
a ``TODO(PAYMENT-DOCS)`` that raises ``PaymentDocsRequired`` until it is written from the
official merchant documentation DSCC receives with its credentials (and covered by contract
tests with recorded sandbox responses, see ``tests/test_payment_contracts.py``). A channel is
offered to payers only when ``PAYMENT_<CHANNEL>_ENABLED=true`` **and** all its credentials are set.
"""

from decimal import Decimal
from typing import Any

from django.conf import settings

from .base import (
    CallbackResult,
    ChannelNotAvailable,
    InitiateResult,
    PaymentDocsRequired,
    QueryResult,
    ReturnResult,
)


class RealGateway:
    channel = ""
    required: tuple[str, ...] = ()  # setting suffixes that must be non-empty (credentials)

    def _setting(self, suffix: str) -> Any:
        return getattr(settings, f"PAYMENT_{self.channel}_{suffix}", "")

    def enabled(self) -> bool:
        flag = bool(self._setting("ENABLED"))
        return flag and all(bool(self._setting(s)) for s in self.required)

    def _need_docs(self, what: str) -> PaymentDocsRequired:
        if not self.enabled():
            return ChannelNotAvailable(f"{self.channel} is not enabled")  # type: ignore[return-value]
        return PaymentDocsRequired(
            f"TODO(PAYMENT-DOCS): {self.channel} {what} must be written from the provider's "
            "official documentation"
        )

    def initiate(
        self,
        invoice: Any,
        *,
        amount: Decimal,
        merchant_ref: str,
        return_url: str,
        cancel_url: str,
        payer: Any,
    ) -> InitiateResult:
        raise self._need_docs("create-payment request")

    def handle_return(self, params: dict[str, Any]) -> ReturnResult:
        raise self._need_docs("return-parameter parsing")

    def verify_callback(self, body: dict[str, Any], headers: dict[str, str]) -> CallbackResult:
        if not self.enabled():
            return CallbackResult(valid=False)
        raise self._need_docs("callback signature verification")

    def query(self, payment: Any) -> QueryResult:
        raise self._need_docs("payment status query")

    def refund(self, payment: Any, amount: Decimal, reason: str) -> Any:
        raise NotImplementedError("refunds arrive in P4.3")
