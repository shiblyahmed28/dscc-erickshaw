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
