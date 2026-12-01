"""VAT and Tax on top of every fee (R4.1). Money is Decimal, never float (hard rule 7).

* The setting in effect on the invoice date is read once (``get_tax_setting``) and its rates, labels
  and mode are copied onto every line, so a later change never alters an issued invoice (ADR-017).
* Per line: base = unit * qty; vat = round(base * vat_rate / 100); tax = round(base * rate / 100)
  for PERCENT or round(value * qty) for FIXED; total = base + vat + tax. Rounding is HALF_UP to
  whole taka. A fee type with ``vat_applicable`` / ``tax_applicable`` off gets no VAT / Tax.
* Quotes (citizen, counter, fee screens) use the same function as the invoice, so the figure shown
  is the figure billed.
"""

import time
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError

from . import fees
from .enums import TaxMode
from .models import FeeType, Invoice, InvoiceLine, TaxSetting

CACHE_SECONDS = 600
_VERSION_KEY = "tax:version"
_MISSING = object()
WHOLE = Decimal("1")
CENT = Decimal("0.01")
ZERO = Decimal("0")


def _version() -> int:
    version = cache.get(_VERSION_KEY)
    if version is None:
        version = time.time_ns()
        cache.set(_VERSION_KEY, version, None)
    return int(version)


def bump_version() -> None:
    cache.set(_VERSION_KEY, time.time_ns(), None)


@receiver([post_save, post_delete], sender=TaxSetting)
def _setting_changed(sender: Any, **kwargs: Any) -> None:
    # now (readers in this transaction see it) and again after commit: a request that read the old
    # state between the two must not keep it cached under the new version
    bump_version()
    transaction.on_commit(bump_version)


@dataclass(frozen=True)
class Rates:
    """The tax setting as it applies on one date."""

    vat_rate: Decimal
    vat_label_bn: str
    vat_label_en: str
    tax_mode: str
    tax_value: Decimal
    tax_label_bn: str
    tax_label_en: str
    show_tax_when_zero: bool
    setting_id: str
    effective_from: date

    def as_dict(self) -> dict[str, Any]:
        return {
            "vat_rate": f"{self.vat_rate:.2f}",
            "vat_label_bn": self.vat_label_bn,
            "vat_label_en": self.vat_label_en,
            "tax_mode": self.tax_mode,
            "tax_value": f"{self.tax_value:.2f}",
            "tax_label_bn": self.tax_label_bn,
            "tax_label_en": self.tax_label_en,
            "show_tax_when_zero": self.show_tax_when_zero,
            "effective_from": self.effective_from.isoformat(),
        }


def get_tax_setting(on: date | None = None) -> Rates:
    """The setting in effect on ``on`` (default today, Asia/Dhaka)."""
    on = on or timezone.localdate()
    key = f"tax:{_version()}:{on.isoformat()}"
    cached = cache.get(key, _MISSING)
    if cached is _MISSING:
        row = (
            TaxSetting.objects.filter(effective_from__lte=on)
            .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=on))
            .order_by("-effective_from")
            .first()
        )
        if row is None:  # before the first version (an old, back-dated invoice): its rates apply
            row = TaxSetting.objects.order_by("effective_from").first()
        cached = None if row is None else _pack(row)
        cache.set(key, cached, CACHE_SECONDS)
    if cached is None:
        raise BusinessRuleError.from_code("TAX_NOT_CONFIGURED")
    return _unpack(cached)


def _pack(row: TaxSetting) -> dict[str, Any]:
    return {
        "vat_rate": str(row.vat_rate),
        "vat_label_bn": row.vat_label_bn,
        "vat_label_en": row.vat_label_en,
        "tax_mode": row.tax_mode,
        "tax_value": str(row.tax_value),
        "tax_label_bn": row.tax_label_bn,
        "tax_label_en": row.tax_label_en,
        "show_tax_when_zero": row.show_tax_when_zero,
        "setting_id": str(row.pk),
        "effective_from": row.effective_from.isoformat(),
    }


def _unpack(d: dict[str, Any]) -> Rates:
    return Rates(
        vat_rate=Decimal(d["vat_rate"]),
        vat_label_bn=d["vat_label_bn"],
        vat_label_en=d["vat_label_en"],
        tax_mode=d["tax_mode"],
        tax_value=Decimal(d["tax_value"]),
        tax_label_bn=d["tax_label_bn"],
        tax_label_en=d["tax_label_en"],
        show_tax_when_zero=bool(d["show_tax_when_zero"]),
        setting_id=d["setting_id"],
        effective_from=date.fromisoformat(d["effective_from"]),
    )


def round_taka(value: Decimal) -> Decimal:
    """HALF_UP to whole taka, kept as a two-decimal money value."""
    return value.quantize(WHOLE, rounding=ROUND_HALF_UP).quantize(CENT)


