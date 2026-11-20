"""Read regulated values: ``rules.get("REG_VALIDITY_YEARS")`` (AGENTS.md §5.1, ADR-006).

Values are effective-dated rows in ``core_regulatory_rule``. Lookups are cached per
``(code, date)`` for 10 minutes; any save or delete of a rule bumps a cache version so edits take
effect immediately (a signal is fine here: it is infrastructure, not business logic).
"""

import time
from datetime import date
from typing import Any, NamedTuple

from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.db.models import Q
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import RegulatoryRule

CACHE_SECONDS = 600
_VERSION_KEY = "rules:version"
_MISSING = object()


class NidLimit(NamedTuple):
    limit: int
    mode: str  # "WARN" or "BLOCK"


def _version() -> int:
    version = cache.get(_VERSION_KEY)
    if version is None:
        version = time.time_ns()
        cache.set(_VERSION_KEY, version, None)
    return int(version)


def bump_version() -> None:
    """Invalidate every cached rule lookup."""
    cache.set(_VERSION_KEY, time.time_ns(), None)


@receiver([post_save, post_delete], sender=RegulatoryRule)
def _rule_changed(sender: Any, **kwargs: Any) -> None:
    bump_version()


def get(code: str, on: date | None = None) -> Any:
    """Value of the rule version effective on ``on`` (default: today in Asia/Dhaka)."""
    on = on or timezone.localdate()
    key = f"rules:{_version()}:{code}:{on.isoformat()}"
    cached = cache.get(key, _MISSING)
    if cached is not _MISSING:
        return cached
    rule = (
        RegulatoryRule.objects.filter(code=code, effective_from__lte=on)
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=on))
        .order_by("-effective_from")
        .first()
    )
    if rule is None:
        raise ImproperlyConfigured(f"No regulatory rule {code!r} is effective on {on}.")
    cache.set(key, rule.value, CACHE_SECONDS)
    return rule.value


def int_(code: str, on: date | None = None) -> int:
    value = get(code, on)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ImproperlyConfigured(f"Rule {code!r} is not an integer: {value!r}")
    return value


def bool_(code: str, on: date | None = None) -> bool:
    value = get(code, on)
    if not isinstance(value, bool):
        raise ImproperlyConfigured(f"Rule {code!r} is not a boolean: {value!r}")
    return value


def nid_limit(on: date | None = None) -> NidLimit:
    """Per-NID registration limit and its mode (``MAX_REG_PER_NID``)."""
    value = get("MAX_REG_PER_NID", on)
    return NidLimit(limit=int(value["limit"]), mode=str(value["mode"]))
