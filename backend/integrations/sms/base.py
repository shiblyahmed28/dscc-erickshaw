"""SMS adapter contract (ARCHITECTURE.md §6, W2.2): ``send(to, text, sender)``.

``to`` is the international number (``+8801XXXXXXXXX``), ``text`` the finished message and
``sender`` the masked sender name (the ``SMS_SENDER_NAME`` setting, "DSCC" by default). A provider
that is not set up raises ``NotConfigured``; the caller then keeps the message and retries."""

from __future__ import annotations

from typing import Protocol


class NotConfigured(RuntimeError):
    """The provider has no credentials or is not wired yet."""


class SmsSender(Protocol):
    def send(self, to: str, text: str, sender: str) -> None: ...
