"""Finance: fee types and invoices (payments, receipts, reconciliation arrive in P4.2/P4.3)."""

from decimal import Decimal
from typing import Any

from django.db import models
from django.db.models import F, Q

from apps.core.models import BaseModel

from .enums import FeeCode, InvoiceKind, InvoiceStatus, PayChannel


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


class Invoice(BaseModel):
    """A bill built from the fee table (DATABASE.md §10). Lines keep the amount at issue time, so
    a later fee change never alters an issued invoice (ADR-017). ``paid_total`` is written by the
    payment services only; history is never deleted (cancel or refund instead)."""

    invoice_no = models.CharField(max_length=30, unique=True)
    kind = models.CharField(max_length=12, choices=InvoiceKind.choices)
    payer_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices"
    )
    application = models.ForeignKey(
        "workflow.Application",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    registration = models.ForeignKey(
        "fleet.Registration",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    case_id = models.UUIDField(null=True, blank=True)  # P6.2 adds the FK
    issue_date = models.DateField()
    due_date = models.DateField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    penalty = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    paid_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(
        max_length=10, choices=InvoiceStatus.choices, default=InvoiceStatus.UNPAID
    )
    paid_channel = models.CharField(max_length=10, choices=PayChannel.choices, blank=True)
    paid_ref = models.CharField(max_length=60, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.TextField(blank=True)
    note = models.CharField(max_length=200, blank=True)
    pdf = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "finance_invoice"
        ordering = ["-issue_date", "-invoice_no"]
        constraints = [
            models.CheckConstraint(
                condition=Q(total=F("subtotal") + F("penalty") - F("discount")),
                name="finance_invoice_total_check",
            ),
            models.CheckConstraint(
                condition=Q(paid_total__gte=0) & Q(total__gte=0),
                name="finance_invoice_amounts_nonneg",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "due_date"], name="finance_invoice_status_due"),
            models.Index(fields=["payer_person", "status"], name="finance_invoice_payer"),
            models.Index(fields=["registration", "status"], name="finance_invoice_registration"),
        ]

    def __str__(self) -> str:
        return self.invoice_no

    @property
    def balance(self) -> Decimal:
        return Decimal(self.total) - Decimal(self.paid_total)


class InvoiceLine(BaseModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="lines")
    fee_type = models.ForeignKey(FeeType, on_delete=models.PROTECT, related_name="+")
    code = models.CharField(max_length=30)
    description_bn = models.CharField(max_length=200)
    description_en = models.CharField(max_length=200)
    quantity = models.PositiveSmallIntegerField(default=1)
    unit_amount = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "finance_invoice_line"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(line_total=F("unit_amount") * F("quantity")),
                name="finance_invoice_line_total_check",
            )
        ]
