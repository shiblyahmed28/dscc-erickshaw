"""Payment gateway adapter contract (ARCHITECTURE.md §6). Implementations arrive in P4.2."""

from __future__ import annotations

from typing import Any, Protocol


class PaymentGateway(Protocol):
    channel: str

    def initiate(self, invoice: Any, *, return_url: str) -> Any: ...

    def verify_callback(self, request_data: dict[str, Any], headers: dict[str, str]) -> Any: ...

    def query(self, payment: Any) -> Any: ...
