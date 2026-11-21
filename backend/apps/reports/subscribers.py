"""Event subscribers of reports: only drop the cache (no business logic)."""

from typing import Any

from apps.core import events

from . import cache


def _drop(*, code: str, payload: dict[str, Any], log_id: int, **_: Any) -> None:
    cache.invalidate()


def register() -> None:
    for code in cache.INVALIDATING:
        events.subscriber(code)(_drop)
