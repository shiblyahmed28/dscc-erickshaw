"""The routing contract: a road distance between two points, and the street at a point. Another
routing server needs one more adapter and nothing else (hard rule 10)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class RoutingUnavailable(Exception):
    """No answer that can be used. The message holds the kind of fault, never a location."""


class RoutingDown(RoutingUnavailable):
    """The server did not answer at all (not only: it knows no route)."""


@dataclass(frozen=True)
class Route:
    distance_m: int
    duration_s: int


class Router(Protocol):
    def route(self, start: tuple[float, float], end: tuple[float, float]) -> Route:
        """The way from ``start`` to ``end``, both (longitude, latitude)."""
        ...

    def street(self, point: tuple[float, float]) -> str:
        """The name of the nearest street; empty when it has none."""
        ...
