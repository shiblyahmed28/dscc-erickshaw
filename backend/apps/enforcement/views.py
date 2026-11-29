"""Enforcement API views (W10.1). Designed for mobile: token auth, idempotency keys."""

from typing import Any
from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.permissions import HasPermission

from . import idempotency, selectors, services
from .models import EnfEvidence, EnfOffenceType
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
        code = self.permission_map.get(str(self.action), "case.manage")
        return selectors.scoped_cases(self.request.user, code)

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

        user = request.user
        case, replayed = idempotency.run_once(
            request,
            "case",
            d,
            lambda: services.file_case(
                actor=user,
                offence_code=d["offence_code"],
                subject_type=d["subject_type"],
                subject_id=d["subject_id"],
                police_division_id=d["police_division_id"],
                evidence_file_ids=d.get("evidence_file_ids") or [],
                resolution_note=d.get("resolution_note", ""),
                request=request,
            ),
            lambda pk: selectors.scoped_cases(user, "violation.record").filter(pk=pk).first(),
        )
        return Response(
            EnfCaseSerializer(case, context={"request": request}).data,
            status=status.HTTP_200_OK if replayed else status.HTTP_201_CREATED,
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
        qs = EnfEvidence.objects.select_related("file", "captured_by").filter(
            case__in=selectors.scoped_cases(self.request.user, "case.manage")
        )
        case_id = self.request.query_params.get("case")
        if case_id:
            try:
                qs = qs.filter(case_id=UUID(case_id))
            except ValueError:
                return qs.none()
        return qs.order_by("captured_at", "pk")

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response(ser.data)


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
        return selectors.scoped_accidents(self.request.user).order_by("-reported_at", "pk")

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

        user = request.user
        accident, replayed = idempotency.run_once(
            request,
            "accident",
            d,
            lambda: services.record_accident(
                actor=user,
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
            ),
            lambda pk: selectors.scoped_accidents(user).filter(pk=pk).first(),
        )
        return Response(
            AccidentSerializer(accident, context={"request": request}).data,
            status=status.HTTP_200_OK if replayed else status.HTTP_201_CREATED,
        )
