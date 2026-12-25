"""Serializers of the payment API (P4.2). Staff see more than citizens; secrets never appear."""

from typing import Any

from rest_framework import serializers as s

from .enums import ONLINE_CHANNELS, PayChannel
from .models import Payment


def _name(person: Any) -> dict[str, str] | None:
    return {"bn": person.name_bn, "en": person.name_en} if person else None


class PaymentSerializer(s.ModelSerializer[Payment]):
    invoice_id = s.UUIDField(read_only=True)
    invoice_no = s.CharField(source="invoice.invoice_no", read_only=True)
    payer = s.SerializerMethodField()
    receipt = s.SerializerMethodField()
    raw = s.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "id", "payment_no", "invoice_id", "invoice_no", "payer", "channel", "amount",
            "currency", "status", "gateway_txn_id", "reference", "paid_at", "failure_code",
            "failure_reason", "bank_name", "bank_branch", "slip_no", "slip_date", "slip_file",
            "verified_at", "reversed_at", "reverse_reason", "created_at", "receipt", "raw",
        ]  # fmt: skip
        read_only_fields = fields

    def get_payer(self, obj: Payment) -> dict[str, str] | None:
        return _name(obj.payer_person)

    def get_receipt(self, obj: Payment) -> dict[str, str] | None:
        receipt = getattr(obj, "receipt", None)
        return {"id": str(receipt.pk), "receipt_no": receipt.receipt_no} if receipt else None

    def get_raw(self, obj: Payment) -> dict[str, Any] | None:
        """The scrubbed provider payloads, only for holders of ``reconciliation.manage``."""
        if not self.context.get("show_raw"):
            return None
        return {"request": obj.raw_request, "response": obj.raw_response}


class CitizenPaymentSerializer(s.ModelSerializer[Payment]):
    invoice_no = s.CharField(source="invoice.invoice_no", read_only=True)
    receipt_id = s.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "payment_no", "invoice_no", "channel", "amount", "currency", "status", "paid_at",
            "failure_code", "instructions", "created_at", "receipt_id",
        ]  # fmt: skip
        read_only_fields = fields

    def get_receipt_id(self, obj: Payment) -> str | None:
        receipt = getattr(obj, "receipt", None)
        return str(receipt.pk) if receipt else None


class PayRequestSerializer(s.Serializer[None]):
    # Every online channel of the enum (W3.1 added banks, EkPay and DBBL); which of them are
    # offered right now is checked by the view. MOCK is not something a payer picks.
    channel = s.ChoiceField(choices=[c.value for c in ONLINE_CHANNELS if c != PayChannel.MOCK])
    # the mobile app: the browser tab ends on a page that needs no sign-in (M3.3)
    from_app = s.BooleanField(default=False)


class CashRequestSerializer(s.Serializer[None]):
    invoice_id = s.UUIDField()
    amount = s.DecimalField(max_digits=12, decimal_places=2)
    reference = s.CharField(max_length=60, required=False, allow_blank=True, default="")


class BankDepositSerializer(s.Serializer[None]):
    invoice_id = s.UUIDField(required=False)  # staff: in the body; citizens: from the URL
    bank_name = s.CharField(max_length=100)
    bank_branch = s.CharField(max_length=100, required=False, allow_blank=True, default="")
    slip_no = s.CharField(max_length=60)
    slip_date = s.DateField()
    amount = s.DecimalField(max_digits=12, decimal_places=2)
    slip_file_id = s.UUIDField(required=False, allow_null=True, default=None)


class PayOrderSerializer(s.Serializer[None]):
    """A pay order handed in at the counter (W3.1): its number, bank, branch, date and a scan."""

    invoice_id = s.UUIDField()
    order_no = s.CharField(max_length=60)
    bank_name = s.CharField(max_length=100)
    bank_branch = s.CharField(max_length=100)
    order_date = s.DateField()
    amount = s.DecimalField(max_digits=12, decimal_places=2)
    scan_file_id = s.UUIDField(required=False, allow_null=True, default=None)


class VerifySerializer(s.Serializer[None]):
    approve = s.BooleanField()
    reason = s.CharField(max_length=300, required=False, allow_blank=True, default="")


class ReasonSerializer(s.Serializer[None]):
    reason = s.CharField(max_length=300)
