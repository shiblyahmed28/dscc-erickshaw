"""Compliance endpoints (docs/API.md). Inspections and certificates are scoped by the vehicle zone;
a record outside the caller scope is a 404."""

from typing import Any, cast

from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import storage
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.fleet.selectors import scope_vehicles
from apps.iam.models import User

from . import selectors, serializers, services
from .models import Checklist, FitnessCertificate, Inspection, InspectionCentre

PAGE = "page.fitness"
RECORD = "inspection.record"
COUNTERSIGN = "fitness.countersign"


def _user(request: Request) -> User:
    return cast(User, request.user)


def _link(file: Any, extra: dict[str, Any]) -> Response:
    if file is None:
        raise BusinessRuleError("FILE_NOT_FOUND", "ফাইল পাওয়া যায়নি।", "File not found.", status=404)
    url, expires = storage.presign_get(file.object_key, file.original_name)
    return Response({"url": url, "expires_at": expires.isoformat(), **extra})


class ChecklistViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": (PAGE, RECORD),
        "retrieve": (PAGE, RECORD),
        "create": "settings.rules_manage",
        "centres": (PAGE, RECORD),
    }
    serializer_class = serializers.ChecklistSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Checklist]:
        return Checklist.objects.prefetch_related("items").order_by("-effective_from")

    @extend_schema(
        request=serializers.ChecklistCreateSerializer,
        responses={201: serializers.ChecklistSerializer},
    )
    def create(self, request: Request) -> Response:
        body = serializers.ChecklistCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        checklist = services.create_checklist_version(
            actor=_user(request),
            version=data["version"],
            effective_from=data["effective_from"],
            approved_ref=data.get("approved_ref", ""),
            items=data["items"],
        )
        fresh = self.get_queryset().get(pk=checklist.pk)
        return Response(serializers.ChecklistSerializer(fresh).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: serializers.CentreSerializer(many=True)})
    @action(detail=False, methods=["get"])
    def centres(self, request: Request) -> Response:
        rows = InspectionCentre.objects.filter(is_active=True).order_by("name_en")
        return Response(serializers.CentreSerializer(rows, many=True).data)


class InspectionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": PAGE,
        "retrieve": PAGE,
        "create": RECORD,
        "results": RECORD,
        "complete": RECORD,
        "reinspect": RECORD,
        "defect_notice": PAGE,
    }
    serializer_class = serializers.InspectionSerializer

    def get_queryset(self) -> QuerySet[Inspection]:
        qs = selectors.scope_inspections(_user(self.request)).prefetch_related(
            "results", "checklist__items"
        )
        p = self.request.query_params
        if p.get("vehicle"):
            qs = qs.filter(vehicle_id=p["vehicle"])
        if p.get("application"):
            qs = qs.filter(application_id=p["application"])
        for key in ("kind", "result"):
            if p.get(key):
                qs = qs.filter(**{key: p[key]})
        if p.get("open") == "1":
            qs = qs.filter(completed_at__isnull=True)
        return qs

    def _out(self, request: Request, insp: Inspection, code: int = 200) -> Response:
        fresh = (
            selectors.inspection_queryset()
            .prefetch_related("results", "checklist__items")
            .get(pk=insp.pk)
        )
        return Response(serializers.InspectionSerializer(fresh).data, status=code)

    @extend_schema(
        request=serializers.InspectionCreateSerializer,
        responses={201: serializers.InspectionSerializer},
    )
    def create(self, request: Request) -> Response:
        body = serializers.InspectionCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        user = _user(request)
        vehicle = scope_vehicles(user, permission=PAGE).filter(pk=data["vehicle"]).first()
        if vehicle is None:
            raise BusinessRuleError("not_found", "পাওয়া যায়নি।", "Not found.", status=404)
        centre = (
            InspectionCentre.objects.filter(pk=data["centre"], is_active=True).first()
            if data.get("centre")
            else None
        )
        insp = services.start_inspection(
            actor=user,
            vehicle=vehicle,
            kind=data["kind"],
            application_id=data.get("application_id"),
            centre=centre,
        )
        return self._out(request, insp, status.HTTP_201_CREATED)

    @extend_schema(
        request=serializers.ResultsSerializer, responses={200: serializers.InspectionSerializer}
    )
    @action(detail=True, methods=["put"])
    def results(self, request: Request, pk: str) -> Response:
        insp = self.get_object()
        body = serializers.ResultsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services.record_results(
            actor=_user(request), inspection=insp, results=body.validated_data["results"]
        )
        return self._out(request, insp)

    @extend_schema(request=None, responses={200: serializers.InspectionSerializer})
    @action(detail=True, methods=["post"])
    def complete(self, request: Request, pk: str) -> Response:
        insp = services.complete_inspection(actor=_user(request), inspection=self.get_object())
        return self._out(request, insp)

    @extend_schema(request=None, responses={201: serializers.InspectionSerializer})
    @action(detail=True, methods=["post"])
    def reinspect(self, request: Request, pk: str) -> Response:
        new = services.request_reinspection(actor=_user(request), previous=self.get_object())
        return self._out(request, new, status.HTTP_201_CREATED)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="defect-notice", pagination_class=None)
    def defect_notice(self, request: Request, pk: str) -> Response:
        insp = self.get_object()
        return _link(insp.defect_file, {"inspection_no": insp.inspection_no})


class CertificateViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": PAGE,
        "retrieve": PAGE,
        "pdf": PAGE,
        "countersign": COUNTERSIGN,
        "refuse": COUNTERSIGN,
        "revoke": COUNTERSIGN,
    }
    serializer_class = serializers.CertificateSerializer

    def get_queryset(self) -> QuerySet[FitnessCertificate]:
        qs = selectors.scope_certificates(_user(self.request))
        p = self.request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("vehicle"):
            qs = qs.filter(vehicle_id=p["vehicle"])
        if p.get("application"):
            qs = qs.filter(inspection__application_id=p["application"])
        return qs

    @extend_schema(request=None, responses={200: serializers.CertificateSerializer})
    @action(detail=True, methods=["post"])
    def countersign(self, request: Request, pk: str) -> Response:
        cert = services.countersign_certificate(actor=_user(request), certificate=self.get_object())
        return Response(serializers.CertificateSerializer(cert).data)

    @extend_schema(
        request=serializers.ReasonSerializer, responses={200: serializers.CertificateSerializer}
    )
    @action(detail=True, methods=["post"])
    def refuse(self, request: Request, pk: str) -> Response:
        body = serializers.ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        cert = services.refuse_countersign(
            actor=_user(request),
            certificate=self.get_object(),
            reason=body.validated_data["reason"],
        )
        return Response(serializers.CertificateSerializer(cert).data)

    @extend_schema(
        request=serializers.ReasonSerializer, responses={200: serializers.CertificateSerializer}
    )
    @action(detail=True, methods=["post"])
    def revoke(self, request: Request, pk: str) -> Response:
        body = serializers.ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        cert = services.revoke_certificate(
            actor=_user(request),
            certificate=self.get_object(),
            reason=body.validated_data["reason"],
        )
        return Response(serializers.CertificateSerializer(cert).data)

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], pagination_class=None)
    def pdf(self, request: Request, pk: str) -> Response:
        cert = self.get_object()
        return _link(cert.file, {"cert_no": cert.cert_no, "status": cert.status})
