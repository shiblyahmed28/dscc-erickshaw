"""Finance: fee types (invoices, payments etc. arrive in Phase 4)."""

from decimal import Decimal
from typing import Any

from django.db import models
from django.db.models import F, Q

from apps.core.models import BaseModel

from .enums import FeeCode


class FeeType(BaseModel):
    """One effective-dated version of a fee (DATABASE.md §10, ADR-017).

    Versions of one code never overlap (exclusion constraint, migration 0002). An inactive fee
    cannot be billed (the four fees DSCC has not decided yet). Read amounts only through
    ``apps.finance.fees`` (AGENTS.md §5.1, §5.7).
    """

    code = models.CharField(max_length=30, choices=FeeCode.choices)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    passenger_capacity = models.PositiveSmallIntegerField(null=True, blank=True)
    gazette_ref = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    note_bn = models.TextField(blank=True)
    note_en = models.TextField(blank=True)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "finance_fee_type"
        ordering = ["code", "effective_from"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=0), name="finance_fee_amount_nonneg"),
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True) | Q(effective_to__gt=F("effective_from")),
                name="finance_fee_period_valid",
            ),
            models.CheckConstraint(
                condition=Q(passenger_capacity__isnull=True) | Q(passenger_capacity__in=[2, 4]),
                name="finance_fee_capacity_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["code", "effective_from"], name="finance_fee_code_from_idx")
        ]

    def __str__(self) -> str:
        return f"{self.code} {self.amount} [{self.effective_from} → {self.effective_to or '…'})"

    @property
    def amount_decimal(self) -> Decimal:
        return Decimal(self.amount)

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.amount = Decimal(self.amount).quantize(Decimal("0.01"))
        super().save(*args, **kwargs)
