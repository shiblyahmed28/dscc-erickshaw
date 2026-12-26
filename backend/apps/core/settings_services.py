"""Dated, audited changes of the registry settings (W1.2, ADR-W-008): each change closes the
version in effect on its date and opens a new one (``core.versioning``). The caller (the view)
checks the permission of the key's group; these functions check the value and the date."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from . import appearance, audit, city, settings_registry, settings_store, versioning
from .enums import AuditAction
from .exceptions import BusinessRuleError
from .models import Setting

SETTING_FIELDS = ("code", "value", "owner_org", "effective_from", "effective_to", "reason")


@dataclass(frozen=True)
class Outcome:
    plan: versioning.Plan
    setting: Setting | None  # None for a dry run


#: What a module knows about its own settings beyond their type (registered in its ``ready``).
_checks: dict[str, Callable[[str, Any], None]] = {}


def register_check(keys: Iterable[str], check: Callable[[str, Any], None]) -> None:
    """``check(key, value)`` raises ``SETTING_INVALID`` for a value that cannot be right."""
    _checks.update(dict.fromkeys(keys, check))


def _definition(key: str) -> settings_registry.SettingDef:
    definition = settings_registry.get_def(key)
    if definition is None:
        raise BusinessRuleError.from_code("SETTING_UNKNOWN")
    return definition


def change_setting(
    *,
    actor: Any,
    key: str,
    value: Any,
    effective_from: date | None = None,
    reason: str = "",
    dry_run: bool = False,
    announce: bool = True,
) -> Outcome:
    """Set ``key`` to ``value`` from ``effective_from`` (today by default; never in the past)."""
    definition = _definition(key)
    stored = settings_registry.validate_value(definition, value)
    if key == "CITY_LOGO":  # X2.5: an image the documents can carry, or empty (the bundled logo)
        city.check_logo(stored)
    if key in _checks:
        _checks[key](key, stored)
    today = timezone.localdate()
    start = effective_from or today
    if start < today:
        raise BusinessRuleError.from_code("SETTING_DATE_INVALID")
    reason = (reason or "").strip()
    with transaction.atomic():
        if key in appearance.CHECKED_KEYS:  # X12.1: the default stays one of the styles on offer
            stored = appearance.check(key, stored, start)
        rows = settings_store.ensure_base(key)
        same_day = next((r for r in rows if r.effective_from == start), None)
        if same_day is not None:
            # a version that starts today or later may be corrected; one in effect from an earlier
            # day is replaced by a later start, never edited
            plan = versioning.Plan(
                kind="edit",
                effective_from=start,
                effective_to=same_day.effective_to,
            )
        else:
            plan = versioning.plan_change(rows, start, today)
        if dry_run:
            transaction.set_rollback(True)
            return Outcome(plan, None)
        if same_day is not None:
            before = audit.snapshot(same_day, SETTING_FIELDS)
            same_day.value = stored
            same_day.reason = reason or same_day.reason
            same_day.stamp(actor)
            same_day.save()
            result = same_day
        else:
            current = versioning.containing(rows, start)
            if current is None:  # plan_change already refused this; keep the type checker honest
                raise BusinessRuleError.from_code("VERSION_NO_BASE")
            before = audit.snapshot(current, SETTING_FIELDS)
            old_to = current.effective_to
            current.effective_to = start
            current.stamp(actor)
            current.save()
            result = Setting(
                code=key,
                group=definition.group,
                owner_org=definition.owner,
                value=stored,
                effective_from=start,
                effective_to=old_to,
                reason=reason,
            )
            result.stamp(actor)
            result.save()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="core.setting",
            entity_id=key,
            before=before,
            after={**audit.snapshot(result, SETTING_FIELDS), "plan": plan.as_dict()},
        )
        if announce and key.startswith("CHASSIS_") and start == today:
            _announce_chassis_change(actor, key, before, result)
    return Outcome(plan, result)


def _announce_chassis_change(actor: Any, key: str, before: dict[str, Any], after: Setting) -> None:
    """X16: a chassis protection switch (or the unknown-chassis setting) changed today."""
    from apps.fleet import chassis_policy

    if key in chassis_policy.WATCHED_KEYS and bool(before.get("value")) != bool(after.value):
        chassis_policy.announce_change(
            actor=actor, key=key, before=before.get("value"), after=after.value
        )


def version_dict(row: Setting | None) -> dict[str, Any] | None:
    if row is None:
        return None
    who = row.updated_by
    return {
        "id": str(row.pk),
        "value": row.value,
        "effective_from": row.effective_from.isoformat(),
        "effective_to": row.effective_to.isoformat() if row.effective_to else None,
        "reason": row.reason,
        "changed_by": str(row.updated_by_id) if row.updated_by_id else None,
        # X16: the settings page names who changed a chassis switch last, and when
        "changed_by_name_bn": who.full_name_bn if who else "",
        "changed_by_name_en": who.full_name_en if who else "",
        "changed_at": row.updated_at.isoformat(),
    }


def entries(
    definitions: list[settings_registry.SettingDef], on: date | None = None
) -> list[dict[str, Any]]:
    """``entry`` for many settings with one query (the list page had two per setting: 374 queries,
    1.4 s; X18 T8)."""
    day = on or timezone.localdate()
    by_code: dict[str, list[Any]] = {}
    rows = (
        Setting.objects.filter(code__in=[d.key for d in definitions])
        .select_related("updated_by")
        .order_by("effective_from")
    )
    for r in rows:
        by_code.setdefault(r.code, []).append(r)
    out = []
    for d in definitions:
        versions = by_code.get(d.key, [])
        current = next(
            (
                r
                for r in reversed(versions)
                if r.effective_from <= day and (r.effective_to is None or r.effective_to > day)
            ),
            None,
        )
        upcoming = next((r for r in versions if r.effective_from > day), None)
        out.append(
            {
                **d.as_dict(),
                "value": current.value if current is not None else d.default,
                "current": version_dict(current),
                "next": version_dict(upcoming),
            }
        )
    return out


def entry(definition: settings_registry.SettingDef, on: date | None = None) -> dict[str, Any]:
    """One registry setting with the version in effect and the next scheduled one."""
    current = settings_store.row(definition.key, on)
    return {
        **definition.as_dict(),
        "value": current.value if current is not None else definition.default,
        "current": version_dict(current),
        "next": version_dict(settings_store.upcoming(definition.key, on)),
    }