@dataclass(frozen=True)
class LineAmounts:
    """What one fee line comes to, with the rates that produced it."""

    code: str
    quantity: int
    unit_amount: Decimal
    base: Decimal
    vat_rate: Decimal
    vat: Decimal
    tax_mode: str
    tax_rate: Decimal
    tax: Decimal
    total: Decimal
    vat_label_bn: str
    vat_label_en: str
    tax_label_bn: str
    tax_label_en: str
    fee_type_id: Any = None

    @property
    def per_unit(self) -> Decimal:
        return self.total / self.quantity


def compute_line(
    *,
    code: str,
    unit_amount: Decimal,
    quantity: int,
    rates: Rates,
    vat_applicable: bool = True,
    tax_applicable: bool = True,
    fee_type_id: Any = None,
) -> LineAmounts:
    base = (Decimal(unit_amount) * quantity).quantize(CENT)
    vat_rate = rates.vat_rate if vat_applicable else ZERO
    vat = round_taka(base * vat_rate / 100) if vat_applicable else ZERO
    if not tax_applicable or rates.tax_value == 0:
        tax_mode, tax_rate, tax = rates.tax_mode if tax_applicable else "", ZERO, ZERO
    elif rates.tax_mode == TaxMode.FIXED:
        tax_mode, tax_rate = TaxMode.FIXED, rates.tax_value
        tax = round_taka(rates.tax_value * quantity)
    else:
        tax_mode, tax_rate = TaxMode.PERCENT, rates.tax_value
        tax = round_taka(base * rates.tax_value / 100)
    return LineAmounts(
        code=code,
        quantity=quantity,
        unit_amount=Decimal(unit_amount),
        base=base,
        vat_rate=vat_rate,
        vat=vat,
        tax_mode=str(tax_mode),
        tax_rate=tax_rate,
        tax=tax,
        total=base + vat + tax,
        vat_label_bn=rates.vat_label_bn,
        vat_label_en=rates.vat_label_en,
        tax_label_bn=rates.tax_label_bn,
        tax_label_en=rates.tax_label_en,
        fee_type_id=fee_type_id,
    )


@dataclass(frozen=True)
class Quote:
    """A priced set of fee lines: what an invoice for them would say on that date."""

    on: date
    rates: Rates
    lines: tuple[LineAmounts, ...]
    base: Decimal = ZERO
    vat: Decimal = ZERO
    tax: Decimal = ZERO
    total: Decimal = ZERO
    show_tax: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "on": self.on.isoformat(),
            "base": f"{self.base:.2f}",
            "vat": f"{self.vat:.2f}",
            "tax": f"{self.tax:.2f}",
            "total": f"{self.total:.2f}",
            "show_tax": self.show_tax,
            "vat_rate": f"{self.rates.vat_rate:.2f}",
            "vat_label_bn": self.rates.vat_label_bn,
            "vat_label_en": self.rates.vat_label_en,
            "tax_mode": self.rates.tax_mode,
            "tax_value": f"{self.rates.tax_value:.2f}",
            "tax_label_bn": self.rates.tax_label_bn,
            "tax_label_en": self.rates.tax_label_en,
            "lines": [
                {
                    "code": line.code,
                    "quantity": line.quantity,
                    "unit_amount": f"{line.unit_amount:.2f}",
                    "base": f"{line.base:.2f}",
                    "vat": f"{line.vat:.2f}",
                    "tax": f"{line.tax:.2f}",
                    "total": f"{line.total:.2f}",
                }
                for line in self.lines
            ],
        }


def quote_lines(
    lines: list[tuple[str, int]],
    *,
    on: date | None = None,
    unit_amounts: Mapping[str, Decimal] | None = None,
    vat_off: Collection[str] = (),
) -> Quote:
    """Price ``(fee code, quantity)`` lines on ``on``. Raises ``FEE_NOT_CONFIGURED`` for a fee that
    is not active, exactly as billing does.

    ``unit_amounts`` prices a code from its own master instead of the fee row (a fine's amount
    comes from the offence version, X1.3); the fee row still decides VAT, Tax and the payee.
    ``vat_off`` switches VAT off for those codes even when the fee row has it on."""
    on = on or timezone.localdate()
    rates = get_tax_setting(on)
    unit_amounts = unit_amounts or {}
    quoted = [(fees.get_fee(code, on=on), qty) for code, qty in lines]
    flags = {
        str(t.pk): t
        for t in FeeType.objects.filter(pk__in=[q.fee_type_id for q, _ in quoted]).only(
            "id", "vat_applicable", "tax_applicable"
        )
    }
    computed = tuple(
        compute_line(
            code=q.code,
            unit_amount=Decimal(unit_amounts.get(q.code, q.amount)),
            quantity=qty,
            rates=rates,
            vat_applicable=flags[str(q.fee_type_id)].vat_applicable and q.code not in vat_off,
            tax_applicable=flags[str(q.fee_type_id)].tax_applicable,
            fee_type_id=q.fee_type_id,
        )
        for q, qty in quoted
    )
    return summarise(on, rates, computed)


