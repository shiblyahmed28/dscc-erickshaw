"""OSRM over HTTP, on DSCC's own server (compose profile ``ride``)."""

from __future__ import annotations

from typing import Any

import requests

from .base import Route, RoutingDown, RoutingUnavailable

TIMEOUT_SECONDS = 2


class OsrmRouter:
    def __init__(self, url: str) -> None:
        self._url = url.rstrip("/")

    def _get(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        try:
            response = requests.get(f"{self._url}{path}", params=params, timeout=TIMEOUT_SECONDS)
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise RoutingDown(type(exc).__name__) from None
        if response.status_code != 200 or not isinstance(data, dict) or data.get("code") != "Ok":
            raise RoutingUnavailable(f"HTTP {response.status_code}")
        return data

    def route(self, start: tuple[float, float], end: tuple[float, float]) -> Route:
        pair = f"{start[0]:.6f},{start[1]:.6f};{end[0]:.6f},{end[1]:.6f}"
        data = self._get(f"/route/v1/driving/{pair}", {"overview": "false"})
        try:
            best = data["routes"][0]
            return Route(round(float(best["distance"])), round(float(best["duration"])))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise RoutingUnavailable("no route in the answer") from exc

    def street(self, point: tuple[float, float]) -> str:
        data = self._get(f"/nearest/v1/driving/{point[0]:.6f},{point[1]:.6f}", {"number": "1"})
        try:
            return str(data["waypoints"][0].get("name") or "")
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise RoutingUnavailable("no street in the answer") from exc
