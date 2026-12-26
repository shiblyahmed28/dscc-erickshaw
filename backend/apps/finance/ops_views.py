"""Finance operations API (W3.2): refunds, statement reconciliation and the counter day."""

from typing import Any, cast

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination
from apps.core.permissions import HasPermission
from apps.iam.models import User
from apps.iam.selectors import is_super_admin

from . import counter_day, reconciliation, refunds, selectors
from .enums import RefundMethod
from .models import CounterDay, Payment, ReconBatch, ReconLine, Refund

REVENUE = "page.revenue"
PAY_COUNTER = "payment.record_counter"
DECIDE = "finance.refund_decide"
RECON = "reconciliation.manage"


def _user(request: Request) -> User:
    return cast(User, request.user)


def _money(value: Any) -> str:
    return f"{value:.2f}"


def _page(request: Request, qs: Any, row: Any) -> Response:
    """One page of a list, with the total the page's pager shows."""
    paginator = StandardPagination()
    rows: list[Any] = paginator.paginate_queryset(qs, request) or []
    return paginator.get_paginated_response([row(x) for x in rows])


def refund_row(r: Refund) -> dict[str, Any]:
    return {
        "id": str(r.pk),
        "refund_no": r.refund_no,
        "status": r.status,
        "payment_no": r.payment.payment_no,
        "invoice_no": r.invoice.invoice_no,
        "payee": r.payee.code,
        "channel": r.payment.channel,
        "amount": _money(r.amount),
        "base_amount": _money(r.base_amount),
        "vat_amount": _money(r.vat_amount),
        "tax_amount": _money(r.tax_amount),
        "reason": r.reason,
        "decision_note": r.decision_note,
        "payout_method": r.payout_method,
        "payout_ref": r.payout_ref,
        "requested_at": r.created_at,
        "decided_at": r.decided_at,
        "paid_out_at": r.paid_out_at,
    }


def visible_refunds(user: User) -> Any:
    qs = Refund.objects.select_related("payment", "invoice", "payee")
    return qs.filter(invoice__in=selectors.visible_invoices(user).values("pk"))


