"""API of the manufacturer module (X5.1): the BUET speedometer master (staff) and what the
applicant's form offers (citizen)."""

from typing import Any, cast

from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import settings_store
from apps.core.permissions import HasPermission, IsCitizenUser
from apps.fleet.enums import BatteryType
from apps.fleet.manufacturers import SEATS
from apps.iam.selectors import effective_access
from apps.workflow import selectors as workflow_selectors

from . import application_form, issue, selectors, services
from .models import Speedometer
from .serializers import (
    ManufacturerFormOptionsSerializer,
    ManufacturerIssueInput,
    ManufacturerIssueSerializer,
    SpeedometerSerializer,
)

PAGE = selectors.PAGE
MANAGE = "speedometer.manage"


class SpeedometerViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """``GET ?q=&active=1``; ``POST`` and ``PATCH`` (a city-wide master: all-zones holders only).
    Nothing is deleted: switch a row off."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": PAGE,
        "retrieve": PAGE,
        "create": MANAGE,
        "partial_update": MANAGE,
    }
    serializer_class = SpeedometerSerializer

    def get_queryset(self) -> Any:
        if getattr(self, "swagger_fake_view", False):
            return Speedometer.objects.none()
        qs = selectors.speedometers()
        if self.action == "list":
            q = (self.request.query_params.get("q") or "").strip()
            if q:
                qs = qs.filter(
                    Q(maker__icontains=q)
                    | Q(model_name__icontains=q)
                    | Q(buet_approval_no__icontains=q)
                )
            if self.request.query_params.get("active") == "1":
                qs = qs.filter(is_active=True)
        return qs

    def _city_wide(self) -> None:
        if not effective_access(self.request.user).is_all(MANAGE):
            raise PermissionDenied()

    @extend_schema(request=SpeedometerSerializer, responses={201: SpeedometerSerializer})
    def create(self, request: Request) -> Response:
        self._city_wide()
        body = SpeedometerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        row = services.create_speedometer(
            actor=request.user, values=dict(body.validated_data), request=request
        )
        return Response(SpeedometerSerializer(row).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=SpeedometerSerializer, responses={200: SpeedometerSerializer})
    def partial_update(self, request: Request, pk: str) -> Response:
        self._city_wide()
        current = self.get_object()
        body = SpeedometerSerializer(current, data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        row = services.update_speedometer(
            actor=request.user,
            speedometer=current,
            values=dict(body.validated_data),
            request=request,
        )
        return Response(SpeedometerSerializer(row).data)


def form_options(*, seats: list[int]) -> Any:
    """What a model form offers: the listed speedometers, the limits and the seat counts."""
    data = {
        "speedometers": list(selectors.listed_speedometers()),
        "max_speed_limiter_kmh": str(settings_store.get_value("CHASSIS_MAX_SPEED_LIMITER_KMH")),
        "max_horn_db": str(settings_store.get_value("CHASSIS_MAX_HORN_DB")),
        "seats": seats,
        "battery_types": list(BatteryType.values),
        "max_owners": application_form.MAX_OWNERS,
    }
    return ManufacturerFormOptionsSerializer(cast(Any, data)).data


class CitizenManufacturerOptionsView(APIView):
    """``GET``: what the manufacturer application form offers: the BUET-approved speedometers in
    force and the limits from the settings. Nothing about any person or company."""

    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: ManufacturerFormOptionsSerializer})
    def get(self, request: Request) -> Response:
        return Response(form_options(seats=list(SEATS)))


class ManufacturerIssueView(APIView):
    """``GET``: what an approved, paid manufacturer application will become. ``POST {login_email?,
    quota?}``: issue it (X5.2). Scoped like every application; out of reach is a 404."""

    permission_classes = [HasPermission]
    permission_map = {"get": issue.ISSUE, "post": issue.ISSUE}

    def _app(self, request: Request, pk: Any) -> Any:
        app = (
            workflow_selectors.scope_applications(cast(Any, request.user), issue.ISSUE)
            .filter(pk=pk, type=issue.TYPE)
            .first()
        )
        if app is None:
            raise NotFound()
        return app

    def _out(self, app: Any) -> Response:
        app.refresh_from_db()
        return Response(ManufacturerIssueSerializer(cast(Any, issue.preview(app))).data)

    @extend_schema(responses={200: ManufacturerIssueSerializer})
    def get(self, request: Request, pk: Any) -> Response:
        return self._out(self._app(request, pk))

    @extend_schema(request=ManufacturerIssueInput, responses={200: ManufacturerIssueSerializer})
    def post(self, request: Request, pk: Any) -> Response:
        app = self._app(request, pk)
        body = ManufacturerIssueInput(data=request.data)
        body.is_valid(raise_exception=True)
        issue.issue_licence(
            actor=request.user, application=app, request=request, **body.validated_data
        )
        return self._out(app)
