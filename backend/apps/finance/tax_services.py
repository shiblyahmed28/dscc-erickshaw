"""Versioned changes of the VAT and Tax setting (R4.1, ADR-017): same rules and audit as the fee
types. A version in effect is never edited: a change closes it and opens the next one from a date;
only super admins may back-date (``check_back_dating``)."""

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

from .enums import TaxMode
from .models import TaxSetting

FIELDS = (
    "vat_rate",
    "vat_label_bn",
    "vat_label_en",
    "tax_mode",
    "tax_value",
    "tax_label_bn",
    "tax_label_en",
    "show_tax_when_zero",
    "gazette_ref",
    "effective_from",
    "effective_to",
)


@dataclass(frozen=True)
class Outcome:
    plan: versioning.Plan
    setting: TaxSetting | None


def _decimal(value: Any) -> Decimal:
    if isinstance(value, float | bool):
        raise BusinessRuleError.from_code("TAX_VALUE_INVALID")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise BusinessRuleError.from_code("TAX_VALUE_INVALID") from exc
    if not number.is_finite() or number < 0 or number != number.quantize(Decimal("0.01")):
        raise BusinessRuleError.from_code("TAX_VALUE_INVALID")
    return number.quantize(Decimal("0.01"))


def parse_rates(vat_rate: Any, tax_mode: str, tax_value: Any) -> tuple[Decimal, str, Decimal]:
    vat = _decimal(vat_rate)
    value = _decimal(tax_value)
    if tax_mode not in TaxMode.values or vat > 100:
        raise BusinessRuleError.from_code("TAX_VALUE_INVALID")
    if tax_mode == TaxMode.PERCENT and value > 100:
        raise BusinessRuleError.from_code("TAX_VALUE_INVALID")
    return vat, tax_mode, value


def _snap(row: TaxSetting) -> dict[str, Any]:
    return audit.snapshot(row, FIELDS)


def change_tax_setting(
    *,
    actor: Any,
    vat_rate: Any,
    tax_mode: str,
    tax_value: Any,
    vat_label_bn: str,
    vat_label_en: str,
    tax_label_bn: str,
    tax_label_en: str,
    show_tax_when_zero: bool,
    effective_from: date,
    gazette_ref: str,
    reason: str,
    dry_run: bool = False,
) -> Outcome:
    """New VAT/Tax rates from ``effective_from``. Invoices already issued keep their own."""
    vat, mode, value = parse_rates(vat_rate, tax_mode, tax_value)
    reason = require_text(reason, "REASON_REQUIRED")
    gazette_ref = gazette_ref.strip()
    labels = {
        "vat_label_bn": require_text(vat_label_bn, "VALIDATION"),
        "vat_label_en": require_text(vat_label_en, "VALIDATION"),
        "tax_label_bn": require_text(tax_label_bn, "VALIDATION"),
        "tax_label_en": require_text(tax_label_en, "VALIDATION"),
    }
    today = timezone.localdate()
    if dry_run:
        rows = list(TaxSetting.objects.order_by("effective_from"))
        plan = versioning.plan_change(rows, effective_from, today)
        check_back_dating(actor, plan)
        return Outcome(plan, None)
    with transaction.atomic():
        rows = versioning.lock_versions(TaxSetting, TaxSetting.CODE)
        plan = versioning.plan_change(rows, effective_from, today)
        check_back_dating(actor, plan)
        current = versioning.containing(rows, effective_from)
        assert current is not None  # noqa: S101 (plan_change refused otherwise)
        before = _snap(current)
        new = versioning.apply_change(
            TaxSetting,
            rows,
            plan,
            code=TaxSetting.CODE,
            values={
                "vat_rate": vat,
                "tax_mode": mode,
                "tax_value": value,
                "show_tax_when_zero": bool(show_tax_when_zero),
                "gazette_ref": gazette_ref,
                **labels,
            },
            actor=actor,
        )
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="finance.tax_setting",
            entity_id=new.pk,
            before=before,
            after={**_snap(new), "reason": reason, "plan": plan.as_dict()},
        )
    return Outcome(plan, new)


def delete_future_setting(
    *, actor: Any, setting: TaxSetting, reason: str, dry_run: bool = False
) -> Outcome:
    """Remove a version that has not started yet; the previous one runs on."""
    reason = require_text(reason, "REASON_REQUIRED")
    today = timezone.localdate()
    with transaction.atomic():
        rows = versioning.lock_versions(TaxSetting, TaxSetting.CODE)
        target = next((r for r in rows if r.pk == setting.pk), None)
        if target is None:
            raise BusinessRuleError.from_code("TAX_VERSION_NOT_FOUND")
        plan = versioning.plan_delete(rows, target, today)
        if dry_run:
            return Outcome(plan, None)
        before = _snap(target)
        versioning.apply_delete(rows, target, plan, actor=actor)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="finance.tax_setting",
            entity_id=setting.pk,
            before=before,
            after={"deleted": True, "reason": reason, "plan": plan.as_dict()},
        )
    return Outcome(plan, None)
