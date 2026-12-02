"""``GET /api/v1/citizen/cases/`` (X4.1): the citizen's own cases and fines ("মামলা ও জরিমানা").

A citizen sees a case they pay, one about a vehicle they owned when it was filed, or one that names
them as the driver; never anybody else's. Only the payer gets the invoice and the receipts, and
only the vehicle's owner is told who else pays. Officers' notes, photos and names are not sent."""

from typing import Any, cast

from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsCitizenUser
from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.finance.models import Payment
from apps.iam.models import User

from . import selectors
from .enums import CaseStatus, PayerRole
from .models import EnfCase

LIMIT = 100


class CitizenCaseInvoiceSerializer(serializers.Serializer[Any]):
    id = serializers.UUIDField()
    invoice_no = serializers.CharField()
    status = serializers.CharField()
    total = serializers.CharField()
    balance = serializers.CharField()
    due_date = serializers.DateField()
    is_overdue = serializers.BooleanField()
    can_pay = serializers.BooleanField()


class CitizenReceiptSerializer(serializers.Serializer[Any]):
    payment_no = serializers.CharField()
    receipt_no = serializers.CharField()


class CitizenCaseSerializer(serializers.Serializer[Any]):
    case_no = serializers.CharField()
    offence_bn = serializers.CharField(source="offence_type.title_bn")
    offence_en = serializers.CharField(source="offence_type.title_en")
    status = serializers.ChoiceField(choices=CaseStatus.choices)
    subject_type = serializers.CharField()
    plate_bn = serializers.SerializerMethodField()
    plate_en = serializers.SerializerMethodField()
    licence_no = serializers.CharField(allow_blank=True)
    place = serializers.CharField()
    occurred_at = serializers.DateTimeField(allow_null=True)
    filed_at = serializers.DateTimeField()
    fine_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    i_pay = serializers.SerializerMethodField()
    payer_role = serializers.ChoiceField(choices=PayerRole.choices, allow_blank=True)
    payer_name_bn = serializers.SerializerMethodField()
    payer_name_en = serializers.SerializerMethodField()
    invoice = serializers.SerializerMethodField()
    receipts = serializers.SerializerMethodField()

    def _me(self) -> Any:
        return self.context["person_id"]

    def get_plate_bn(self, obj: EnfCase) -> str:
        return obj.registration.plate_no_bn if obj.registration else ""

    def get_plate_en(self, obj: EnfCase) -> str:
        return obj.registration.plate_no_en if obj.registration else ""

    def get_i_pay(self, obj: EnfCase) -> bool:
        return obj.owner_person_id == self._me()

    def _informed_payer(self, obj: EnfCase) -> Any:
        """The payer, shown only to the vehicle's owner when somebody else pays."""
        if obj.vehicle_owner_person_id != self._me() or obj.owner_person_id == self._me():
            return None
        return obj.owner_person

    def get_payer_name_bn(self, obj: EnfCase) -> str:
        person = self._informed_payer(obj)
        return person.name_bn if person else ""

    def get_payer_name_en(self, obj: EnfCase) -> str:
        person = self._informed_payer(obj)
        return (person.name_en or person.name_bn) if person else ""

    @extend_schema_field(CitizenCaseInvoiceSerializer(allow_null=True))
    def get_invoice(self, obj: EnfCase) -> dict[str, Any] | None:
        invoice = obj.fine_invoice
        if invoice is None or invoice.payer_person_id != self._me():
            return None
        open_ = invoice.status in OPEN_INVOICE_STATUSES
        return {
            "id": str(invoice.pk),
            "invoice_no": invoice.invoice_no,
            "status": invoice.status,
            "total": f"{invoice.total:.2f}",
            "balance": f"{invoice.total - invoice.paid_total if open_ else 0:.2f}",
            "due_date": invoice.due_date.isoformat(),
            "is_overdue": open_ and invoice.due_date < timezone.localdate(),
            "can_pay": open_,
        }

    @extend_schema_field(CitizenReceiptSerializer(many=True))
    def get_receipts(self, obj: EnfCase) -> list[dict[str, str]]:
        return self.context["receipts"].get(obj.fine_invoice_id, [])


def _receipts(person_id: Any, cases: list[EnfCase]) -> dict[Any, list[dict[str, str]]]:
    """The citizen's own receipts of these cases' invoices, in one query."""
    found: dict[Any, list[dict[str, str]]] = {}
    rows = (
        Payment.objects.select_related("receipt")
        .filter(
            payer_person_id=person_id,
            invoice_id__in=[c.fine_invoice_id for c in cases if c.fine_invoice_id],
            receipt__isnull=False,
        )
        .order_by("created_at")
    )
    for payment in rows:
        found.setdefault(payment.invoice_id, []).append(
            {"payment_no": payment.payment_no, "receipt_no": payment.receipt.receipt_no}
        )
    return found


class CitizenCasesView(APIView):
    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: CitizenCaseSerializer(many=True)})
    def get(self, request: Request) -> Response:
        person_id = cast(User, request.user).person_id
        cases = list(selectors.citizen_cases(person_id)[:LIMIT])
        context = {"person_id": person_id, "receipts": _receipts(person_id, cases)}
        return Response(CitizenCaseSerializer(cases, many=True, context=context).data)
