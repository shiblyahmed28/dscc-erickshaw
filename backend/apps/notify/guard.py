"""Gmail rate guard: counters in Redis (the Django cache) per minute and per day. A message that
would exceed a cap is not sent: it stays QUEUED with ``next_attempt_at`` set to when the window
opens again (docs/SECURITY.md §2: Gmail free accounts stop at ~500 mails a day). The day cap does
not apply when ``EMAIL_MODE`` is ``mailpit`` (the local test inbox, refused in production): no
Gmail account is behind it, and a day of test runs must not hold mail back until midnight. Every
other mode keeps both caps."""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.core import events

logger = logging.getLogger(__name__)
NEAR_CAP = 0.9


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    retry_at: datetime | None = None


def _take(key: str, cap: int, ttl: int) -> bool:
    """Count one use of ``key``; False (and nothing counted) when the cap is already reached."""
    cache.add(key, 0, ttl)
    used = cache.incr(key)
    if used > cap:
        cache.decr(key)
        return False
    return True


def allow_email() -> Verdict:
    """May one more email go out now? Minute cap first, then the day cap."""
    now = timezone.localtime()
    per_minute = int(settings.EMAIL_MAX_PER_MINUTE)
    per_day = int(settings.EMAIL_MAX_PER_DAY)
    minute_key = f"notify:email:min:{now:%Y%m%d%H%M}"
    day_key = f"notify:email:day:{now:%Y%m%d}"
    if not _take(minute_key, per_minute, 120):
        return Verdict(False, now.replace(second=0, microsecond=0) + timedelta(minutes=1))
    if settings.EMAIL_MODE == "mailpit":
        return Verdict(True)
    if not _take(day_key, per_day, 2 * 86400):
        cache.decr(minute_key)  # nothing was sent: give the minute slot back
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=1, second=0, microsecond=0)
        return Verdict(False, tomorrow)
    used = int(cache.get(day_key, 0))
    if used >= per_day * NEAR_CAP and cache.add(f"notify:cap-warned:{now:%Y%m%d}", 1, 2 * 86400):
        logger.warning("email daily cap is near: %s of %s", used, per_day)
        events.emit("notify.daily_cap_near", payload={"sent": used, "cap": per_day})
    return Verdict(True)


def sent_today() -> int:
    return int(cache.get(f"notify:email:day:{timezone.localtime():%Y%m%d}", 0))
