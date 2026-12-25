"""Payment API (P4.2): staff payments, counter cash, bank deposits, receipts, the provider
callback, the browser return and the mock gateway's hosted checkout page."""

import html
from typing import Any, cast
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle, ScopedRateThrottle
from rest_framework.views import APIView

from apps.core import audit, links, storage
from apps.core.enums import AuditAction
from apps.core.permissions import HasPermission, user_has_permission
from apps.iam.models import User

from . import channels, payees, payments, receipts, selectors
from .enums import ONLINE_CHANNELS, PayChannel
from .models import Invoice, Payment, Receipt
from .payment_serializers import (
    BankDepositSerializer,
    CashRequestSerializer,
    PaymentSerializer,
    PayOrderSerializer,
    PayRequestSerializer,
    ReasonSerializer,
    VerifySerializer,
)

REVENUE = "page.revenue"
PAY_COUNTER = "payment.record_counter"
REVERSE = "payment.reverse"
RECON = "reconciliation.manage"


def _user(request: Request) -> User:
    return cast(User, request.user)


def payment_queryset() -> QuerySet[Payment]:
    return Payment.objects.select_related("invoice", "payer_person").select_related("receipt")


def visible_payments(user: User) -> QuerySet[Payment]:
    """Payments of the invoices the user may see (``page.revenue`` scope)."""
    return payment_queryset().filter(invoice__in=selectors.visible_invoices(user).values("pk"))


