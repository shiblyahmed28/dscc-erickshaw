"""Citizen payments (P4.2): pay an own invoice through a channel, follow the payment, download the
receipt. Everything is limited to the citizen's own invoices and payments (404 otherwise)."""

from typing import Any, cast

from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import links
from apps.core.permissions import IsCitizenUser
from apps.finance import channels, payments
from apps.finance import selectors as finance_selectors
from apps.finance.enums import ONLINE_CHANNELS, OPEN_PAYMENT_STATUSES
from apps.finance.models import Invoice, Payment
from apps.finance.payment_serializers import (
    BankDepositSerializer,
    CitizenPaymentSerializer,
    PayRequestSerializer,
)
from apps.finance.payment_views import payment_queryset, receipt_link
from apps.iam.models import User
from integrations.payments import available_online_channels


def _user(request: Request) -> User:
    return cast(User, request.user)


def _own_invoice(request: Request, pk: Any) -> Invoice:
    invoice = finance_selectors.own_invoices(_user(request)).filter(pk=pk).first()
    if invoice is None:
        raise NotFound()
    return invoice


def _own_payment(request: Request, payment_no: str) -> Payment:
    person_id = getattr(_user(request), "person_id", None)
    payment = (
        payment_queryset().filter(payment_no=payment_no, payer_person_id=person_id).first()
        if person_id is not None  # never match payments that have no payer
        else None
    )
    if payment is None:
        raise NotFound()
    return payment


class _CitizenView(APIView):
    permission_classes = [IsCitizenUser]


class PayChannelsView(_CitizenView):
    """``GET /citizen/pay/channels/``: what the Pay page may offer (enabled channels only)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(
            {
                "online": available_online_channels(),
                "channels": channels.listing(),  # the buttons with name, logo and how they work
                "bank_deposit": True,
                "mock": settings.PAYMENT_MODE == "mock",
            }
        )


class InvoicePayView(_CitizenView):
    """``POST /citizen/invoices/{id}/pay/`` ``{channel}``: start paying the whole balance. Send an
    ``Idempotency-Key`` header to make a retry safe."""

    @extend_schema(request=PayRequestSerializer, responses={201: CitizenPaymentSerializer})
    def post(self, request: Request, pk: Any) -> Response:
        body = PayRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        invoice = _own_invoice(request, pk)
        base = links.citizen_base()
        payment = payments.start_online_payment(
            actor=_user(request),
            invoice_id=invoice.pk,
            channel=body.validated_data["channel"],
            return_url=f"{base}/citizen/payments/return",
            idempotency_key=request.headers.get("Idempotency-Key", ""),
            request=request,
        )
        data = dict(CitizenPaymentSerializer(payment_queryset().get(pk=payment.pk)).data)
        data["redirect_url"] = payment.redirect_url
        return Response(data, status=201)


class InvoiceBankDepositView(_CitizenView):
    """``POST /citizen/invoices/{id}/bank-deposit/``: the slip details; it waits for a tax
    officer to verify it."""

    @extend_schema(request=BankDepositSerializer, responses={201: CitizenPaymentSerializer})
    def post(self, request: Request, pk: Any) -> Response:
        body = BankDepositSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        invoice = _own_invoice(request, pk)
        slip = d["slip_file_id"]
        if slip is not None:
            from apps.core.models import File

            if not File.objects.filter(pk=slip, uploaded_by=_user(request)).exists():
                raise NotFound()
        payment = payments.submit_bank_deposit(
            actor=_user(request),
            invoice_id=invoice.pk,
            bank_name=d["bank_name"],
            bank_branch=d["bank_branch"],
            slip_no=d["slip_no"],
            slip_date=d["slip_date"],
            amount=d["amount"],
            slip_file_id=slip,
            request=request,
        )
        return Response(
            CitizenPaymentSerializer(payment_queryset().get(pk=payment.pk)).data, status=201
        )


class PaymentsView(_CitizenView):
    """``GET /citizen/payments/``: the citizen's own payments, newest first."""

    @extend_schema(responses={200: CitizenPaymentSerializer(many=True)})
    def get(self, request: Request) -> Response:
        person_id = getattr(_user(request), "person_id", None)
        rows = list(
            payment_queryset().filter(payer_person_id=person_id)[:100]
            if person_id is not None
            else []
        )
        return Response(CitizenPaymentSerializer(rows, many=True).data)


class PaymentStatusView(_CitizenView):
    """``GET /citizen/payments/{payment_no}/``: the status the return page polls. An open online
    payment is confirmed with the provider on the way (the same query the poller makes)."""

    @extend_schema(responses={200: CitizenPaymentSerializer})
    def get(self, request: Request, payment_no: str) -> Response:
        payment = _own_payment(request, payment_no)
        if payment.status in OPEN_PAYMENT_STATUSES and payment.channel in {
            c.value for c in ONLINE_CHANNELS
        }:
            payments.confirm_with_query(payment.pk, actor=_user(request), request=request)
            payment = _own_payment(request, payment_no)
        return Response(CitizenPaymentSerializer(payment).data)


class PaymentReceiptView(_CitizenView):
    """``GET /citizen/payments/{payment_no}/receipt/``: a short-lived link to the receipt PDF."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, payment_no: str) -> Response:
        payment = _own_payment(request, payment_no)
        receipt = getattr(payment, "receipt", None)
        if receipt is None:
            raise NotFound()
        return Response(receipt_link(receipt, actor=_user(request), request=request))
