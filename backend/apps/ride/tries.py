"""Counters of an hour for the steps of the app (RD1.2): how often a step was tried for a mobile, a
licence or an e-rickshaw, and a lock after too many wrong answers. Keys are hashed: no number of a
person is ever a cache key."""

import hashlib
from contextlib import suppress

from django.conf import settings
from django.core.cache import cache

from apps.core.exceptions import BusinessRuleError


def _key(kind: str, what: object) -> str:
    return f"ride:tries:{kind}:{hashlib.sha256(str(what).encode()).hexdigest()[:32]}"


def attempt(kind: str, *whats: object) -> None:
    """Counts one try for each of these, then refuses when any had its five within the hour.
    Counting comes first, so parallel requests cannot all pass. ``forgive`` a try that was right."""
    if max(_up(_key(kind, w)) for w in whats) > settings.RIDE_STEP_TRIES:
        raise BusinessRuleError.from_code("RIDE_STEP_LOCKED")


def within(kind: str, most: int, what: object, seconds: int) -> bool:
    """Counts one and says whether it is still within ``most`` in this time."""
    return _up(_key(kind, what), seconds) <= most


def _up(key: str, seconds: int | None = None) -> int:
    ttl = seconds or settings.RIDE_STEP_LOCK_SECONDS
    cache.add(key, 0, ttl)
    try:
        return int(cache.incr(key))
    except ValueError:  # it ended between the two calls
        cache.set(key, 1, ttl)
        return 1


def forgive(kind: str, *whats: object) -> None:
    for what in whats:
        with suppress(ValueError):  # it ended in the meantime
            cache.decr(_key(kind, what))


def clear(kind: str, *whats: object) -> None:
    cache.delete_many([_key(kind, w) for w in whats])