def receipt_link(receipt: Receipt, *, actor: Any, request: Request | None = None) -> dict[str, Any]:
    """The receipt's PDF link, and the public page its QR opens.

    The two links are different on purpose: ``url`` is the signed link to the PDF (a short-lived
    file link, for the officer's own download), while ``verify_url`` is the **public** page the
    receipt's QR points at — the same URL the PDF's QR encodes (X9.1 H.4 (3), ADR-X73). The
    payer may open it without a login (ADR-X12), so it is handed out with the PDF link.
    """
    file = receipts.ensure_pdf(receipt, actor=actor)
    url, expires = storage.presign_get(file.object_key, file.original_name)
    audit.record(
        actor=actor,
        action=AuditAction.EXPORT,
        entity="finance.receipt",
        entity_id=receipt.pk,
        after={"document": "receipt_pdf", "receipt_no": receipt.receipt_no},
        request=request,
    )
    return {
        "url": url,
        "expires_at": expires.isoformat(),
        "receipt_no": receipt.receipt_no,
        "verify_url": receipts.verify_url(receipt.token),
    }


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Payments of the zones the user may see; counter and bank actions need their permissions."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": REVENUE,
        "retrieve": REVENUE,
        "requery": (PAY_COUNTER, RECON),
        "reverse": REVERSE,
        "verify": (PAY_COUNTER, RECON),
        "counter": PAY_COUNTER,
        "bank_deposit": PAY_COUNTER,
        "pay_order": PAY_COUNTER,
    }
    serializer_class = PaymentSerializer

    def get_queryset(self) -> QuerySet[Payment]:
        qs = visible_payments(_user(self.request))
        p = self.request.query_params
        if p.get("channel"):
            qs = qs.filter(channel=p["channel"])
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("invoice"):
            qs = qs.filter(invoice_id=p["invoice"])
        if p.get("zone"):
            qs = qs.filter(invoice__registration__op_zone__code=p["zone"]) | qs.filter(
                invoice__application__op_zone__code=p["zone"]
            )
        if p.get("from"):
            qs = qs.filter(created_at__date__gte=p["from"])
        if p.get("to"):
            qs = qs.filter(created_at__date__lte=p["to"])
        if p.get("search"):
            term = p["search"].strip()
            qs = qs.filter(Q(payment_no__icontains=term) | Q(invoice__invoice_no__icontains=term))
        if p.get("awaiting_verification") in ("1", "true"):
            qs = qs.filter(channel=PayChannel.BANK, status="PENDING")
        return qs.distinct()

    def get_serializer_context(self) -> dict[str, Any]:
        ctx = dict(super().get_serializer_context())
        ctx["show_raw"] = user_has_permission(_user(self.request), RECON)
        return ctx

    @extend_schema(request=None, responses={200: PaymentSerializer})
    @action(detail=True, methods=["post"])
    def requery(self, request: Request, pk: str) -> Response:
        """Ask the provider again (the poller does this every 5 minutes)."""
        payment = self.get_object()
        payment = payments.confirm_with_query(payment.pk, actor=_user(request), request=request)
        return Response(self.get_serializer(self.get_queryset().get(pk=payment.pk)).data)

    @extend_schema(request=ReasonSerializer, responses={200: PaymentSerializer})
    @action(detail=True, methods=["post"])
    def reverse(self, request: Request, pk: str) -> Response:
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = payments.reverse_payment(
            actor=_user(request),
            payment_id=self.get_object().pk,
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=payment.pk)).data)

    @extend_schema(request=VerifySerializer, responses={200: PaymentSerializer})
    @action(detail=True, methods=["post"])
    def verify(self, request: Request, pk: str) -> Response:
        """A tax officer verifies a bank deposit slip: needs both the counter and the
        reconciliation permission."""
        if not (
            user_has_permission(_user(request), PAY_COUNTER)
            and user_has_permission(_user(request), RECON)
        ):
            raise PermissionDenied()
        body = VerifySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = payments.verify_bank_deposit(
            actor=_user(request),
            payment_id=self.get_object().pk,
            approve=body.validated_data["approve"],
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=payment.pk)).data)

    @extend_schema(request=CashRequestSerializer, responses={201: PaymentSerializer})
    @action(detail=False, methods=["post"])
    def counter(self, request: Request) -> Response:
        """The counter takes the exact balance in cash: SUCCESS at once, receipt made."""
        body = CashRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        payees.assert_may_record(_user(request), self._invoice(request, d["invoice_id"]))
        payment = payments.record_cash(
            actor=_user(request),
            invoice_id=d["invoice_id"],
            amount=d["amount"],
            reference=d["reference"],
            request=request,
        )
        return Response(self.get_serializer(payment_queryset().get(pk=payment.pk)).data, status=201)

    @extend_schema(request=BankDepositSerializer, responses={201: PaymentSerializer})
    @action(detail=False, methods=["post"], url_path="bank-deposit")
    def bank_deposit(self, request: Request) -> Response:
        """An operator records a deposit slip; it waits for a tax officer to verify it."""
        body = BankDepositSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        if not d.get("invoice_id"):
            raise NotFound()
        payees.assert_may_record(_user(request), self._invoice(request, d["invoice_id"]))
        payment = payments.submit_bank_deposit(
            actor=_user(request),
            invoice_id=d["invoice_id"],
            bank_name=d["bank_name"],
            bank_branch=d["bank_branch"],
            slip_no=d["slip_no"],
            slip_date=d["slip_date"],
            amount=d["amount"],
            slip_file_id=d["slip_file_id"],
            request=request,
        )
        return Response(self.get_serializer(payment_queryset().get(pk=payment.pk)).data, status=201)

    @extend_schema(request=PayOrderSerializer, responses={201: PaymentSerializer})
    @action(detail=False, methods=["post"], url_path="pay-order")
    def pay_order(self, request: Request) -> Response:
        """An operator of the payee records a pay order (number, bank, branch, date, scan): the
        exact balance is paid at once. DSCC fees need ``payment.record_dscc``, the treasury's
        ``payment.record_police``."""
        body = PayOrderSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        self._invoice(request, d["invoice_id"])
        payment = payments.record_pay_order(
            actor=_user(request),
            invoice_id=d["invoice_id"],
            order_no=d["order_no"],
            bank_name=d["bank_name"],
            bank_branch=d["bank_branch"],
            order_date=d["order_date"],
            amount=d["amount"],
            scan_file_id=d["scan_file_id"],
            request=request,
        )
        return Response(self.get_serializer(payment_queryset().get(pk=payment.pk)).data, status=201)

    def _invoice(self, request: Request, pk: Any) -> Invoice:
        """The invoice the counter may take money for: in the scope of ``payment.record_counter``
        (the right in use), not of ``page.revenue`` (X10.3 audit)."""
        invoice = selectors.visible_invoices(_user(request), PAY_COUNTER).filter(pk=pk).first()
        if invoice is None:
            raise NotFound()
        return invoice


