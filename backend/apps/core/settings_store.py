"""Reading and (for the structured settings) writing versioned settings (W1.2, ADR-W-008).

* ``get_value(code, on=None, default=None)``: the value in effect on a date (today by default); the
  registry default when the key has no row yet.
* ``row(code, on=None)``: the version in effect, or ``None``. A drop-in for the old
  ``Setting.objects.filter(code=...).first()`` of the structured settings (number format, plate,
  card, signatory, BIN, chassis fields).
* ``save_current(code, value, group=..., ...)``: the structured settings' own editors save "the
  value from now on": a version that started today is updated in place, otherwise the version in
  effect is closed and a new one starts today. The audited, dated change of a registry setting is
  ``settings_services.change_setting``.
"""

from datetime import date
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from . import settings_registry, versioning
from .exceptions import BusinessRuleError
from .models import SETTING_BASE_DATE, Setting


def _day(on: date | None) -> date:
    return on or timezone.localdate()


def _in_force(code: str, on: date | None) -> QuerySet[Setting]:
    day = _day(on)
    return (
        Setting.objects.filter(code=code, effective_from__lte=day)
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=day))
        .order_by("-effective_from")
    )


def row(code: str, on: date | None = None) -> Setting | None:
    return _in_force(code, on).select_related("updated_by").first()


def get_value(code: str, on: date | None = None, default: Any = None) -> Any:
    # no join to the user table: data migrations read settings while that table is still being
    # built, and a from-zero migrate failed on its newer columns (X18 B-001)
    found = _in_force(code, on).first()
    if found is not None:
        return found.value
    definition = settings_registry.get_def(code)
    return definition.default if definition is not None else default


def upcoming(code: str, on: date | None = None) -> Setting | None:
    """The next scheduled version after ``on`` (today), if any."""
    return (
        Setting.objects.filter(code=code, effective_from__gt=_day(on))
        .order_by("effective_from")
        .first()
    )


def history(code: str) -> list[Setting]:
    return list(Setting.objects.filter(code=code).order_by("-effective_from"))


def owner_of(code: str) -> str:
    definition = settings_registry.get_def(code)
    return definition.owner if definition is not None else "DSCC"


def ensure_base(code: str, *, group: str | None = None, value: Any = None) -> list[Setting]:
    """All versions of ``code`` (locked), creating version 1 from the registry default when none
    exists. Call inside ``transaction.atomic()``."""
    rows = versioning.lock_versions(Setting, code)
    if rows:
        return rows
    definition = settings_registry.get_def(code)
    base = Setting(
        code=code,
        group=group or (definition.group if definition else "misc"),
        owner_org=owner_of(code),
        value=value if value is not None else (definition.default if definition else {}),
        effective_from=SETTING_BASE_DATE,
        reason="initial value",
    )
    try:
        with transaction.atomic():  # a savepoint: two first writers at once must not give a 500
            base.save()
    except IntegrityError:
        return versioning.lock_versions(Setting, code)  # the other writer made version 1 first
    return [base]


def schedule(
    code: str,
    value: Any,
    *,
    start: date,
    group: str,
    base_value: Any,
    owner_org: str | None = None,
    actor: Any = None,
    reason: str = "",
) -> Setting:
    """Make ``value`` the value from ``start`` (a day after today or later): the version in effect
    then is closed and the new one runs until the next scheduled version. ``base_value`` is the
    value in force today, used as version 1 when the setting has no row yet."""
    today = timezone.localdate()
    with transaction.atomic():
        rows = ensure_base(code, group=group, value=base_value)
        same_day = next((r for r in rows if r.effective_from == start), None)
        if same_day is not None and same_day.effective_from > today:
            same_day.value = value  # a version that has not started yet is corrected in place
            same_day.reason = reason or same_day.reason
            if actor is not None:
                same_day.stamp(actor)
            same_day.save()
            return same_day
        versioning.plan_change(rows, start, today)  # refuses a start inside the current version
        current = versioning.containing(rows, start)
        if current is None:
            raise BusinessRuleError.from_code("VERSION_NO_BASE")
        old_to = current.effective_to
        current.effective_to = start
        current.save(update_fields=["effective_to", "updated_at"])
        new = Setting(
            code=code,
            group=group,
            owner_org=owner_org or owner_of(code),
            value=value,
            effective_from=start,
            effective_to=old_to,
            reason=reason,
        )
        if actor is not None:
            new.stamp(actor)
        new.save()
        return new


def save_current(
    code: str,
    value: Any,
    *,
    group: str,
    owner_org: str | None = None,
    actor: Any = None,
    reason: str = "",
) -> Setting:
    """Make ``value`` the value in effect from today (see the module docstring)."""
    today = timezone.localdate()
    with transaction.atomic():
        rows = ensure_base(code, group=group, value=value)
        current = versioning.containing(rows, today) or rows[-1]
        if current.value == value:
            return current
        if current.effective_from >= today:  # started today (or in the future): update in place
            current.value = value
            current.reason = reason or current.reason
            if actor is not None:
                current.stamp(actor)
            current.save()
            return current
        old_to = current.effective_to
        current.effective_to = today
        current.save(update_fields=["effective_to", "updated_at"])
        new = Setting(
            code=code,
            group=group,
            owner_org=owner_org or owner_of(code),
            value=value,
            effective_from=today,
            effective_to=old_to,
            reason=reason,
        )
        if actor is not None:
            new.stamp(actor)
        new.save()
        return new
