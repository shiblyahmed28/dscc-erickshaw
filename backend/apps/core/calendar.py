"""Working days (docs/BUSINESS_RULES.md §9, ADR-015).

Default week: Sunday-Thursday work, **Friday and Saturday off**. ``core_working_day`` stores only
the exceptions (holidays, special working days). Deadlines such as the 30/7/10 working-day periods
use ``add_working_days`` (AGENTS.md §5.8). Exceptions are cached per year and the cache is
invalidated whenever a row changes.
"""

import time
from datetime import date, timedelta

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import WorkingDay

# date.weekday(): Monday=0 ... Friday=4, Saturday=5. The weekly rule, not a regulated value.
WEEKEND_DAYS = frozenset({4, 5})
CACHE_SECONDS = 3600
_VERSION_KEY = "calendar:version"
_MAX_SCAN_DAYS = 3660  # safety stop if every day were (mis)configured as off


def _version() -> int:
    version = cache.get(_VERSION_KEY)
    if version is None:
        version = time.time_ns()
        cache.set(_VERSION_KEY, version, None)
    return int(version)


def bump_version() -> None:
    cache.set(_VERSION_KEY, time.time_ns(), None)


@receiver([post_save, post_delete], sender=WorkingDay)
def _calendar_changed(sender: object, **kwargs: object) -> None:
    bump_version()


def exceptions_for_year(year: int) -> dict[date, bool]:
    """{date: is_working_day} for the rows of ``year`` (cached)."""
    key = f"calendar:{_version()}:{year}"
    cached = cache.get(key)
    if cached is None:
        cached = {
            row.date: row.is_working_day
            for row in WorkingDay.objects.filter(date__year=year).only("date", "is_working_day")
        }
        cache.set(key, cached, CACHE_SECONDS)
    return dict(cached)


def is_working_day(d: date) -> bool:
    override = exceptions_for_year(d.year).get(d)
    if override is not None:
        return override
    return d.weekday() not in WEEKEND_DAYS


def next_working_day(d: date) -> date:
    """The first working day strictly after ``d``."""
    day = d
    for _ in range(_MAX_SCAN_DAYS):
        day += timedelta(days=1)
        if is_working_day(day):
            return day
    raise RuntimeError(f"No working day found within {_MAX_SCAN_DAYS} days after {d}")


def add_working_days(start: date, n: int) -> date:
    """``start`` plus ``n`` working days; counting starts the next working day.

    ``n == 0`` returns ``start`` when it is a working day, otherwise the next working day.
    """
    if n < 0:
        raise ValueError("n must not be negative")
    if n == 0:
        return start if is_working_day(start) else next_working_day(start)
    day = start
    for _ in range(n):
        day = next_working_day(day)
    return day


def working_days_between(a: date, b: date) -> int:
    """Working days after ``a`` up to and including ``b`` (negative when ``b`` is before ``a``).

    Consistent with ``add_working_days``: ``working_days_between(s, add_working_days(s, n)) == n``.
    """
    if b < a:
        return -working_days_between(b, a)
    return sum(1 for i in range(1, (b - a).days + 1) if is_working_day(a + timedelta(days=i)))