class ChannelsView(APIView):
    """``GET /finance/channels/``: the buttons of the payment page for staff (``page.revenue``)."""

    permission_classes = [HasPermission]
    permission_map = {"get": REVENUE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response({"channels": channels.listing()})


class PayeesView(APIView):
    """``GET /finance/payees/``: the payees and which of them the user may record payments for."""

    permission_classes = [HasPermission]
    permission_map = {"get": REVENUE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        from .models import Payee

        user = _user(request)
        return Response(
            {
                "payees": [
                    {
                        "code": p.code,
                        "name_bn": p.name_bn,
                        "name_en": p.name_en,
                        "bin": p.bin_number,
                        "may_record": payees.may_record(user, p),
                    }
                    for p in Payee.objects.filter(is_active=True)
                ]
            }
        )


class InvoicePayView(APIView):
    """``POST /finance/invoices/{id}/pay/``: staff start an online payment for an invoice in
    their scope (the payer then completes it at the provider)."""

    permission_classes = [HasPermission]
    permission_map = {"post": PAY_COUNTER}

    @extend_schema(request=PayRequestSerializer, responses={201: PaymentSerializer})
    def post(self, request: Request, pk: str) -> Response:
        body = PayRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        invoice = selectors.visible_invoices(_user(request)).filter(pk=pk).first()
        if invoice is None:
            raise NotFound()
        payment = payments.start_online_payment(
            actor=_user(request),
            invoice_id=invoice.pk,
            channel=body.validated_data["channel"],
            return_url=f"{links.officer_base()}/officer/payments",
            idempotency_key=request.headers.get("Idempotency-Key", ""),
            request=request,
        )
        return Response(PaymentSerializer(payment_queryset().get(pk=payment.pk)).data, status=201)


class ReceiptPdfView(APIView):
    """``GET /finance/receipts/{id}/pdf/``: a short-lived link to a receipt in the user's scope."""

    permission_classes = [HasPermission]
    permission_map = {"get": REVENUE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        receipt = Receipt.objects.filter(
            pk=pk, payment__in=visible_payments(_user(request)).values("pk")
        ).first()
        if receipt is None:
            raise NotFound()
        return Response(receipt_link(receipt, actor=_user(request), request=request))


# ------------------------------------------------------------------ provider-facing endpoints


def _client_ip(request: Request) -> str:
    """The caller's address as DRF resolves it behind our one trusted proxy (``NUM_PROXIES``);
    a spoofed ``X-Forwarded-For`` from the internet cannot pick the address."""
    return str(BaseThrottle().get_ident(request) or "")


def _allowed(channel: str, ip: str) -> bool:
    """``PAYMENT_CALLBACK_ALLOWED_IPS`` is ``CHANNEL:ip,CHANNEL:ip``; a channel with no entry is
    open (the signature and the query are the real checks)."""
    pairs = [
        p.split(":", 1) for p in str(settings.PAYMENT_CALLBACK_ALLOWED_IPS).split(",") if ":" in p
    ]
    allowed = {addr.strip() for ch, addr in pairs if ch.strip().upper() == channel}
    return not allowed or ip in allowed


class PaymentCallbackView(APIView):
    """``POST /finance/callbacks/{channel}/``: the provider's server-to-server notification.
    Public (no login), no CSRF, throttled; the gateway verifies it, then ``query`` decides."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_callback"

    @extend_schema(request=dict, responses={200: dict})
    def post(self, request: Request, channel: str) -> Response:
        channel = channel.upper()
        if channel not in {c.value for c in ONLINE_CHANNELS} or not _allowed(
            channel, _client_ip(request)
        ):
            raise NotFound()
        body = {k: v for k, v in request.data.items()} if hasattr(request.data, "items") else {}
        headers = {k: v for k, v in request.headers.items()}
        payment = payments.handle_callback(
            channel=channel, body=body, headers=headers, request=request
        )
        return Response({"status": payment.status if payment else "IGNORED"})


class BrowserReturnView(APIView):
    """``GET /finance/return/{channel}/``: the payer's browser comes back from the provider. The
    parameters are only hints: the payment is confirmed with the gateway's query, then the
    browser is sent on to the page it started from."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_callback"

    @extend_schema(responses={302: None})
    def get(self, request: Request, channel: str) -> HttpResponse:
        from integrations.payments import ChannelNotAvailable, get_gateway

        channel = channel.upper()
        params = {k: v for k, v in request.query_params.items()}
        try:
            ref = get_gateway(channel).handle_return(params).merchant_ref
        except ChannelNotAvailable as exc:
            raise NotFound() from exc
        payment = Payment.objects.filter(payment_no=ref, channel=channel).first()
        if payment is None:
            raise NotFound()
        payments.handle_return(payment_no=payment.payment_no, params=params)
        return HttpResponseRedirect(_safe_return(payment))


def _safe_return(payment: Payment) -> str:
    """The page the payer started from, only ever on our own host: an absolute URL must be on
    one of our portal origins, a relative one a plain ``/path`` (no ``//``, no backslash, no
    whitespace or control characters)."""
    fallback = f"{links.citizen_base()}/citizen/payments/return"
    target = payment.return_url or fallback
    if any(ch in target for ch in "\\") or any(ord(ch) < 33 or ord(ch) == 127 for ch in target):
        target = fallback
    else:
        parts = urlsplit(target)
        relative_ok = not parts.scheme and not parts.netloc and target.startswith("/")
        absolute_ok = any(
            (parts.scheme, parts.netloc) == (urlsplit(o).scheme, urlsplit(o).netloc)
            for o in links.allowed_origins()
        )
        if target.startswith("//") or not (relative_ok or absolute_ok):
            target = fallback
    sep = "&" if "?" in target else "?"
    return f"{target}{sep}{urlencode({'payment': payment.payment_no})}"


class MockCheckoutView(APIView):
    """``/finance/mock-gateway/checkout/{payment_no}/``: the mock provider's hosted checkout
    (``PAYMENT_MODE=mock`` only, 404 otherwise). The buttons: Success / Fail / Cancel / Delay."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes: list[Any] = []  # development mock only (refused outside mock mode)

    def _payment(self, payment_no: str) -> Payment:
        if settings.PAYMENT_MODE != "mock":
            raise NotFound()
        payment = Payment.objects.select_related("invoice").filter(payment_no=payment_no).first()
        if payment is None or payment.channel not in {c.value for c in ONLINE_CHANNELS}:
            raise NotFound()
        return payment

    @extend_schema(responses={200: None})
    def get(self, request: HttpRequest, payment_no: str) -> HttpResponse:
        payment = self._payment(payment_no)
        label_bn, label_en = receipts.CHANNEL_LABELS.get(payment.channel, ("", payment.channel))
        buttons = "".join(
            f'<button name="outcome" value="{value}" style="{style}">{bn} · {en}</button>'
            for value, bn, en, style in (
                ("SUCCESS", "সফল", "Success", "background:#0b6b4f;color:#fff"),
                ("FAILED", "ব্যর্থ", "Fail", "background:#b3261e;color:#fff"),
                ("CANCELLED", "বাতিল", "Cancel", "background:#555;color:#fff"),
                ("DELAY", "দেরি", "Delay", "background:#8a6d00;color:#fff"),
            )
        )
        page = f"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(label_en)} · Test checkout</title>
<style>body{{font-family:system-ui,sans-serif;max-width:30rem;margin:2rem auto;padding:0 1rem}}
button{{display:block;width:100%;min-height:44px;margin:.5rem 0;border:0;
border-radius:.5rem;font-size:1rem;cursor:pointer}}
.box{{border:1px solid #9bb;border-radius:.75rem;padding:1rem;margin-bottom:1rem}}</style></head>
<body><h1>{html.escape(label_bn)} · {html.escape(label_en)}</h1>
<p>পরীক্ষামূলক পেমেন্ট পাতা · Test payment page (no real money)</p>
<div class="box"><b>{html.escape(payment.invoice.invoice_no)}</b><br>
৳ {payment.amount} {html.escape(payment.currency)}<br>
<small>{html.escape(payment.payment_no)}</small></div>
<form method="post">{buttons}</form></body></html>"""
        return HttpResponse(page, content_type="text/html; charset=utf-8")

    @extend_schema(responses={302: None})
    def post(self, request: HttpRequest, payment_no: str) -> HttpResponse:
        payment = self._payment(payment_no)
        outcome = str(request.POST.get("outcome", "")).upper()
        payments.mock_checkout_action(payment_no=payment.payment_no, outcome=outcome)
        params = {
            "ref": payment.payment_no,
            "outcome": outcome,
            "txn": f"MOCKTXN-{payment.payment_no}",
        }
        return HttpResponseRedirect(
            f"{payments.backend_return_url(payment.channel)}?{urlencode(params)}"
        )


class AppPaidView(APIView):
    """``GET /public/app/paid/``: where the provider sends a payer who came from the mobile app
    (M3.3). It says to go back and nothing about the payment: the app asks for that itself."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes: list[Any] = []  # a fixed page: nothing is read and nothing is told

    @extend_schema(responses={200: None})
    def get(self, request: HttpRequest) -> HttpResponse:
        page = """<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>অ্যাপে ফিরুন · Back to the app</title>
<style>body{font-family:system-ui,sans-serif;max-width:30rem;margin:3rem auto;padding:0 1rem;
text-align:center;font-size:1.1rem}</style></head>
<body><h1>অ্যাপে ফিরুন</h1><p>এই পাতা বন্ধ করুন। পরিশোধের ফল অ্যাপে দেখা যাবে।</p>
<p lang="en">Close this page. The app shows the result of your payment.</p></body></html>"""
        return HttpResponse(page, content_type="text/html; charset=utf-8")


class PublicReceiptView(APIView):
    """``GET /public/receipts/{token}/``: the summary a receipt QR opens (no login; the payer's
    name in full, ADR-X12)."""

    authentication_classes: list[Any] = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public_receipt"

    @extend_schema(responses={200: dict})
    def get(self, request: Request, token: str) -> Response:
        data = receipts.public_summary(token)
        if data is None:
            raise NotFound()
        return Response(data)
