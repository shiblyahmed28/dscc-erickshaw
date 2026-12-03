"""API of the manufacturer module (X5.1): the BUET speedometer master (staff) and what the
applicant's form offers (citizen)."""

from typing import Any, cast

from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import settings_store
from apps.core.permissions import HasPermission, IsCitizenUser
from apps.fleet.enums import BatteryType
from apps.fleet.manufacturers import SEATS
from apps.iam.selectors import effective_access

from . import application_form, selectors, services
from .models import Speedometer
from .serializers import ManufacturerFormOptionsSerializer, SpeedometerSerializer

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


class CitizenManufacturerOptionsView(APIView):
    """``GET``: what the manufacturer application form offers: the BUET-approved speedometers in
    force and the limits from the settings. Nothing about any person or company."""

    permission_classes = [IsCitizenUser]

    @extend_schema(responses={200: ManufacturerFormOptionsSerializer})
    def get(self, request: Request) -> Response:
        data = {
            "speedometers": list(selectors.listed_speedometers()),
            "max_speed_limiter_kmh": str(settings_store.get_value("CHASSIS_MAX_SPEED_LIMITER_KMH")),
            "max_horn_db": str(settings_store.get_value("CHASSIS_MAX_HORN_DB")),
            "seats": list(SEATS),
            "battery_types": list(BatteryType.values),
            "max_owners": application_form.MAX_OWNERS,
        }
        return Response(ManufacturerFormOptionsSerializer(cast(Any, data)).data)
