"""Versioned changes of regulatory rules (ADR-017). Every change is audited as CONFIG_CHANGE with
the reference and the reason; versions in effect are never edited in place."""

from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from . import audit, versioning
from .enums import AuditAction
from .exceptions import BusinessRuleError
from .models import RegulatoryRule
from .permissions import is_super_admin
from .rule_schemas import validate_rule_value

RULE_FIELDS = ("code", "value", "gazette_ref", "effective_from", "effective_to")


@dataclass(frozen=True)
class Outcome:
    plan: versioning.Plan
    rule: RegulatoryRule | None  # None for a dry run or a delete


def require_text(value: str, code: str) -> str:
    value = (value or "").strip()
    if not value:
        raise BusinessRuleError.from_code(code)
    return value


def check_back_dating(actor: Any, plan: versioning.Plan) -> None:
    if plan.back_dated and not is_super_admin(actor):
        raise BusinessRuleError.from_code("VERSION_PAST_LOCKED")


def _snap(rule: RegulatoryRule) -> dict[str, Any]:
    return audit.snapshot(rule, RULE_FIELDS)


def _record(actor: Any, rule: Any, before: Any, after: Any, reason: str, plan: Any) -> None:
    audit.record(
        actor=actor,
        action=AuditAction.CONFIG_CHANGE,
        entity="core.rule",
        entity_id=rule.pk,
        before=before,
        after={**after, "reason": reason, "plan": plan.as_dict()} if after is not None else None,
    )


def preview_rule_change(*, code: str, value: Any, effective_from: date) -> versioning.Plan:
    """What ``change_rule`` would do (no writes, no locks)."""
    validate_rule_value(code, value)
    rows = list(RegulatoryRule.objects.filter(code=code).order_by("effective_from"))
    return versioning.plan_change(rows, effective_from, timezone.localdate())


def change_rule(
    *,
    actor: Any,
    code: str,
    value: Any,
    effective_from: date,
    gazette_ref: str,
    reason: str,
    dry_run: bool = False,
) -> Outcome:
    """Change a rule from a date: the version in effect then is closed and a new one starts."""
    validate_rule_value(code, value)
    gazette_ref = require_text(gazette_ref, "REFERENCE_REQUIRED")
    reason = require_text(reason, "REASON_REQUIRED")
    today = timezone.localdate()
    if dry_run:
        plan = preview_rule_change(code=code, value=value, effective_from=effective_from)
        check_back_dating(actor, plan)
        return Outcome(plan, None)
    with transaction.atomic():
        rows = versioning.lock_versions(RegulatoryRule, code)
        plan = versioning.plan_change(rows, effective_from, today)
        check_back_dating(actor, plan)
        current = versioning.containing(rows, effective_from)
        assert current is not None  # noqa: S101 (plan_change refused otherwise)
        before = _snap(current)
        new = versioning.apply_change(
            RegulatoryRule,
            rows,
            plan,
            code=code,
            values={
                "value": value,
                "gazette_ref": gazette_ref,
                "description_bn": current.description_bn,
                "description_en": current.description_en,
            },
            actor=actor,
        )
        _record(actor, new, before, _snap(new), reason, plan)
    return Outcome(plan, new)


def edit_future_rule(
    *,
    actor: Any,
    rule: RegulatoryRule,
    reason: str,
    value: Any = None,
    effective_from: date | None = None,
    gazette_ref: str | None = None,
    dry_run: bool = False,
) -> Outcome:
    reason = require_text(reason, "REASON_REQUIRED")
    values: dict[str, Any] = {}
    if value is not None:
        validate_rule_value(rule.code, value)
        values["value"] = value
    if gazette_ref is not None:
        values["gazette_ref"] = require_text(gazette_ref, "REFERENCE_REQUIRED")
    today = timezone.localdate()
    with transaction.atomic():
        rows = versioning.lock_versions(RegulatoryRule, rule.code)
        target = next(r for r in rows if r.pk == rule.pk)
        plan = versioning.plan_edit(rows, target, effective_from, today)
        if dry_run:
            return Outcome(plan, None)
        before = _snap(target)
        edited = versioning.apply_edit(rows, target, plan, values=values, actor=actor)
        _record(actor, edited, before, _snap(edited), reason, plan)
    return Outcome(plan, edited)


def delete_future_rule(
    *, actor: Any, rule: RegulatoryRule, reason: str, dry_run: bool = False
) -> Outcome:
    reason = require_text(reason, "REASON_REQUIRED")
    today = timezone.localdate()
    with transaction.atomic():
        rows = versioning.lock_versions(RegulatoryRule, rule.code)
        target = next(r for r in rows if r.pk == rule.pk)
        plan = versioning.plan_delete(rows, target, today)
        if dry_run:
            return Outcome(plan, None)
        before = _snap(target)
        versioning.apply_delete(rows, target, plan, actor=actor)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="core.rule",
            entity_id=rule.pk,
            before=before,
            after={"deleted": True, "reason": reason, "plan": plan.as_dict()},
        )
    return Outcome(plan, None)
