"""SMS adapter contract (ARCHITECTURE.md §6, W2.2, X8.2): ``send(to, text, sender)``.

``to`` is the international number (``+8801XXXXXXXXX``), ``text`` the finished message and
``sender`` the masked sender name (the ``SMS_SENDER_NAME`` setting, "DSCC" by default). A provider
that is not set up raises ``NotConfigured``; the caller then keeps the message and retries.

**X8.2:** the contract now answers with a **result** instead of only raising. A provider that
reaches the gateway but is refused (``Wrong username or API-Key``, ``Incorrect phone number``) is
not a programming error and must not be retried forever, so the outcome says which of the three
things happened:

* ``OK`` — the gateway accepted the message ("sent" means the API said so; the provider has no
  delivery report).
* ``PROVIDER_FAULT`` — the gateway is misconfigured or out of credit. Retrying cannot help, so
  the caller stops and alerts the administrator.
* ``PERMANENT`` — this message will never be accepted (a bad number, an empty text). Retrying
  cannot help, so the caller stops without an alert.
* ``RETRY`` — a transient fault (a timeout, a network error, a 5xx). The caller tries again.

``send`` raises only for a programming fault (a missing setting, an unparseable number) — the
caller treats that like ``RETRY``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol


class NotConfigured(RuntimeError):
    """The provider has no credentials or is not wired yet."""


class SmsOutcome(StrEnum):
    """What the provider said about one message."""

    OK = "OK"
    PROVIDER_FAULT = "PROVIDER_FAULT"
    PERMANENT = "PERMANENT"
    RETRY = "RETRY"


class SmsResult:
    """The outcome of one send, with the provider's own words beside it.

    The text is the provider's response (never the request, never the key); it is kept so the
    "SMS log" page can show what the gateway said.
    """

    __slots__ = ("outcome", "text")

    def __init__(self, outcome: SmsOutcome, text: str = "") -> None:
        self.outcome = outcome
        self.text = text

    @property
    def ok(self) -> bool:
        return self.outcome is SmsOutcome.OK

    def __repr__(self) -> str:  # pragma: no cover - a debugging aid
        return f"SmsResult({self.outcome.value}, {self.text!r})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SmsResult):
            return NotImplemented
        return self.outcome is other.outcome and self.text == other.text


class SmsSender(Protocol):
    def send(self, to: str, text: str, sender: str) -> SmsResult: ...
