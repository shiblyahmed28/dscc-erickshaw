"""The mock gateway (``PAYMENT_MODE=mock``, the default in development and demos).

It behaves like a hosted-checkout provider without any merchant account: ``initiate`` returns the
backend's own checkout page; the page's buttons (Success / Fail / Cancel / Delay) record an
outcome on the payment and call back; ``query`` answers from that recorded outcome, so the
service layer exercises the very same callback → query → mark-paid path as a real channel. "Delay"
stays PENDING until ``MOCK_DELAY_SECONDS`` have passed, then the poller's query finds it paid.
"""

import hashlib
import hmac
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from django.conf import settings

from .base import CallbackResult, InitiateResult, QueryResult, ReturnResult

MOCK_DELAY_SECONDS = 60
OUTCOMES = ("SUCCESS", "FAILED", "CANCELLED", "DELAY")


def sign(merchant_ref: str, outcome: str, txn: str) -> str:
    """HMAC over the callback fields with a key derived from the Django secret: only this
    backend's own checkout page can produce a valid mock callback."""
    key = hashlib.sha256(f"mock-gateway|{settings.SECRET_KEY}".encode()).digest()
    return hmac.new(key, f"{merchant_ref}|{outcome}|{txn}".encode(), hashlib.sha256).hexdigest()


class MockGateway:
    def __init__(self, channel: str) -> None:
        self.channel = channel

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
        base = settings.PUBLIC_BASE_URL.rstrip("/")
        return InitiateResult(
            payment_ref=f"MOCK-{merchant_ref}",
            redirect_url=f"{base}/api/v1/finance/mock-gateway/checkout/{merchant_ref}/",
            raw={"mock": True, "amount": str(amount)},
        )

    def handle_return(self, params: dict[str, Any]) -> ReturnResult:
        return ReturnResult(
            merchant_ref=str(params.get("ref", "")),
            outcome=str(params.get("outcome", "UNKNOWN")).upper(),
            gateway_txn_id=params.get("txn") or None,
            raw={k: v for k, v in params.items() if k != "sig"},
        )

    def verify_callback(self, body: dict[str, Any], headers: dict[str, str]) -> CallbackResult:
        ref, outcome, txn = (str(body.get(k, "")) for k in ("ref", "outcome", "txn"))
        ok = bool(ref) and hmac.compare_digest(str(body.get("sig", "")), sign(ref, outcome, txn))
        return CallbackResult(
            valid=ok,
            merchant_ref=ref,
            outcome=outcome.upper() if ok else "UNKNOWN",
            gateway_txn_id=txn or None,
            raw={k: v for k, v in body.items() if k != "sig"},
        )

    def query(self, payment: Any) -> QueryResult:
        state = (payment.raw_response or {}).get("mock", {})
        outcome = state.get("outcome")
        txn = state.get("txn")
        if outcome == "SUCCESS" or (outcome == "DELAY" and self._delay_over(state)):
            return QueryResult(
                status="SUCCESS",
                gateway_txn_id=txn or f"MOCKTXN-{payment.payment_no}",
                amount=Decimal(state.get("amount") or payment.amount),
                currency=state.get("currency", "BDT"),
                merchant_ref=payment.payment_no,
                paid_at=datetime.now(UTC),
                raw={"mock": True, "outcome": outcome},
            )
        status = {"FAILED": "FAILED", "CANCELLED": "CANCELLED"}.get(str(outcome), "PENDING")
        return QueryResult(
            status=status,
            gateway_txn_id=txn,
            merchant_ref=payment.payment_no,
            raw={"mock": True, "outcome": outcome},
        )

    @staticmethod
    def _delay_over(state: dict[str, Any]) -> bool:
        at = state.get("at")
        if not at:
            return False
        started = datetime.fromisoformat(at)
        return (datetime.now(UTC) - started).total_seconds() >= MOCK_DELAY_SECONDS

    def refund(self, payment: Any, amount: Decimal, reason: str) -> Any:
        raise NotImplementedError("refunds arrive in P4.3")
