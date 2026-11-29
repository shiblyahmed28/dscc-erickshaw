"""Enforcement API views (W10.1). Designed for mobile: token auth, idempotency keys."""

from typing import Any
from uuid import UUID

from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.permissions import HasPermission

from . import services
from .models import EnfAccident, EnfCase, EnfEvidence, EnfOffenceType
from .serializers import (
    AccidentInput,
    AccidentSerializer,
    AttachEvidenceInput,
    CaseActionInput,
    EnfCaseSerializer,
    EnfEvidenceSerializer,
    EnfOffenceTypeSerializer,
    FileCaseInput,
)

CASE = "enforcement.case"
FINE = "enforcement.fine"
ACCIDENT = "enforcement.accident"


class OffenceTypeViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Rule 19 offence types with their default fines (Police settings)."""

    permission_classes = [HasPermission]
    permission_map = {"list": "page.enforcement", "retrieve": "page.enforcement"}
    queryset = EnfOffenceType.objects.filter(is_active=True)
    serializer_class = EnfOffenceTypeSerializer


class CaseViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Enforcement cases, scoped to the officer's police division."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": "case.manage",
        "retrieve": "case.manage",
        "create": "violation.record",
        "settle": "case.manage",
        "forward_to_court": "case.manage",
        "withdraw": "case.manage",
        "attach_evidence": "violation.record",
    }
    serializer_class = EnfCaseSerializer

    def get_queryset(self):
        qs = EnfCase.objects.select_related(
            "offence_type", "police_division", "fine_invoice", "filed_by"
        ).prefetch_related("evidence__file")
        return qs

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response(ser.data)

    @extend_schema(request=FileCaseInput, responses={201: EnfCaseSerializer})
    def create(self, request: Request) -> Response:
        """File a new Rule 19 case (mobile-friendly: idempotency key in header)."""
        ser = FileCaseInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        # idempotency: same key → same case
        idem_key = request.META.get("HTTP_IDEMPOTENCY_KEY")
        if idem_key:
            from django.core.cache import cache

            existing = cache.get(f"enf:idem:{idem_key}")
            if existing is not None:
                return Response(
                    EnfCaseSerializer(
                        EnfCase.objects.get(pk=existing), context={"request": request}
                    ).data,
                    status=status.HTTP_200_OK,
                )

        try:
            with transaction.atomic():
                case = services.file_case(
                    actor=request.user,
                    offence_code=d["offence_code"],
                    subject_type=d["subject_type"],
                    subject_id=d["subject_id"],
                    police_division_id=d["police_division_id"],
                    evidence_file_ids=d.get("evidence_file_ids") or [],
                    resolution_note=d.get("resolution_note", ""),
                    request=request,
                )
        except BusinessRuleError as exc:
            bn, en = message_pair(exc.code)
            raise BusinessRuleError(exc.code, bn, en, status=exc.status_code) from exc

        if idem_key:
            from django.core.cache import cache

            cache.set(f"enf:idem:{idem_key}", str(case.pk), None)

        return Response(
            EnfCaseSerializer(case, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=CaseActionInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="settle")
    def settle(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = CaseActionInput(data=request.data)
        ser.is_valid(raise_exception=True)
        case = services.settle_case(
            case=case,
            actor=request.user,
            resolution_note=ser.validated_data.get("resolution_note", ""),
            request=request,
        )
        return Response(EnfCaseSerializer(case, context={"request": request}).data)

    @extend_schema(request=CaseActionInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="forward-to-court")
    def forward_to_court(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = CaseActionInput(data=request.data)
        ser.is_valid(raise_exception=True)
        case = services.forward_to_court(
            case=case,
            actor=request.user,
            resolution_note=ser.validated_data.get("resolution_note", ""),
            request=request,
        )
        return Response(EnfCaseSerializer(case, context={"request": request}).data)

    @extend_schema(request=CaseActionInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="withdraw")
    def withdraw(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = CaseActionInput(data=request.data)
        ser.is_valid(raise_exception=True)
        case = services.withdraw_case(
            case=case,
            actor=request.user,
            resolution_note=ser.validated_data.get("resolution_note", ""),
            request=request,
        )
        return Response(EnfCaseSerializer(case, context={"request": request}).data)

    @extend_schema(request=AttachEvidenceInput, responses={200: EnfCaseSerializer})
    @action(detail=True, methods=["post"], url_path="attach-evidence")
    def attach_evidence(self, request: Request, pk: str) -> Response:
        case = self.get_object()
        ser = AttachEvidenceInput(data=request.data)
        ser.is_valid(raise_exception=True)
        services.attach_evidence(
            case=case, actor=request.user, file_ids=ser.validated_data["file_ids"], request=request
        )
        case.refresh_from_db()
        return Response(EnfCaseSerializer(case, context={"request": request}).data)


class EvidenceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Evidence items (append-only: no create/update/delete here — use case.attach_evidence)."""

    permission_classes = [HasPermission]
    permission_map = {"list": "case.manage", "retrieve": "case.manage"}
    serializer_class = EnfEvidenceSerializer

    def get_queryset(self):
        case_id = self.request.query_params.get("case")
        qs = EnfEvidence.objects.select_related("file", "captured_by")
        if case_id:
            try:
                case_uuid = UUID(case_id)
            except ValueError, AttributeError:
                case_uuid = None
            if case_uuid is not None:
                qs = qs.filter(case_id=case_uuid)
        return qs

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response(ser.data)


