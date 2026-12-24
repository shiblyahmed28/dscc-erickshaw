"""Compliance endpoints (docs/API.md). Inspections and certificates are scoped by the vehicle zone;
a record outside the caller scope is a 404."""

import csv
import io
from typing import Any, cast

from django.db.models import QuerySet
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import GenericAPIView
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import audit, storage
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.fleet.selectors import scope_vehicles
from apps.iam.models import User
from apps.tags.serializers import TagChipCheckSerializer, TagUrlInput

from . import cycles, dues, selectors, serializers, services
from .models import AnnualCycle, Checklist, FitnessCertificate, Inspection, InspectionCentre

PAGE = "page.fitness"
RECORD = "inspection.record"
COUNTERSIGN = "fitness.countersign"
RECORD_ACTIONS = ("results", "complete", "reinspect", "verification", "chip_check")
COUNTERSIGN_ACTIONS = ("countersign", "refuse", "revoke")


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
        "create": "settings.police.fitness",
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
        "context": PAGE,
        "verification": RECORD,
        "chip_check": RECORD,
    }
    serializer_class = serializers.InspectionSerializer

    def get_queryset(self) -> QuerySet[Inspection]:
        # a write reaches what its own right reaches, never more because reading is wider
        user = _user(self.request)
        qs = selectors.scope_inspections(user)
        if self.action in RECORD_ACTIONS:
            qs = qs.filter(pk__in=selectors.scope_inspections(user, RECORD).values("pk"))
        qs = qs.prefetch_related("results", "checklist__items")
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
        vehicle = (
            selectors.scope_fitness_vehicles(user, PAGE)
            .filter(
                pk=data["vehicle"],
                pk__in=selectors.scope_fitness_vehicles(user, RECORD).values("pk"),
            )
            .first()
        )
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

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], pagination_class=None)
    def context(self, request: Request, pk: str) -> Response:
        """Everything the inspector compares: application, manufacturer vs applicant data,
        documents, NID check, violation history (W6.2)."""
        from apps.workflow import inspection_context

        return Response(inspection_context.build(self.get_object()))

    @extend_schema(
        request=serializers.VerificationSerializer,
        responses={200: serializers.InspectionSerializer},
    )
    @action(detail=True, methods=["put"])
    def verification(self, request: Request, pk: str) -> Response:
        body = serializers.VerificationSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        inspection = self.get_object()
        services.record_verification(
            actor=_user(request),
            inspection=inspection,
            verification=body.validated_data.get("verification"),
            serial_matches=body.validated_data.get("serial_matches"),
            notes=body.validated_data.get("notes"),
        )
        return self._out(request, inspection)

    @extend_schema(request=TagUrlInput, responses={200: TagChipCheckSerializer})
    @action(detail=True, methods=["post"], url_path="chip-check")
    def chip_check(self, request: Request, pk: str) -> Response:
        """X13.2: the inspector taps the chassis chip; the server judges and records it."""
        from apps.tags import chips

        body = TagUrlInput(data=request.data)
        body.is_valid(raise_exception=True)
        result = chips.check_for_inspection(
            actor=_user(request), inspection=self.get_object(), url=body.validated_data["url"]
        )
        return Response(result)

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
        user = _user(self.request)
        qs = selectors.scope_certificates(user)
        if self.action in COUNTERSIGN_ACTIONS:
            qs = qs.filter(pk__in=selectors.scope_certificates(user, COUNTERSIGN).values("pk"))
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


# ------------------------------------------------------------------ dues and annual cycles (P4.1)

REVENUE = "page.revenue"
WAIVE = "cycle.waive"


class DuesView(GenericAPIView):
    """``GET /compliance/dues/``: registrations that owe money. ``?tab=overdue|due_soon|all``,
    ``zone``, ``ward``, ``capacity``, ``search``, ``due_in`` (days); ``summary/`` has the tiles;
    ``?format=csv`` is the export (audited)."""

    permission_classes = [HasPermission]
    permission_map = {"get": REVENUE}
    serializer_class = serializers.DuesRowSerializer

    def get_queryset(self) -> Any:
        p = self.request.query_params
        return dues.dues_queryset(
            _user(self.request),
            tab=p.get("tab", "overdue") if p.get("tab") in dues.TABS else "overdue",
            due_in=int(p.get("due_in", 30)) if str(p.get("due_in", "30")).isdigit() else 30,
            zone=p.get("zone") or None,
            ward=p.get("ward") or None,
            capacity=int(p["capacity"]) if str(p.get("capacity", "")).isdigit() else None,
            search=p.get("search") or None,
        )

    @extend_schema(responses={200: serializers.DuesRowSerializer(many=True)})
    def get(self, request: Request) -> Response | HttpResponse:
        qs = self.get_queryset()
        if request.query_params.get("export") == "csv":
            return self._csv(request, qs)
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(serializers.DuesRowSerializer(page, many=True).data)

    def _csv(self, request: Request, qs: Any) -> HttpResponse:
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["registration_no", "plate", "zone", "owner", "capacity", "arrears_bdt"])
        for row in qs:
            writer.writerow(
                [
                    row.registration_no,
                    row.plate_no_en,
                    row.op_zone.code,
                    row.owner_person.name_en or row.owner_person.name_bn,
                    row.vehicle.passenger_capacity,
                    f"{row.arrears:.2f}",
                ]
            )
        audit.record(
            actor=_user(request),
            action=AuditAction.EXPORT,
            entity="compliance.dues",
            entity_id=None,
            after={"rows": qs.count(), "tab": request.query_params.get("tab", "overdue")},
            request=request,
        )
        response = HttpResponse(out.getvalue(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="dues.csv"'
        return response


class DuesSummaryView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": REVENUE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(dues.summary(_user(request)))


class AnnualCycleViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Annual cycles of the registrations the user sees (``page.vehicles``); ``waive`` needs
    ``cycle.waive``."""

    permission_classes = [HasPermission]
    permission_map = {"list": "page.vehicles", "retrieve": "page.vehicles", "waive": WAIVE}
    serializer_class = serializers.AnnualCycleSerializer

    def get_queryset(self) -> QuerySet[AnnualCycle]:
        permission = WAIVE if self.action == "waive" else "page.vehicles"
        visible = scope_vehicles(_user(self.request), permission=permission).values("pk")
        qs = AnnualCycle.objects.select_related("registration", "invoice").filter(
            registration__vehicle__in=visible
        )
        p = self.request.query_params
        if p.get("registration"):
            qs = qs.filter(registration_id=p["registration"])
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        return qs

    @extend_schema(
        request=serializers.ReasonSerializer, responses={200: serializers.AnnualCycleSerializer}
    )
    @action(detail=True, methods=["post"])
    def waive(self, request: Request, pk: str) -> Response:
        body = serializers.ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        cycle = cycles.waive_cycle(
            actor=_user(request),
            cycle=self.get_object(),
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(serializers.AnnualCycleSerializer(cycle).data)
