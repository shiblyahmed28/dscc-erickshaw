"""Fee API (docs/API.md `finance`): the fee table, versioned changes and a quote helper.

View needs ``page.settings`` (the quote also ``page.revenue``); every change needs
``settings.fees_manage``. ``?dry_run=true`` only reports what a change would do.
"""

from datetime import date
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.config_views import version_status
from apps.core.permissions import HasPermission

from . import fees, services
from .enums import FeeCode
from .models import FeeType
from .serializers import (
    FeeChangeSerializer,
    FeeEditSerializer,
    FeeReasonSerializer,
    FeeVersionSerializer,
)

VIEW = "page.settings"
WRITE = "settings.fees_manage"


def _dry_run(request: Request) -> bool:
    return str(request.query_params.get("dry_run", "")).lower() in {"1", "true", "yes"}


def _plan_response(outcome: services.Outcome, *, created: bool) -> Response:
    body: dict[str, Any] = {"plan": outcome.plan.as_dict(), "fee": None}
    if outcome.fee is not None:
        body["fee"] = FeeVersionSerializer(outcome.fee).data
    code = status.HTTP_201_CREATED if (created and outcome.fee is not None) else status.HTTP_200_OK
    return Response(body, status=code)


class FeeTypesView(APIView):
    """``GET /finance/fee-types/``: one row per fee code with the current and the next version."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        today = timezone.localdate()
        by_code: dict[str, list[FeeType]] = {}
        for row in FeeType.objects.order_by("code", "effective_from"):
            by_code.setdefault(row.code, []).append(row)
        out = []
        for code in FeeCode.values:
            rows = by_code.get(code, [])
            current = next((r for r in rows if version_status(r, today) == "CURRENT"), None)
            upcoming = next((r for r in rows if version_status(r, today) == "FUTURE"), None)
            shown = current or (rows[0] if rows else None)  # not yet in effect: still has a name
            out.append(
                {
                    "code": code,
                    "name_bn": shown.name_bn if shown else "",
                    "name_en": shown.name_en if shown else "",
                    "passenger_capacity": shown.passenger_capacity if shown else None,
                    "pending": bool(current is None or not current.is_active),
                    "current": FeeVersionSerializer(current).data if current else None,
                    "next": FeeVersionSerializer(upcoming).data if upcoming else None,
                    "version_count": len(rows),
                }
            )
        return Response(out)


class FeeVersionsView(APIView):
    """``GET`` the history of one fee code; ``POST`` a change from a date."""

    permission_classes = [HasPermission]
    permission_map = {"get": VIEW, "post": WRITE}

    @extend_schema(responses=FeeVersionSerializer(many=True))
    def get(self, request: Request, code: str) -> Response:
        if code not in FeeCode.values:
            raise NotFound()
        rows = FeeType.objects.filter(code=code).order_by("effective_from")
        return Response(FeeVersionSerializer(rows, many=True).data)

    @extend_schema(request=FeeChangeSerializer, responses={201: dict, 200: dict})
    def post(self, request: Request, code: str) -> Response:
        ser = FeeChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        outcome = services.change_fee(
            actor=request.user,
            code=code,
            amount=d["amount"],
            effective_from=d["effective_from"],
            gazette_ref=d["gazette_ref"],
            reason=d["reason"],
            is_active=d["is_active"],
            dry_run=_dry_run(request),
        )
        return _plan_response(outcome, created=True)


class FeeVersionDetailView(APIView):
    """``PATCH/DELETE /finance/fee-types/versions/{id}/``: versions that have not started yet."""

    permission_classes = [HasPermission]
    permission_map = {"patch": WRITE, "delete": WRITE}

    def _fee(self, pk: str) -> FeeType:
        fee = FeeType.objects.filter(pk=pk).first()
        if fee is None:
            raise NotFound()
        return fee

    @extend_schema(request=FeeEditSerializer, responses={200: dict})
    def patch(self, request: Request, pk: str) -> Response:
        ser = FeeEditSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        outcome = services.edit_future_fee(
            actor=request.user,
            fee=self._fee(pk),
            reason=d["reason"],
            amount=d.get("amount"),
            is_active=d.get("is_active"),
            effective_from=d.get("effective_from"),
            gazette_ref=d.get("gazette_ref"),
            dry_run=_dry_run(request),
        )
        return _plan_response(outcome, created=False)

    @extend_schema(request=FeeReasonSerializer, responses={200: dict})
    def delete(self, request: Request, pk: str) -> Response:
        ser = FeeReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        outcome = services.delete_future_fee(
            actor=request.user,
            fee=self._fee(pk),
            reason=ser.validated_data["reason"],
            dry_run=_dry_run(request),
        )
        return _plan_response(outcome, created=False)


class FeeQuoteView(APIView):
    """``GET /finance/fees/quote/?code=REG_2P&capacity=2&on=2026-12-01``: the amount on a date."""

    permission_classes = [HasPermission]
    permission_map = {"get": (VIEW, "page.revenue")}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        code = str(request.query_params.get("code", ""))
        capacity_text = request.query_params.get("capacity")
        on_text = request.query_params.get("on")
        try:
            capacity = int(capacity_text) if capacity_text else None
            on = date.fromisoformat(on_text) if on_text else None
        except ValueError as exc:
            raise ValidationError({"detail": "capacity must be a number and on a date."}) from exc
        quote = fees.get_fee(code, on=on, capacity=capacity)
        return Response(
            {
                "code": quote.code,
                "amount": f"{quote.amount:.2f}",
                "fee_type_id": str(quote.fee_type_id),
                "gazette_ref": quote.gazette_ref,
                "on": (on or timezone.localdate()).isoformat(),
            }
        )
