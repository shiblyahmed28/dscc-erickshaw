"""SMS adapter contract (ARCHITECTURE.md §6). Implementations arrive with notifications (P3.6)."""

from __future__ import annotations

from typing import Protocol


class SmsSender(Protocol):
    def send(self, to: str, text: str, lang: str) -> None: ...
