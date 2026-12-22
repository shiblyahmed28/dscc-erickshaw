"""Finance: fee types, invoices, payments and receipts (reconciliation arrives in P4.3)."""

from decimal import Decimal
from typing import Any

from django.db import models
from django.db.models import F, Q

from apps.core.models import BaseModel

from .enums import (
    ONLINE_CHANNELS,
    ChannelKind,
    DayStatus,
    FeeCode,
    InvoiceKind,
    InvoiceStatus,
    LineResolution,
    LineStatus,
    MushakStatus,
    PayChannel,
    PaymentStatus,
    ReconStatus,
    RefundMethod,
    RefundStatus,
    TaxMode,
)


class Payee(BaseModel):
    """Who a fee is paid to (W3.1): DSCC or the Government treasury. Every fee type and every
    invoice has exactly one payee; the Mushak-6.3 supplier and its serial sequence follow it, and
    the counter and pay-order recording is limited to the payee's organisation."""

    code = models.CharField(max_length=20, unique=True)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    bin_number = models.CharField(max_length=40, blank=True)  # the BIN printed as the supplier's
    organisation = models.ForeignKey(
        "iam.Organisation", on_delete=models.PROTECT, related_name="+", null=True, blank=True
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "finance_payee"
        ordering = ["code"]

    def __str__(self) -> str:
        return self.code


class PaymentChannel(BaseModel):
    """A button of the payment page (W3.1): its name, kind, logo, order and whether it is on.
    The code is a ``PayChannel`` value; an online one goes through the gateway of that code."""

    code = models.CharField(max_length=12, unique=True)
    name_bn = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=ChannelKind.choices)
    logo = models.CharField(max_length=60, blank=True)  # a file name under the frontend assets
    is_online = models.BooleanField(default=True)  # paid through a gateway checkout
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        db_table = "finance_channel"
        ordering = ["sort_order", "code"]

    def __str__(self) -> str:
        return self.code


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
    # R4.1: does VAT / Tax go on top of this fee? (every fee: fines, late, print, change fees too)
    vat_applicable = models.BooleanField(default=True)
    tax_applicable = models.BooleanField(default=True)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    payee = models.ForeignKey(Payee, on_delete=models.PROTECT, related_name="fee_types")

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
        if self.payee_id is None:  # a new version made without a payee keeps the usual one (W3.1)
            from . import payees

            self.payee = payees.default_for_fee(self.code)
        super().save(*args, **kwargs)


class TaxSetting(BaseModel):
    """VAT and Tax on every fee (R4.1), one effective-dated version at a time. ``code`` is always
    ``TAX`` so the shared versioning helpers apply (ADR-017): a change closes the version in effect
    and opens a new one, nothing in effect is edited in place. Tax defaults to 0 (no legal basis
    for a 15% tax was found; DSCC finance must confirm, ADR-R-008)."""

    CODE = "TAX"

    code = models.CharField(max_length=10, default="TAX", editable=False)
    vat_rate = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("15.00"))
    vat_label_bn = models.CharField(max_length=40, default="ভ্যাট")
    vat_label_en = models.CharField(max_length=40, default="VAT")
    tax_mode = models.CharField(max_length=7, choices=TaxMode.choices, default=TaxMode.PERCENT)
    # a percentage for PERCENT, an amount per unit (taka) for FIXED
    tax_value = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    tax_label_bn = models.CharField(max_length=40, default="উৎসে কর")
    tax_label_en = models.CharField(max_length=40, default="Tax")
    show_tax_when_zero = models.BooleanField(default=False)
    gazette_ref = models.CharField(max_length=120, blank=True)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "finance_tax_setting"
        ordering = ["effective_from"]
        constraints = [
            models.CheckConstraint(
                condition=Q(vat_rate__gte=0, vat_rate__lte=100), name="finance_tax_vat_range"
            ),
            models.CheckConstraint(condition=Q(tax_value__gte=0), name="finance_tax_value_nonneg"),
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True) | Q(effective_to__gt=F("effective_from")),
                name="finance_tax_period_valid",
            ),
            models.CheckConstraint(
                condition=~Q(tax_mode="PERCENT") | Q(tax_value__lte=100),
                name="finance_tax_percent_range",
            ),
        ]

    def __str__(self) -> str:
        return f"VAT {self.vat_rate}% · tax {self.tax_value} [{self.effective_from}]"


