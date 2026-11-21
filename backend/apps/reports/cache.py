"""A 60-second Redis cache for report answers, shared between users with the same scope and
dropped at once when something that changes a number happens (events bump a version key)."""

import hashlib
import time
from collections.abc import Callable
from typing import Any

from django.core.cache import cache

from .scope import scope_key

TTL_SECONDS = 60
_VERSION = "reports:version"
# events that change a reported number
INVALIDATING = (
    "registration.issued",
    "registration.cancelled",
    "registration.transferred",
    "registration.suspended",
    "registration.reinstated",
    "application.submitted",
    "application.approved",
    "application.rejected",
    "invoice.paid",
    "invoice.cancelled",
    "scan.recorded",
    "renewal.overdue",
    "fitness.expired",
)


def version() -> int:
    v = cache.get(_VERSION)
    if v is None:
        v = time.time_ns()
        cache.set(_VERSION, v, None)
    return int(v)


def invalidate() -> None:
    cache.set(_VERSION, time.time_ns(), None)


def cached(user: Any, endpoint: str, params: str, compute: Callable[[], Any]) -> Any:
    raw = f"{version()}|{endpoint}|{scope_key(user)}|{params}"
    key = "reports:" + hashlib.sha256(raw.encode()).hexdigest()[:40]
    hit = cache.get(key)
    if hit is not None:
        return hit
    value = compute()
    cache.set(key, value, TTL_SECONDS)
    return value