def summarise(on: date, rates: Rates, computed: tuple[LineAmounts, ...]) -> Quote:
    base = sum((c.base for c in computed), ZERO)
    vat = sum((c.vat for c in computed), ZERO)
    tax = sum((c.tax for c in computed), ZERO)
    return Quote(
        on=on,
        rates=rates,
        lines=computed,
        base=base,
        vat=vat,
        tax=tax,
        total=base + vat + tax,
        show_tax=bool(tax > 0 or rates.show_tax_when_zero),
    )


def preview(*, amount: Decimal, quantity: int, rates: dict[str, Any], vat: bool, tax: bool) -> Any:
    """The settings page's calculator: one amount under rates typed in the form (nothing saved)."""
    r = Rates(
        vat_rate=Decimal(str(rates["vat_rate"])),
        vat_label_bn="",
        vat_label_en="",
        tax_mode=str(rates["tax_mode"]),
        tax_value=Decimal(str(rates["tax_value"])),
        tax_label_bn="",
        tax_label_en="",
        show_tax_when_zero=False,
        setting_id="",
        effective_from=timezone.localdate(),
    )
    return compute_line(
        code="PREVIEW",
        unit_amount=amount,
        quantity=quantity,
        rates=r,
        vat_applicable=vat,
        tax_applicable=tax,
    )


def refund_breakdown(invoice: Invoice, amount: Decimal) -> dict[str, Decimal]:
    """Split a refund of ``amount`` into fee, VAT and Tax in proportion to what the invoice
    charged (so a refund includes its share of VAT and Tax, R4.1/P4.3). The three parts add up to
    ``amount`` to the paisa: the last part takes the rounding remainder."""
    amount = Decimal(amount).quantize(CENT)
    total = Decimal(invoice.total)
    if amount < 0 or amount > total:
        raise BusinessRuleError.from_code("REFUND_AMOUNT_INVALID")
    if total == 0 or amount == 0:
        return {"base": ZERO, "vat": ZERO, "tax": ZERO, "total": ZERO}
    vat = (amount * Decimal(invoice.vat_total) / total).quantize(CENT, rounding=ROUND_HALF_UP)
    tax = (amount * Decimal(invoice.tax_total) / total).quantize(CENT, rounding=ROUND_HALF_UP)
    if vat + tax > amount:  # a tiny refund: rounding must not push the fee part below zero
        tax = max(amount - vat, ZERO)
        vat = amount - tax
    base = amount - vat - tax  # the fee part takes the rounding remainder
    return {"base": base, "vat": vat, "tax": tax, "total": amount}


def invoice_summary(invoice: Invoice) -> dict[str, Any]:
    """Base, VAT, Tax and the total payable of an issued invoice, with the rates it was issued
    with (read from its lines, never from today's setting)."""
    lines = list(invoice.lines.all())
    with_vat = next((x for x in lines if x.vat_amount > 0), lines[0] if lines else None)
    with_tax = next((x for x in lines if x.tax_amount > 0), lines[0] if lines else None)
    return {
        "base": f"{Decimal(invoice.subtotal):.2f}",
        "vat": f"{Decimal(invoice.vat_total):.2f}",
        "tax": f"{Decimal(invoice.tax_total):.2f}",
        "total": f"{Decimal(invoice.total):.2f}",
        "show_tax": bool(invoice.show_tax or Decimal(invoice.tax_total) > 0),
        "vat_rate": f"{(with_vat.vat_rate if with_vat else ZERO):.2f}",
        "vat_label_bn": with_vat.vat_label_bn if with_vat else "",
        "vat_label_en": with_vat.vat_label_en if with_vat else "",
        "tax_mode": with_tax.tax_mode if with_tax else "",
        "tax_rate": f"{(with_tax.tax_rate if with_tax else ZERO):.2f}",
        "tax_label_bn": with_tax.tax_label_bn if with_tax else "",
        "tax_label_en": with_tax.tax_label_en if with_tax else "",
    }


def line_fields(line: LineAmounts) -> dict[str, Any]:
    """The ``InvoiceLine`` columns for a computed line (the snapshot)."""
    return {
        "unit_amount": line.unit_amount,
        "vat_rate": line.vat_rate,
        "vat_amount": line.vat,
        "tax_mode": line.tax_mode,
        "tax_rate": line.tax_rate,
        "tax_amount": line.tax,
        "vat_label_bn": line.vat_label_bn,
        "vat_label_en": line.vat_label_en,
        "tax_label_bn": line.tax_label_bn,
        "tax_label_en": line.tax_label_en,
        "line_total": line.total,
    }


__all__ = [
    "InvoiceLine",
    "LineAmounts",
    "Quote",
    "Rates",
    "compute_line",
    "get_tax_setting",
    "invoice_summary",
    "line_fields",
    "preview",
    "quote_lines",
    "refund_breakdown",
    "round_taka",
    "summarise",
]
