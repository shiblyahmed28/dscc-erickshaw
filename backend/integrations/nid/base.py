"""NID verification adapter contract (ARCHITECTURE.md §6). Implementations arrive in P2.1 / P9.3."""

from __future__ import annotations

from typing import Any, Protocol


class NidVerifier(Protocol):
    def verify(self, nid: str, dob: str, name: str) -> Any: ...
