"""``Idempotency-Key`` for the mobile create calls. A key belongs to one user and one request
body, is claimed before the work starts (so two retries cannot both create), and expires."""

import hashlib
import json
from collections.abc import Callable
from typing import Any

from django.core.cache import cache

from apps.core.exceptions import ConflictError

TTL_SECONDS = 24 * 3600


def run_once[T](
    request: Any,
    kind: str,
    payload: dict[str, Any],
    create: Callable[[], T],
    load: Callable[[str], T | None],
) -> tuple[T, bool]:
    """``(object, replayed)``. ``load`` must look the object up in the caller's own scope."""
    key = request.META.get("HTTP_IDEMPOTENCY_KEY")
    if not key:
        return create(), False
    digest = hashlib.sha256(str(key).encode()).hexdigest()
    cache_key = f"enf:idem:{kind}:{request.user.pk}:{digest}"
    body = json.dumps(payload, sort_keys=True, default=str)
    fingerprint = hashlib.sha256(body.encode()).hexdigest()
    if not cache.add(cache_key, {"body": fingerprint, "id": None}, TTL_SECONDS):
        entry = cache.get(cache_key) or {}
        if entry.get("body") != fingerprint or not entry.get("id"):
            raise ConflictError.from_code("IDEMPOTENCY_CONFLICT")
        found = load(entry["id"])
        if found is None:
            raise ConflictError.from_code("IDEMPOTENCY_CONFLICT")
        return found, True
    try:
        made = create()
    except Exception:
        cache.delete(cache_key)
        raise
    cache.set(cache_key, {"body": fingerprint, "id": str(made.pk)}, TTL_SECONDS)  # type: ignore[attr-defined]
    return made, False