class Invoice(BaseModel):
    """A bill built from the fee table (DATABASE.md §10). Lines keep the amount at issue time, so
    a later fee change never alters an issued invoice (ADR-017). ``paid_total`` is written by the
    payment services only; history is never deleted (cancel or refund instead)."""

    invoice_no = models.CharField(max_length=30, unique=True)
    kind = models.CharField(max_length=12, choices=InvoiceKind.choices)
    payee = models.ForeignKey(Payee, on_delete=models.PROTECT, related_name="invoices")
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
    # R4.1: ``subtotal`` is the sum of the fees before VAT and Tax; ``vat_total`` and ``tax_total``
    # are the sums of the lines (each line keeps the rates it was issued with)
    vat_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    show_tax = models.BooleanField(default=False)  # the Tax row is printed even when zero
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
                condition=Q(
                    total=F("subtotal")
                    + F("vat_total")
                    + F("tax_total")
                    + F("penalty")
                    - F("discount")
                ),
                name="finance_invoice_total_check",
            ),
            models.CheckConstraint(
                condition=Q(paid_total__gte=0) & Q(total__gte=0),
                name="finance_invoice_amounts_nonneg",
            ),
        ]
        indexes = [
            models.Index(fields=["-issue_date", "-invoice_no"], name="finance_invoice_list_order"),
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
    # R4.1 snapshot: the rates and labels in force when the invoice was issued, and the amounts
    # they gave. A later change of the tax setting never touches an issued line.
    vat_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    vat_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_mode = models.CharField(max_length=7, choices=TaxMode.choices, blank=True)
    tax_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)  # % or per unit
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    vat_label_bn = models.CharField(max_length=40, blank=True)
    vat_label_en = models.CharField(max_length=40, blank=True)
    tax_label_bn = models.CharField(max_length=40, blank=True)
    tax_label_en = models.CharField(max_length=40, blank=True)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)  # base + VAT + Tax

    class Meta:
        db_table = "finance_invoice_line"
        ordering = ["created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    line_total=F("unit_amount") * F("quantity") + F("vat_amount") + F("tax_amount")
                ),
                name="finance_invoice_line_total_check",
            )
        ]

    @property
    def base_amount(self) -> Decimal:
        return Decimal(self.unit_amount) * self.quantity


