"""Inter-city-corporation registry adapter contract (ARCHITECTURE.md §6). Implementations arrive in
P9.3.
"""

from __future__ import annotations

from typing import Protocol


class InterCcRegistry(Protocol):
    def count_registrations(self, nid_hash: str) -> int: ...
