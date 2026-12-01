"""The national hub over HTTP (X2.6): ``POST {HUB_URL}/api/v1/hub/report/`` and
``/api/v1/hub/totals/`` with this city's key in ``X-API-Key``. The hash travels in the JSON body
only, never in a URL; errors name the HTTP status or the exception type, never the hash."""

from __future__ import annotations

from typing import Any

import requests
from django.conf import settings

from .base import HubUnavailable, Totals


class HttpInterCcRegistry:
    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        url = f"{str(settings.HUB_URL).rstrip('/')}/api/v1/hub/{path}/"
        try:
            response = requests.post(
                url,
                json=body,
                headers={"X-API-Key": settings.HUB_API_KEY},
                timeout=float(settings.HUB_TIMEOUT_SECONDS),
            )
        except requests.RequestException as exc:
            raise HubUnavailable(type(exc).__name__) from exc
        if response.status_code != 200:
            raise HubUnavailable(f"HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise HubUnavailable("not JSON") from exc
        if not isinstance(data, dict):
            raise HubUnavailable("not an object")
        return data

    def totals(self, nid_hash: str) -> Totals:
        data = self._post("totals", {"nid_hash": nid_hash})
        raw = data.get("totals")
        if not isinstance(raw, dict):
            raise HubUnavailable("no totals")
        out: Totals = {}
        try:
            for kind, cities in raw.items():
                out[str(kind)] = {str(city): int(n) for city, n in dict(cities).items() if int(n)}
        except (TypeError, ValueError) as exc:
            raise HubUnavailable("bad totals") from exc
        return out

    def report(self, *, city: str, nid_hash: str, kind: str, count: int) -> None:
        self._post("report", {"city": city, "nid_hash": nid_hash, "kind": kind, "count": count})
