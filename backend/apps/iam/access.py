"""Cache versions for effective access (docs/RBAC.md §7: role changes apply within 60 s).

The resolved access of a user is cached under a key that contains a per-user version and a global
version. Services bump the per-user version when that user's assignments change and the global
version when a role, a role's permissions or the catalogue change, so the next request recomputes.
"""

import time
import uuid

from django.core.cache import cache

_GLOBAL_KEY = "iam:access:global"


def _user_key(user_id: uuid.UUID | str) -> str:
    return f"iam:access:user:{user_id}"


def _get_or_init(key: str) -> int:
    value = cache.get(key)
    if value is None:
        value = time.time_ns()
        cache.set(key, value, None)
    return int(value)


def global_version() -> int:
    return _get_or_init(_GLOBAL_KEY)


def user_version(user_id: uuid.UUID | str) -> int:
    return _get_or_init(_user_key(user_id))


def bump_global_version() -> None:
    cache.set(_GLOBAL_KEY, time.time_ns(), None)


def bump_user_version(user_id: uuid.UUID | str) -> None:
    cache.set(_user_key(user_id), time.time_ns(), None)


def cache_key(user_id: uuid.UUID | str) -> str:
    return f"iam:access:{user_id}:{user_version(user_id)}:{global_version()}"