class RefundsView(APIView):
    """``GET /finance/refunds/``: refunds the user may see, newest first (``?status=``)."""

    permission_classes = [HasPermission]
    permission_map = {"get": REVENUE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        qs = visible_refunds(_user(request))
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return _page(request, qs, refund_row)


class RefundRequestSerializer(s.Serializer[None]):
    payment_id = s.UUIDField()
    amount = s.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    reason = s.CharField(max_length=1000)


class RefundRequestView(APIView):
    """``POST /finance/refunds/request/``: ask to give money back for a payment of a payee the
    user works for."""

    permission_classes = [HasPermission]
    permission_map = {"post": PAY_COUNTER}

    @extend_schema(request=RefundRequestSerializer, responses={201: dict})
    def post(self, request: Request) -> Response:
        body = RefundRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        if not Payment.objects.filter(pk=d["payment_id"]).exists():
            raise NotFound()  # the service checks the payee: only its operators may ask
        refund = refunds.request_refund(
            actor=_user(request),
            payment_id=d["payment_id"],
            amount=d.get("amount"),
            reason=d["reason"],
            request=request,
        )
        return Response(refund_row(refunds_qs(refund.pk)), status=201)


def refunds_qs(pk: Any) -> Refund:
    return Refund.objects.select_related("payment", "invoice", "payee").get(pk=pk)


class RefundDecideSerializer(s.Serializer[None]):
    approve = s.BooleanField()
    note = s.CharField(max_length=500, required=False, allow_blank=True, default="")


class RefundDecideView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": DECIDE}

    @extend_schema(request=RefundDecideSerializer, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        if not visible_refunds(_user(request)).filter(pk=pk).exists():
            raise NotFound()
        body = RefundDecideSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        refunds.decide(
            actor=_user(request),
            refund_id=pk,
            approve=d["approve"],
            note=d["note"],
            request=request,
        )
        return Response(refund_row(refunds_qs(pk)))


class RefundPayoutSerializer(s.Serializer[None]):
    method = s.ChoiceField(choices=RefundMethod.choices)
    reference = s.CharField(max_length=80)


class RefundPayoutView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": RECON}

    @extend_schema(request=RefundPayoutSerializer, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        if not visible_refunds(_user(request)).filter(pk=pk).exists():
            raise NotFound()
        body = RefundPayoutSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        refunds.record_payout(
            actor=_user(request),
            refund_id=pk,
            method=d["method"],
            reference=d["reference"],
            request=request,
        )
        return Response(refund_row(refunds_qs(pk)))


# ------------------------------------------------------------------ reconciliation


def batch_row(b: ReconBatch) -> dict[str, Any]:
    return {
        "id": str(b.pk),
        "channel": b.channel,
        "statement_date": b.statement_date,
        "status": b.status,
        "line_count": b.line_count,
        "counts": reconciliation.counts(b),
        "unresolved": reconciliation.unresolved(b),
        "created_at": b.created_at,
    }


def line_row(line: ReconLine) -> dict[str, Any]:
    return {
        "id": str(line.pk),
        "row_no": line.row_no,
        "txn_id": line.txn_id,
        "amount": _money(line.amount),
        "reference": line.reference,
        "status": line.status,
        "payment_no": line.payment.payment_no if line.payment else None,
        "payment_amount": _money(line.payment.amount) if line.payment else None,
        "payment_id": str(line.payment_id) if line.payment_id else None,
        "resolution": line.resolution,
        "note": line.note,
    }


class ReconImportSerializer(s.Serializer[None]):
    channel = s.CharField(max_length=12)
    statement_date = s.DateField()
    csv = s.CharField(max_length=2_000_000, trim_whitespace=False)


class ReconBatchesView(APIView):
    """``GET /finance/reconciliations/`` the batches; ``POST`` imports a statement (CSV text)."""

    permission_classes = [HasPermission]
    permission_map = {"get": RECON, "post": RECON}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return _page(request, reconciliation.visible_batches(_user(request)), batch_row)

    @extend_schema(request=ReconImportSerializer, responses={201: dict})
    def post(self, request: Request) -> Response:
        body = ReconImportSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        batch = reconciliation.import_statement(
            actor=_user(request),
            channel=str(d["channel"]).upper(),
            statement_date=d["statement_date"],
            content=str(d["csv"]).encode("utf-8"),
            request=request,
        )
        return Response(batch_row(batch), status=201)


class ReconBatchView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": RECON}

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        batch = reconciliation.visible_batches(_user(request)).filter(pk=pk).first()
        if batch is None:
            raise NotFound()
        lines = batch.lines.select_related("payment").order_by("row_no", "created_at")
        return Response({**batch_row(batch), "lines": [line_row(x) for x in lines]})


class ReconResolveSerializer(s.Serializer[None]):
    action = s.ChoiceField(choices=["link", "explain"])
    payment_id = s.UUIDField(required=False, allow_null=True, default=None)
    # the clerk has the number from the receipt or the payments list, not the id
    payment_no = s.CharField(max_length=40, required=False, allow_blank=True, default="")
    note = s.CharField(max_length=300, required=False, allow_blank=True, default="")


class ReconResolveView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": RECON}

    @extend_schema(request=ReconResolveSerializer, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        if not ReconLine.objects.filter(
            pk=pk, batch__in=reconciliation.visible_batches(_user(request)).values("pk")
        ).exists():
            raise NotFound()
        body = ReconResolveSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        line = reconciliation.resolve_line(
            actor=_user(request),
            line_id=pk,
            action=d["action"],
            payment_id=d["payment_id"],
            payment_no=d["payment_no"],
            note=d["note"],
            request=request,
        )
        line.refresh_from_db()
        return Response({"line": line_row(line), "batch": batch_row(line.batch)})


# ------------------------------------------------------------------ counter day


def day_row(d: CounterDay) -> dict[str, Any]:
    return {
        "id": str(d.pk),
        "operator": {"id": str(d.operator_id), "name": d.operator.full_name_bn or d.operator.email},
        "day": d.day,
        "status": d.status,
        "cash_system": _money(d.cash_system),
        "cash_counted": _money(d.cash_counted) if d.cash_counted is not None else None,
        "difference": _money(d.difference),
        "totals": d.totals,
        "note": d.note,
        "closed_at": d.closed_at,
        "verified_at": d.verified_at,
    }


class CounterDaysView(APIView):
    """``GET /finance/counter-days/``: ``?scope=mine`` today's own day, otherwise (with
    ``reconciliation.manage``) the closed days waiting for a supervisor, newest first."""

    permission_classes = [HasPermission]
    permission_map = {"get": PAY_COUNTER}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        user = _user(request)
        if request.query_params.get("scope") == "mine":
            return Response(day_row(counter_day.get_day(user, timezone.localdate(), persist=False)))
        from apps.core.permissions import user_has_permission

        if not user_has_permission(user, RECON):
            raise NotFound()
        qs = CounterDay.objects.select_related("operator")
        if not is_super_admin(user):  # a supervisor sees the days of their own organisation
            qs = qs.filter(operator__organisation_id=user.organisation_id or "")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return Response({"results": [day_row(d) for d in qs[:100]]})


class CounterCloseSerializer(s.Serializer[None]):
    cash_counted = s.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    note = s.CharField(max_length=300, required=False, allow_blank=True, default="")


class CounterCloseView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": PAY_COUNTER}

    @extend_schema(request=CounterCloseSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        body = CounterCloseSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        row = counter_day.close_day(
            actor=_user(request), cash_counted=d["cash_counted"], note=d["note"], request=request
        )
        return Response(day_row(row))


class CounterVerifyView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"post": RECON}

    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, pk: str) -> Response:
        mine = CounterDay.objects.filter(pk=pk)
        if not is_super_admin(_user(request)):
            mine = mine.filter(operator__organisation_id=_user(request).organisation_id or "")
        if not mine.exists():
            raise NotFound()
        row = counter_day.verify_day(actor=_user(request), day_id=pk, request=request)
        row.refresh_from_db()
        return Response(day_row(row))