class FinePayView(viewsets.ViewSet):
    """``POST /enforcement/fines/pay/``: record a counter/pay-order payment for a fine invoice
    (mobile-friendly: idempotency key)."""

    permission_classes = [HasPermission]
    permission_map = {"create": "payment.record_police"}

    @extend_schema(responses={200: dict})
    def create(self, request: Request) -> Response:
        from decimal import Decimal

        from apps.finance import invoices
        from apps.finance.models import Invoice

        data = request.data
        if not isinstance(data, dict):
            raise BusinessRuleError("MISSING_FIELDS", "চলুন", "Missing fields", status=400)

        invoice_id = data.get("invoice_id")
        amount = data.get("amount")
        channel = data.get("channel", "COUNTER")
        ref = data.get("ref", "")

        if not invoice_id or not amount:
            raise BusinessRuleError("MISSING_FIELDS", "চলুন", "Missing fields", status=400)

        try:
            amt = Decimal(str(amount))
        except Exception:
            raise BusinessRuleError(
                "INVALID_AMOUNT", "অবৈধ রকম", "Invalid amount", status=400
            ) from None

        idem_key = request.META.get("HTTP_IDEMPOTENCY_KEY")
        if idem_key:
            from django.core.cache import cache

            existing = cache.get(f"enf:pay:idem:{idem_key}")
            if existing is not None:
                return Response({"status": "already_paid", "invoice_id": existing}, status=200)

        try:
            with transaction.atomic():
                invoice = Invoice.objects.select_for_update().get(pk=invoice_id)
                invoices.settle(
                    invoice,
                    actor=request.user,
                    channel=channel,
                    ref=ref,
                    amount=amt,
                    request=request,
                )
        except Invoice.DoesNotExist as exc:
            raise BusinessRuleError(
                "INVOICE_NOT_FOUND", "চালান পাওয়া যায়নি।", "Invoice not found.", status=404
            ) from exc
        except BusinessRuleError as exc:
            bn, en = message_pair(exc.code)
            raise BusinessRuleError(exc.code, bn, en, status=exc.status_code) from exc

        if idem_key:
            from django.core.cache import cache

            cache.set(f"enf:pay:idem:{idem_key}", str(invoice_id), None)

        return Response({"status": "paid", "invoice_id": str(invoice_id)})


class AccidentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Traffic accidents recorded by police (Rule 18), scoped to the officer's police division."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": "accident.record",
        "retrieve": "accident.record",
        "create": "accident.record",
    }
    serializer_class = AccidentSerializer

    def get_queryset(self):
        qs = EnfAccident.objects.select_related(
            "vehicle", "driver_profile", "owner_person", "police_division", "reported_by"
        )
        return qs

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response(ser.data)

    @extend_schema(request=AccidentInput, responses={201: AccidentSerializer})
    def create(self, request: Request) -> Response:
        """Record a new traffic accident (mobile-friendly: idempotency key in header)."""
        ser = AccidentInput(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        idem_key = request.META.get("HTTP_IDEMPOTENCY_KEY")
        if idem_key:
            from django.core.cache import cache

            existing = cache.get(f"enf:idem:accident:{idem_key}")
            if existing is not None:
                return Response(
                    AccidentSerializer(
                        EnfAccident.objects.get(pk=existing), context={"request": request}
                    ).data,
                    status=status.HTTP_200_OK,
                )

        try:
            with transaction.atomic():
                accident = services.record_accident(
                    actor=request.user,
                    vehicle_id=d.get("vehicle_id"),
                    driver_profile_id=d.get("driver_profile_id"),
                    owner_person_id=d.get("owner_person_id"),
                    police_division_id=d["police_division_id"],
                    accident_date=d["accident_date"],
                    location_bn=d["location_bn"],
                    location_en=d["location_en"],
                    description_bn=d.get("description_bn", ""),
                    description_en=d.get("description_en", ""),
                    request=request,
                )
        except BusinessRuleError as exc:
            bn, en = message_pair(exc.code)
            raise BusinessRuleError(exc.code, bn, en, status=exc.status_code) from exc

        if idem_key:
            from django.core.cache import cache

            cache.set(f"enf:idem:accident:{idem_key}", str(accident.pk), None)

        return Response(
            AccidentSerializer(accident, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )
