"""A 60-second Redis cache for report answers, shared between users with the same scope and
dropped at once when something that changes a number happens (events bump a version key)."""

import hashlib
import time
from collections.abc import Callable
from typing import Any

from django.core.cache import cache

from .scope import DASHBOARD, scope_key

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


def _audience(user: Any) -> str:
    """Everything about a user that shapes an answer: the scope of each page that is cached, and
    whether (and where) the revenue is theirs to read. By the dashboard scope alone, a user
    without revenue was served the revenue another user had just loaded (ADR-X87)."""
    from . import revenue, selectors

    parts = [scope_key(user, code) for code in (DASHBOARD, "page.zone_dashboard", "page.map")]
    if selectors.can_see_revenue(user):
        parts.append("revenue:" + scope_key(user, revenue.revenue_permission(user)))
    return "|".join(parts)


def cached(user: Any, endpoint: str, params: str, compute: Callable[[], Any]) -> Any:
    raw = f"{version()}|{endpoint}|{_audience(user)}|{params}"
    key = "reports:" + hashlib.sha256(raw.encode()).hexdigest()[:40]
    hit = cache.get(key)
    if hit is not None:
        return hit
    value = compute()
    cache.set(key, value, TTL_SECONDS)
    return value
