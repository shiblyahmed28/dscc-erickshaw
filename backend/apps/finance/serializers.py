from typing import Any

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers as s

from apps.core.config_views import version_status

from .enums import OPEN_INVOICE_STATUSES, FeeCode
from .models import FeeType, Invoice, InvoiceLine, TaxSetting


class FeeVersionSerializer(s.ModelSerializer[FeeType]):
    amount = s.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=True, read_only=True)
    status = s.SerializerMethodField()
    editable = s.SerializerMethodField()

    class Meta:
        model = FeeType
        fields = [
            "id",
            "code",
            "name_bn",
            "name_en",
            "amount",
            "passenger_capacity",
            "gazette_ref",
            "is_active",
            "vat_applicable",
            "tax_applicable",
            "note_bn",
            "note_en",
            "effective_from",
            "effective_to",
            "status",
            "editable",
        ]
        read_only_fields = fields

    def get_status(self, obj: FeeType) -> str:
        return version_status(obj, timezone.localdate())

    def get_editable(self, obj: FeeType) -> bool:
        return bool(obj.effective_from > timezone.localdate())


class FeeChangeSerializer(s.Serializer[Any]):
    # a string or number: parsed to Decimal by the service (never a float)
    amount = s.JSONField()
    effective_from = s.DateField()
    gazette_ref = s.CharField(max_length=120, allow_blank=True)
    reason = s.CharField(max_length=500, allow_blank=True)
    is_active = s.BooleanField(required=False, allow_null=True, default=None)
    vat_applicable = s.BooleanField(required=False, allow_null=True, default=None)
    tax_applicable = s.BooleanField(required=False, allow_null=True, default=None)


class FeeEditSerializer(s.Serializer[Any]):
    amount = s.JSONField(required=False)
    effective_from = s.DateField(required=False)
    gazette_ref = s.CharField(max_length=120, required=False, allow_blank=True)
    is_active = s.BooleanField(required=False)
    vat_applicable = s.BooleanField(required=False)
    tax_applicable = s.BooleanField(required=False)
    reason = s.CharField(max_length=500, allow_blank=True)


class FeeReasonSerializer(s.Serializer[Any]):
    reason = s.CharField(max_length=500, allow_blank=True)


# ------------------------------------------------------------------ invoices (P4.1)


class InvoiceLineSerializer(s.ModelSerializer[InvoiceLine]):
    class Meta:
        model = InvoiceLine
        fields = [
            "code",
            "description_bn",
            "description_en",
            "quantity",
            "unit_amount",
            "vat_rate",
            "vat_amount",
            "tax_mode",
            "tax_rate",
            "tax_amount",
            "vat_label_bn",
            "vat_label_en",
            "tax_label_bn",
            "tax_label_en",
            "line_total",
        ]
        read_only_fields = fields


class InvoiceSerializer(s.ModelSerializer[Invoice]):
    payer = s.SerializerMethodField()
    registration_no = s.CharField(source="registration.registration_no", default=None)
    application_no = s.CharField(source="application.application_no", default=None)
    lines = InvoiceLineSerializer(many=True, read_only=True)
    balance = s.SerializerMethodField()
    is_overdue = s.SerializerMethodField()
    can_mock_pay = s.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "invoice_no",
            "kind",
            "status",
            "payer",
            "registration_id",
            "registration_no",
            "application_id",
            "application_no",
            "issue_date",
            "due_date",
            "subtotal",
            "vat_total",
            "tax_total",
            "show_tax",
            "penalty",
            "discount",
            "total",
            "paid_total",
            "balance",
            "paid_channel",
            "paid_ref",
            "paid_at",
            "cancel_reason",
            "note",
            "is_overdue",
            "can_mock_pay",
            "lines",
            "created_at",
        ]
        read_only_fields = fields

    def get_payer(self, obj: Invoice) -> dict[str, str] | None:
        p = obj.payer_person
        return None if p is None else {"id": str(p.pk), "name_bn": p.name_bn, "name_en": p.name_en}

    def get_balance(self, obj: Invoice) -> str:
        return f"{obj.balance:.2f}"

    def get_is_overdue(self, obj: Invoice) -> bool:
        return obj.status in OPEN_INVOICE_STATUSES and obj.due_date < timezone.localdate()

    def get_can_mock_pay(self, obj: Invoice) -> bool:
        return settings.PAYMENT_MODE == "mock" and obj.status in OPEN_INVOICE_STATUSES


class InvoiceLineInput(s.Serializer[Any]):
    code = s.ChoiceField(choices=FeeCode.choices)
    quantity = s.IntegerField(min_value=1, max_value=50, default=1)


class InvoiceCreateSerializer(s.Serializer[Any]):
    payer_person_id = s.UUIDField()
    registration_id = s.UUIDField(required=False, allow_null=True)
    lines = InvoiceLineInput(many=True, allow_empty=False)
    due_date = s.DateField(required=False)
    note = s.CharField(max_length=200, required=False, allow_blank=True, default="")


class InvoiceCancelSerializer(s.Serializer[Any]):
    reason = s.CharField(max_length=300)


# ------------------------------------------------------------------ VAT and Tax (R4.1)


class TaxVersionSerializer(s.ModelSerializer[TaxSetting]):
    status = s.SerializerMethodField()
    editable = s.SerializerMethodField()

    class Meta:
        model = TaxSetting
        fields = [
            "id",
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
            "status",
            "editable",
        ]
        read_only_fields = fields

    def get_status(self, obj: TaxSetting) -> str:
        return version_status(obj, timezone.localdate())

    def get_editable(self, obj: TaxSetting) -> bool:
        return bool(obj.effective_from > timezone.localdate())


class TaxChangeSerializer(s.Serializer[Any]):
    # strings or numbers: parsed to Decimal by the service (never a float)
    vat_rate = s.JSONField()
    tax_mode = s.ChoiceField(choices=["PERCENT", "FIXED"])
    tax_value = s.JSONField()
    vat_label_bn = s.CharField(max_length=40)
    vat_label_en = s.CharField(max_length=40)
    tax_label_bn = s.CharField(max_length=40)
    tax_label_en = s.CharField(max_length=40)
    show_tax_when_zero = s.BooleanField(default=False)
    effective_from = s.DateField()
    gazette_ref = s.CharField(max_length=120, allow_blank=True)
    reason = s.CharField(max_length=500, allow_blank=True)


class TaxPreviewSerializer(s.Serializer[Any]):
    amount = s.JSONField()
    quantity = s.IntegerField(min_value=1, max_value=50, default=1)
    vat_rate = s.JSONField()
    tax_mode = s.ChoiceField(choices=["PERCENT", "FIXED"])
    tax_value = s.JSONField()
    vat_applicable = s.BooleanField(default=True)
    tax_applicable = s.BooleanField(default=True)


class QuoteInputSerializer(s.Serializer[Any]):
    lines = InvoiceLineInput(many=True, allow_empty=False)
    on = s.DateField(required=False)
