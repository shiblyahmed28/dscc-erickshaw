"""Fee lookup: the only place amounts are read (AGENTS.md §5.1, hard rule 7: money is Decimal).

``get_fee("REG_4P", on=date)`` returns the amount of the version effective on that date. Lookups are
cached per ``(code, date)``; any save or delete of a fee type bumps a version key so edits apply at
once (infrastructure signal, like ``core.rules``).
"""

import time
from datetime import date
from decimal import Decimal
from typing import Any, NamedTuple

from django.core.cache import cache
from django.db.models import Q
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError

from .enums import CAPACITIES, CAPACITY_OF, RETIRED_FEES, FeeCode
from .models import FeeType

CACHE_SECONDS = 600
_VERSION_KEY = "fees:version"
_MISSING = object()


class FeeQuote(NamedTuple):
    code: str
    amount: Decimal
    fee_type_id: Any
    gazette_ref: str


def _version() -> int:
    version = cache.get(_VERSION_KEY)
    if version is None:
        version = time.time_ns()
        cache.set(_VERSION_KEY, version, None)
    return int(version)


def bump_version() -> None:
    cache.set(_VERSION_KEY, time.time_ns(), None)


@receiver([post_save, post_delete], sender=FeeType)
def _fee_changed(sender: Any, **kwargs: Any) -> None:
    bump_version()


def _not_configured(code: str) -> BusinessRuleError:
    return BusinessRuleError.from_code("FEE_NOT_CONFIGURED", code=code)


def get_fee(code: str, *, on: date | None = None, capacity: int | None = None) -> FeeQuote:
    """Fee for ``code`` on ``on`` (default: today in Asia/Dhaka).

    Raises ``BusinessRuleError("FEE_NOT_CONFIGURED")`` when no version is effective or the fee is
    inactive (not decided yet, cannot be billed). For capacity-specific codes a given ``capacity``
    must match the code (``FEE_CAPACITY_INVALID`` otherwise).
    """
    if code not in FeeCode.values or code in RETIRED_FEES:
        raise _not_configured(code)
    expected = CAPACITY_OF.get(code)
    if capacity is not None and expected is not None and capacity != expected:
        raise BusinessRuleError.from_code("FEE_CAPACITY_INVALID")
    on = on or timezone.localdate()
    key = f"fees:{_version()}:{code}:{on.isoformat()}"
    cached = cache.get(key, _MISSING)
    if cached is _MISSING:
        row = (
            FeeType.objects.filter(code=code, effective_from__lte=on)
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=on))
            .order_by("-effective_from")
            .first()
        )
        cached = (
            None
            if row is None
            else (str(row.amount), str(row.pk), row.gazette_ref, bool(row.is_active))
        )
        cache.set(key, cached, CACHE_SECONDS)
    if cached is None or not cached[3]:
        raise _not_configured(code)
    amount, pk, ref, _active = cached
    return FeeQuote(code=code, amount=Decimal(amount), fee_type_id=pk, gazette_ref=ref)


def _by_capacity(prefix: str, capacity: int) -> FeeCode:
    if capacity not in CAPACITIES:
        raise BusinessRuleError.from_code("FEE_CAPACITY_INVALID")
    return FeeCode(f"{prefix}_{capacity}P")


def fee_for_registration(capacity: int, on: date | None = None) -> FeeQuote:
    return get_fee(_by_capacity("REG", capacity), on=on)


def fee_for_renewal(capacity: int, on: date | None = None) -> FeeQuote:
    return get_fee(_by_capacity("RENEW", capacity), on=on)
