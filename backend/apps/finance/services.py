"""Versioned changes of fee types (ADR-017); same rules and audit as regulatory rules."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, versioning
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.rule_services import check_back_dating, require_text

from .enums import RETIRED_FEES, FeeCode
from .models import FeeType

FEE_FIELDS = (
    "code",
    "amount",
    "is_active",
    "vat_applicable",
    "tax_applicable",
    "gazette_ref",
    "effective_from",
    "effective_to",
)


@dataclass(frozen=True)
class Outcome:
    plan: versioning.Plan
    fee: FeeType | None


def parse_amount(value: Any) -> Decimal:
    """A non-negative amount with at most two decimals (money is Decimal, never float)."""
    if isinstance(value, float | bool):
        raise BusinessRuleError.from_code("FEE_AMOUNT_INVALID")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise BusinessRuleError.from_code("FEE_AMOUNT_INVALID") from exc
    if not amount.is_finite() or amount < 0 or amount != amount.quantize(Decimal("0.01")):
        raise BusinessRuleError.from_code("FEE_AMOUNT_INVALID")
    return amount.quantize(Decimal("0.01"))


def _snap(fee: FeeType) -> dict[str, Any]:
    return audit.snapshot(fee, FEE_FIELDS)


def _record(actor: Any, fee: Any, before: Any, after: Any, reason: str, plan: Any) -> None:
    audit.record(
        actor=actor,
        action=AuditAction.CONFIG_CHANGE,
        entity="finance.fee_type",
        entity_id=fee.pk,
        before=before,
        after={**after, "reason": reason, "plan": plan.as_dict()} if after is not None else None,
    )


def _check_code(code: str) -> None:
    if code not in FeeCode.values:
        raise BusinessRuleError.from_code("FEE_NOT_CONFIGURED", code=code)
    if code in RETIRED_FEES:
        raise BusinessRuleError.from_code("FEE_RETIRED", code=code)


def change_fee(
    *,
    actor: Any,
    code: str,
    amount: Any,
    effective_from: date,
    gazette_ref: str,
    reason: str,
    is_active: bool | None = None,
    vat_applicable: bool | None = None,
    tax_applicable: bool | None = None,
    dry_run: bool = False,
) -> Outcome:
    """Change a fee from a date. Activating a pending fee is a change with ``is_active=True``."""
    _check_code(code)
    amount = parse_amount(amount)
    gazette_ref = require_text(gazette_ref, "REFERENCE_REQUIRED")
    reason = require_text(reason, "REASON_REQUIRED")
    today = timezone.localdate()
    if dry_run:
        rows = list(FeeType.objects.filter(code=code).order_by("effective_from"))
        plan = versioning.plan_change(rows, effective_from, today)
        check_back_dating(actor, plan)
        return Outcome(plan, None)
    with transaction.atomic():
        rows = versioning.lock_versions(FeeType, code)
        plan = versioning.plan_change(rows, effective_from, today)
        check_back_dating(actor, plan)
        current = versioning.containing(rows, effective_from)
        assert current is not None  # noqa: S101 (plan_change refused otherwise)
        active = current.is_active if is_active is None else is_active
        activated = active and not current.is_active
        before = _snap(current)
        new = versioning.apply_change(
            FeeType,
            rows,
            plan,
            code=code,
            values={
                "amount": amount,
                "gazette_ref": gazette_ref,
                "is_active": active,
                "vat_applicable": current.vat_applicable
                if vat_applicable is None
                else vat_applicable,
                "tax_applicable": current.tax_applicable
                if tax_applicable is None
                else tax_applicable,
                "name_bn": current.name_bn,
                "name_en": current.name_en,
                "passenger_capacity": current.passenger_capacity,
                # the "pending DSCC decision" note is dropped once the fee is switched on
                "note_bn": "" if activated else current.note_bn,
                "note_en": "" if activated else current.note_en,
            },
            actor=actor,
        )
        _record(actor, new, before, _snap(new), reason, plan)
    return Outcome(plan, new)


def edit_future_fee(
    *,
    actor: Any,
    fee: FeeType,
    reason: str,
    amount: Any = None,
    is_active: bool | None = None,
    vat_applicable: bool | None = None,
    tax_applicable: bool | None = None,
    effective_from: date | None = None,
    gazette_ref: str | None = None,
    dry_run: bool = False,
) -> Outcome:
    _check_code(fee.code)
    reason = require_text(reason, "REASON_REQUIRED")
    values: dict[str, Any] = {}
    if vat_applicable is not None:
        values["vat_applicable"] = vat_applicable
    if tax_applicable is not None:
        values["tax_applicable"] = tax_applicable
    if amount is not None:
        values["amount"] = parse_amount(amount)
    if is_active is not None:
        values["is_active"] = is_active
    if gazette_ref is not None:
        values["gazette_ref"] = require_text(gazette_ref, "REFERENCE_REQUIRED")
    today = timezone.localdate()
    with transaction.atomic():
        rows = versioning.lock_versions(FeeType, fee.code)
        target = next(r for r in rows if r.pk == fee.pk)
        plan = versioning.plan_edit(rows, target, effective_from, today)
        if dry_run:
            return Outcome(plan, None)
        before = _snap(target)
        edited = versioning.apply_edit(rows, target, plan, values=values, actor=actor)
        _record(actor, edited, before, _snap(edited), reason, plan)
    return Outcome(plan, edited)


def delete_future_fee(*, actor: Any, fee: FeeType, reason: str, dry_run: bool = False) -> Outcome:
    reason = require_text(reason, "REASON_REQUIRED")
    today = timezone.localdate()
    with transaction.atomic():
        rows = versioning.lock_versions(FeeType, fee.code)
        target = next(r for r in rows if r.pk == fee.pk)
        plan = versioning.plan_delete(rows, target, today)
        if dry_run:
            return Outcome(plan, None)
        before = _snap(target)
        versioning.apply_delete(rows, target, plan, actor=actor)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="finance.fee_type",
            entity_id=fee.pk,
            before=before,
            after={"deleted": True, "reason": reason, "plan": plan.as_dict()},
        )
    return Outcome(plan, None)
