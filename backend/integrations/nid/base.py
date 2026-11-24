"""NID verification adapter contract (ARCHITECTURE.md §6).

The mode is chosen by ``settings.NID_VERIFY_MODE``: ``off`` and ``manual`` need no adapter (the
person service handles them); ``api`` uses the verifier returned by ``get_verifier()``. Real
Election Commission access arrives in P9.2; until then ``api`` means the mock.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class NidVerification:
    """Outcome of an NID check. ``reference`` is the provider's id for the check (never an NID)."""

    ok: bool
    reference: str = ""


class NidVerifier(Protocol):
    def verify(self, nid: str, dob: str, name: str) -> NidVerification: ...


class NidServiceUnavailable(Exception):
    """The NID service did not answer in time or answered nonsense. Nothing is recorded."""


@dataclass(frozen=True)
class NidCheck:
    """What the portal said (R3.3). ``result`` is VERIFIED, PARTIAL, NOT_FOUND or BLOCKED;
    ``mismatched`` is ``[{field, submitted, on_record}]`` (shown once, never stored)."""

    result: str
    matched: tuple[str, ...] = ()
    mismatched: tuple[dict[str, str], ...] = ()
    checked_at: str = ""
    provider: str = "mock"


class NidChecker(Protocol):
    def check(self, nid: str, fields: dict[str, str]) -> NidCheck: ...