class Mushak63(BaseModel):
    """The NBR Mushak-6.3 tax invoice of one paid invoice (R4.2, ADR-R-009). The serial is taken
    from ``core_number_sequence`` in the same transaction that marks the invoice paid, so the
    sequence has no gaps; a row is never deleted: a cancelled one stays with its reason."""

    invoice = models.OneToOneField(Invoice, on_delete=models.PROTECT, related_name="mushak")
    payee = models.ForeignKey(Payee, on_delete=models.PROTECT, related_name="mushaks")
    serial = models.CharField(max_length=40, unique=True)  # ৬.৩-২০২৬-২৭-০০০০০০১
    fiscal_year = models.CharField(max_length=7)  # 2026-27 (1 July to 30 June)
    seq = models.PositiveIntegerField()
    issued_at = models.DateTimeField()
    status = models.CharField(
        max_length=10, choices=MushakStatus.choices, default=MushakStatus.ISSUED
    )
    cancel_reason = models.TextField(blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # amounts copied from the invoice when the document is issued (it is never recalculated)
    base_amount = models.DecimalField(max_digits=12, decimal_places=2)
    vat_amount = models.DecimalField(max_digits=12, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # the supplier BIN as printed on the latest (re)generation of the PDF
    supplier_bin = models.CharField(max_length=40, blank=True)
    pdf = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    pdf_generated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_mushak63"
        ordering = ["-issued_at", "-seq"]
        constraints = [
            models.UniqueConstraint(
                fields=["payee", "fiscal_year", "seq"], name="finance_mushak_payee_fy_seq"
            ),
            models.CheckConstraint(
                condition=Q(total_amount=F("base_amount") + F("vat_amount") + F("tax_amount")),
                name="finance_mushak_total_check",
            ),
        ]
        indexes = [models.Index(fields=["issued_at"], name="finance_mushak_issued")]

    def __str__(self) -> str:
        return self.serial


class Payment(BaseModel):
    """One attempt to pay (part of) an invoice through a channel (P4.2, DATABASE.md §10).

    ``payment_no`` is the merchant reference sent to the provider. An invoice is marked paid only
    after the provider's server-side ``query`` confirmed status, amount, currency and reference
    (``apps.finance.payments.confirm_with_query``). ``raw_request`` / ``raw_response`` are stored
    with secrets and tokens stripped. History is never deleted: a reversed payment stays."""

    payment_no = models.CharField(max_length=30, unique=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    payer_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    channel = models.CharField(max_length=12, choices=PayChannel.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="BDT")
    status = models.CharField(
        max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.INITIATED
    )
    gateway_txn_id = models.CharField(max_length=100, null=True, blank=True)  # noqa: DJ001  (NULL, not '', so the unique (channel, txn) ignores unset)
    reference = models.CharField(max_length=60, blank=True)  # paper receipt / slip number
    idempotency_key = models.CharField(max_length=80, blank=True)
    redirect_url = models.TextField(blank=True)
    return_url = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    failure_code = models.CharField(max_length=40, blank=True)
    failure_reason = models.CharField(max_length=300, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    last_queried_at = models.DateTimeField(null=True, blank=True)
    raw_request = models.JSONField(default=dict, blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    # bank deposit slip (verified by a tax officer)
    bank_name = models.CharField(max_length=100, blank=True)
    bank_branch = models.CharField(max_length=100, blank=True)
    slip_no = models.CharField(max_length=60, blank=True)
    slip_date = models.DateField(null=True, blank=True)
    slip_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    verified_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    reversed_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    reverse_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        db_table = "finance_payment"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["channel", "gateway_txn_id"],
                condition=Q(gateway_txn_id__isnull=False),
                name="finance_payment_txn_unique",
            ),
            models.UniqueConstraint(
                fields=["invoice"],
                condition=Q(status__in=["INITIATED", "PENDING"], channel__in=list(ONLINE_CHANNELS)),
                name="finance_payment_one_active_online",
            ),
            models.UniqueConstraint(
                fields=["idempotency_key"],
                condition=~Q(idempotency_key=""),
                name="finance_payment_idempotency_unique",
            ),
            models.CheckConstraint(
                condition=Q(amount__gt=0), name="finance_payment_amount_positive"
            ),
        ]
        indexes = [
            models.Index(fields=["status", "paid_at"], name="finance_payment_status_paid"),
            models.Index(fields=["channel", "paid_at"], name="finance_payment_channel_paid"),
        ]

    def __str__(self) -> str:
        return self.payment_no


class Receipt(BaseModel):
    """The receipt of a SUCCESS payment, ``RCP-YYYY-NNNNNN``. ``token`` is what the public verify
    page and the receipt QR carry (it shows only a short summary)."""

    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name="receipt")
    receipt_no = models.CharField(max_length=30, unique=True)
    token = models.CharField(max_length=32, unique=True)
    issued_at = models.DateTimeField()
    file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "finance_receipt"
        ordering = ["-issued_at"]

    def __str__(self) -> str:
        return self.receipt_no


class Refund(BaseModel):
    """Money given back for a payment (W3.2). Asked for by a counter operator of the payee, decided
    by an administrator (``finance.refund_decide``, never the same person), paid out and recorded by
    a third step. The amount includes its share of VAT and Tax; the Mushak-6.3 stays issued."""

    refund_no = models.CharField(max_length=30, unique=True)
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="refunds")
    payee = models.ForeignKey(Payee, on_delete=models.PROTECT, related_name="refunds")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    base_amount = models.DecimalField(max_digits=12, decimal_places=2)
    vat_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    reason = models.TextField()
    status = models.CharField(
        max_length=10, choices=RefundStatus.choices, default=RefundStatus.REQUESTED
    )
    requested_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="+", null=True
    )
    decided_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="+", null=True
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True)
    payout_method = models.CharField(max_length=14, choices=RefundMethod.choices, blank=True)
    payout_ref = models.CharField(max_length=80, blank=True)
    paid_out_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="+", null=True
    )
    paid_out_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_refund"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="finance_refund_amount_pos"),
            models.CheckConstraint(
                condition=Q(amount=F("base_amount") + F("vat_amount") + F("tax_amount")),
                name="finance_refund_parts_add_up",
            ),
        ]
        indexes = [models.Index(fields=["status", "created_at"], name="finance_refund_status")]

    def __str__(self) -> str:
        return self.refund_no


