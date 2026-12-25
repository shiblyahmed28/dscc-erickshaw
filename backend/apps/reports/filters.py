"""Report filters: zones, wards, capacity, a period, a module and a status. Every endpoint,
selector and drill-down parses the same query string through ``parse`` so the numbers always
agree."""

import calendar
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from django.utils import timezone

from apps.core.modules import MODULE_CODES

PERIODS = ("today", "7d", "30d", "month", "fy", "custom")
# Bangladesh's financial year runs 1 July to 30 June (BUSINESS_RULES §8 Q11).
FY_START_MONTH = 7


@dataclass(frozen=True)
class Filters:
    op_zones: tuple[str, ...] = ()
    wards: tuple[str, ...] = ()
    capacity: int | None = None
    period: str = "today"
    start: date = field(default_factory=timezone.localdate)
    end: date = field(default_factory=timezone.localdate)
    # X8.1: the module the rows belong to, and their status. Both narrow the rows, and both
    # are part of the filter's identity — the cache key and the echo of the filters.
    module: str = ""
    status: str = ""
    # X16: part of a manufacturer's name (report 18: what the applicant typed, or the maker the
    # chassis was added under)
    maker: str = ""

    def key(self) -> str:
        z = ",".join(sorted(self.op_zones))
        w = ",".join(sorted(self.wards))
        return (
            f"z={z}|w={w}|c={self.capacity}|m={self.module}|s={self.status}|mk={self.maker}"
            f"|{self.start}:{self.end}"
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "op_zone": list(self.op_zones),
            "ward": list(self.wards),
            "capacity": self.capacity,
            "period": self.period,
            "from": self.start.isoformat(),
            "to": self.end.isoformat(),
            "module": self.module,
            "status": self.status,
            "maker": self.maker,
        }

    @property
    def start_dt(self) -> datetime:
        return timezone.make_aware(datetime.combine(self.start, time.min))

    @property
    def end_dt(self) -> datetime:
        """Exclusive end of the period (midnight after ``end``)."""
        return timezone.make_aware(datetime.combine(self.end + timedelta(days=1), time.min))


def fy_start(day: date) -> date:
    year = day.year if day.month >= FY_START_MONTH else day.year - 1
    return date(year, FY_START_MONTH, 1)


def period_bounds(
    period: str, today: date, start: date | None = None, end: date | None = None
) -> tuple[date, date]:
    if period == "today":
        return today, today
    if period == "7d":
        return today - timedelta(days=6), today
    if period == "30d":
        return today - timedelta(days=29), today
    if period == "month":
        return today.replace(day=1), today
    if period == "fy":
        return fy_start(today), today
    if period == "custom" and start and end and start <= end:
        return start, end
    raise ValueError("period")


def _many(params: Mapping[str, Any], key: str) -> tuple[str, ...]:
    getlist = getattr(params, "getlist", None)
    raw = getlist(key) if getlist else [params.get(key)] if params.get(key) else []
    out: list[str] = []
    for item in raw:
        # a stored filter's value is a list (the echo of the filters), a query string's is a
        # string — either may hold comma-separated values
        parts = item if isinstance(item, (list, tuple)) else str(item).split(",")
        out.extend(str(p).strip() for p in parts if p)
    return tuple(out)


def _uuids(values: tuple[str, ...], key: str) -> tuple[str, ...]:
    """The zone's and the ward's **id** — a bad one is a bad request, not a 500.

    The ids are checked here, at the edge, so every caller of ``parse`` gets the same answer:
    the builder never sees a malformed id, so the failure is a 400 (the endpoint's
    ``except ValueError``) instead of a crash inside the report."""
    for value in values:
        try:
            UUID(value)
        except (ValueError, AttributeError, TypeError) as exc:
            raise ValueError(key) from exc
    return values


def parse(params: Mapping[str, Any], today: date | None = None) -> Filters:
    """Filters from a query string. Unknown periods, modules and bad dates raise ``ValueError``."""
    day = today or timezone.localdate()
    period = str(params.get("period") or "today")
    if period not in PERIODS:
        raise ValueError("period")
    start = date.fromisoformat(params["from"]) if params.get("from") else None
    end = date.fromisoformat(params["to"]) if params.get("to") else None
    lo, hi = period_bounds(period, day, start, end)
    capacity = params.get("capacity")
    if capacity not in (None, "", "2", "4", 2, 4):
        raise ValueError("capacity")
    module = str(params.get("module") or "").strip()
    if module and module not in MODULE_CODES:
        raise ValueError("module")
    return Filters(
        op_zones=_uuids(_many(params, "op_zone"), "op_zone"),
        wards=_uuids(_many(params, "ward"), "ward"),
        capacity=int(capacity) if capacity else None,
        period=period,
        start=lo,
        end=hi,
        module=module,
        status=str(params.get("status") or "").strip(),
        maker=str(params.get("maker") or "").strip()[:150],
    )


def month_days(day: date) -> int:
    return calendar.monthrange(day.year, day.month)[1]
