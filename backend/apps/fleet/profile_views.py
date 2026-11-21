"""Profile endpoints. The owner and driver summaries and the person timeline are mounted under
``/api/v1/person/`` (see ``config/api_router.py``) but live here because they need vehicles."""

import uuid
from datetime import datetime
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.utils.dateparse import parse_datetime
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import timeline
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, user_has_permission
from apps.person.models import Person

from . import profile_serializers as ser
from . import profiles, selectors


def _cursor(request: Request) -> tuple[datetime | None, int]:
    raw = request.query_params.get("before")
    before = parse_datetime(raw) if raw else None
    if raw and before is None:
        raise BusinessRuleError.from_code("TIMELINE_CURSOR_INVALID")
    try:
        limit = int(request.query_params.get("limit", timeline.DEFAULT_LIMIT))
    except ValueError:
        limit = timeline.DEFAULT_LIMIT
    return before, limit


TIMELINE_PARAMS = [
    OpenApiParameter("before", str, description="ISO time: items older than this"),
    OpenApiParameter("limit", int, description="1-50, default 25"),
]


def _person_or_404(pk: str, *, owner: bool) -> Person:
    try:
        person = (
            Person.objects.select_related("owner_profile", "driver_profile", "present_ward")
            .filter(pk=pk)
            .first()
        )
    except ValueError, Exception:  # not a UUID
        person = None
    profile = getattr(person, "owner_profile" if owner else "driver_profile", None)
    if person is None or profile is None:
        raise Http404
    return person


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


class VehicleProfileView(APIView):
    """``GET /fleet/vehicles/{id}/profile/``: 404 for a vehicle outside the caller's scope."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("page.vehicles", "page.fitness", "page.enforcement")}

    @extend_schema(responses={200: ser.VehicleProfile})
    def get(self, request: Request, pk: str) -> Response:
        vehicle = _scoped_vehicle(request, pk)
        return Response(ser.VehicleProfile(profiles.vehicle_profile(vehicle, request.user)).data)


class VehicleTimelineView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": ("page.vehicles", "page.fitness", "page.enforcement")}

    @extend_schema(parameters=TIMELINE_PARAMS, responses={200: ser.TimelinePage})
    def get(self, request: Request, pk: str) -> Response:
        vehicle = _scoped_vehicle(request, pk)
        before, limit = _cursor(request)
        page = timeline.build("vehicle", vehicle.pk, user=request.user, before=before, limit=limit)
        return Response(ser.TimelinePage(page).data)


def _scoped_vehicle(request: Request, pk: str) -> Any:
    from apps.iam.selectors import effective_access

    access = effective_access(request.user)
    held = [c for c in ("page.vehicles", "page.fitness", "page.enforcement") if access.has(c)]
    qs = selectors.vehicle_queryset().none()
    for code in held:
        qs = qs | selectors.scope_vehicles(request.user, permission=code)
    try:
        vehicle = qs.filter(pk=pk).first()
    except DjangoValidationError:  # not a UUID
        vehicle = None
    if vehicle is None:
        raise Http404
    return vehicle


class OwnerSummaryView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": "page.owners"}

    @extend_schema(responses={200: ser.OwnerSummary})
    def get(self, request: Request, pk: str) -> Response:
        person = _person_or_404(pk, owner=True)
        return Response(ser.OwnerSummary(profiles.owner_summary(person, request.user)).data)


class DriverSummaryView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": "page.drivers"}

    @extend_schema(responses={200: ser.DriverSummary})
    def get(self, request: Request, pk: str) -> Response:
        person = _person_or_404(pk, owner=False)
        return Response(ser.DriverSummary(profiles.driver_summary(person, request.user)).data)


class PersonTimelineView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": ("page.owners", "page.drivers")}

    @extend_schema(parameters=TIMELINE_PARAMS, responses={200: ser.TimelinePage})
    def get(self, request: Request, pk: str) -> Response:
        try:
            person = Person.objects.filter(pk=pk).first()
        except DjangoValidationError:  # not a UUID
            person = None
        if person is None:
            raise Http404
        before, limit = _cursor(request)
        page = timeline.build("person", person.pk, user=request.user, before=before, limit=limit)
        return Response(ser.TimelinePage(page).data)


class GarageVehiclesView(APIView):
    """``GET /geo/garages/{id}/vehicles/``: the vehicles whose current primary garage this is,
    limited to the vehicles the caller may see (``page.garages`` or ``page.map`` scope)."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("page.garages", "page.map")}

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        from apps.geo.models import Garage

        garage = Garage.objects.filter(pk=pk).first() if _is_uuid(pk) else None
        if garage is None:
            raise Http404
        permission = "page.map" if user_has_permission(request.user, "page.map") else "page.garages"
        return Response(
            {
                "garage": {
                    "id": str(garage.pk),
                    "garage_no": garage.garage_no,
                    "name_bn": garage.name_bn,
                    "name_en": garage.name_en,
                    "capacity": garage.capacity,
                },
                "vehicles": profiles.garage_vehicles(request.user, garage, permission),
            }
        )