class ReconBatch(BaseModel):
    """One imported channel statement (W3.2), matched against the payments of that channel."""

    channel = models.CharField(max_length=12, choices=PayChannel.choices)
    statement_date = models.DateField()
    file = models.ForeignKey(
        "core.File", on_delete=models.PROTECT, related_name="+", null=True, blank=True
    )
    organisation = models.ForeignKey(
        "iam.Organisation", on_delete=models.PROTECT, related_name="+", null=True, blank=True
    )  # whose batch it is: DSCC's and the Police's statements are kept apart
    status = models.CharField(max_length=10, choices=ReconStatus.choices, default=ReconStatus.OPEN)
    line_count = models.PositiveIntegerField(default=0)
    closed_at = models.DateTimeField(null=True, blank=True)
    # a fingerprint of the statement's rows: the same statement is not imported twice
    content_hash = models.CharField(max_length=64, blank=True)

    class Meta:
        db_table = "finance_recon_batch"
        ordering = ["-statement_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.channel} {self.statement_date}"


class ReconLine(BaseModel):
    """A line of a statement, or a system payment the statement lacks, with how it matched."""

    batch = models.ForeignKey(ReconBatch, on_delete=models.PROTECT, related_name="lines")
    row_no = models.PositiveIntegerField(default=0)  # 0 for a payment the statement lacks
    txn_id = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reference = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=24, choices=LineStatus.choices)
    payment = models.ForeignKey(
        Payment, on_delete=models.PROTECT, related_name="recon_lines", null=True, blank=True
    )
    resolution = models.CharField(
        max_length=10, choices=LineResolution.choices, default=LineResolution.NONE
    )
    note = models.CharField(max_length=300, blank=True)
    resolved_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="+", null=True, blank=True
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_recon_line"
        ordering = ["batch", "row_no", "created_at"]
        indexes = [models.Index(fields=["batch", "status"], name="finance_recon_line_status")]

    def __str__(self) -> str:
        return f"{self.batch_id} {self.txn_id} {self.status}"


class CounterDay(BaseModel):
    """A counter operator's cash day (W3.2): the system's totals, the cash counted, the difference
    and the supervisor's check. A closed day takes no more cash from that operator."""

    operator = models.ForeignKey("iam.User", on_delete=models.PROTECT, related_name="+")
    day = models.DateField()
    status = models.CharField(max_length=10, choices=DayStatus.choices, default=DayStatus.OPEN)
    cash_system = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cash_counted = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    difference = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    totals = models.JSONField(default=dict, blank=True)  # by payee and channel
    note = models.CharField(max_length=300, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        "iam.User", on_delete=models.PROTECT, related_name="+", null=True, blank=True
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "finance_counter_day"
        ordering = ["-day", "operator"]
        constraints = [
            models.UniqueConstraint(fields=["operator", "day"], name="finance_counter_day_unique")
        ]

    def __str__(self) -> str:
        return f"{self.operator_id} {self.day} {self.status}"
