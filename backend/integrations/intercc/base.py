"""The national NID hub contract (X2.6, ADR-X29; ARCHITECTURE.md §6).

Every city corporation reports, per NID hash and kind, how many it holds; any city can ask for the
totals of one hash. Only the hash (HMAC-SHA256 with the national pepper, never the NID itself), a
kind code, a count and the city code are exchanged: never a name, a date of birth or an address.
"""

from __future__ import annotations

from typing import Protocol

# kind code -> city code -> count
Totals = dict[str, dict[str, int]]


class HubUnavailable(Exception):
    """The hub could not be reached or answered badly. The message never holds a hash or a NID."""


class InterCcRegistry(Protocol):
    def totals(self, nid_hash: str) -> Totals: ...

    def report(self, *, city: str, nid_hash: str, kind: str, count: int) -> None: ...
