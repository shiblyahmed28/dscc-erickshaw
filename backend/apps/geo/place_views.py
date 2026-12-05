"""Garages, charging points and parking areas API (docs/API.md `geo`).

Read needs ``page.garages`` (garages also ``page.map``); every write needs ``garage.manage``. Lists
are scoped by the place's ward: OP_ZONE scope → the ward's zone, WARD scope → the ward itself.
"""

from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.permissions import HasPermission
from apps.iam.models import User
from apps.iam.scoping import ScopedQuerySetMixin, scope_queryset

from . import mapquery, place_services, selectors, serializers
from .models import ChargingPoint, Garage, ParkingArea

READ = ("page.garages", "page.map")
WRITE = "garage.manage"


class _PlaceViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": READ,
        "retrieve": READ,
        "geojson": READ,
        "create": WRITE,
        "partial_update": WRITE,
        "set_status": WRITE,
    }
    scope_paths = {"OP_ZONE": "ward__op_zone_id", "WARD": "ward_id"}
    pagination_class = None
    filter_backends: list[Any] = []
    kind = ""
    write_serializer: Any = serializers.PlaceWriteSerializer
    # X7.3: a garage is created only by a licence (REVISION_X §2 item 6: "no manual garage
    # creation anywhere"), so the garage viewset refuses a hand-made row.
    creatable = True

    def get_queryset(self) -> QuerySet[Any]:
        qs = super().get_queryset().select_related("ward__op_zone")
        params = self.request.query_params
        if params.get("ward"):
            qs = qs.filter(ward_id=params["ward"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("active") in {"1", "true"}:
            qs = qs.filter(is_active=True)
        return qs

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.places_geojson(qs, self.kind.upper())

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"])
    def geojson(self, request: Request) -> Response:
        qs = mapquery.narrow(self.filter_queryset(self.get_queryset()), "location", request)
        return Response(self.geojson_of(qs))  # points: nothing to simplify, so no cache either

    def _data(self, request: Request, partial: bool) -> dict[str, Any]:
        ser = self.write_serializer(data=request.data, partial=partial)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        if "ward" in data:
            data["ward_id"] = data.pop("ward")
        return data

    def _stays_in_scope(self, obj: Any) -> None:
        """A new or moved place must lie inside the writer's area (hard rule 3); raising inside
        the transaction undoes the write and its audit row."""
        scoped = scope_queryset(
            type(obj)._default_manager.all(),
            self.request.user,
            WRITE,
            scope_paths=self.scope_paths,
        )
        if not scoped.filter(pk=obj.pk).exists():
            bn, en = message_pair("OUTSIDE_YOUR_AREA")
            raise BusinessRuleError("OUTSIDE_YOUR_AREA", bn, en, status=403)

    def _out(self, obj: Any) -> Response:
        fresh = self.get_queryset().get(pk=obj.pk)
        return Response(self.get_serializer(fresh).data)

    @extend_schema(request=serializers.PlaceWriteSerializer)
    def create(self, request: Request) -> Response:
        if not self.creatable:
            bn, en = message_pair("GARAGE_CREATION_RETIRED")
            raise BusinessRuleError("GARAGE_CREATION_RETIRED", bn, en, status=403)
        data = self._data(request, False)
        with transaction.atomic():
            obj = place_services.create_place(
                actor=cast(User, request.user), kind=self.kind, request=request, **data
            )
            self._stays_in_scope(obj)
        fresh = self.get_queryset().model.objects.select_related("ward__op_zone").get(pk=obj.pk)
        return Response(self.get_serializer(fresh).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=serializers.PlaceWriteSerializer)
    def partial_update(self, request: Request, pk: str) -> Response:
        current = self.get_object()
        data = self._data(request, True)
        with transaction.atomic():
            obj = place_services.update_place(
                actor=cast(User, request.user),
                obj=current,
                kind=self.kind,
                request=request,
                **data,
            )
            self._stays_in_scope(obj)
        return self._out(obj)

    @extend_schema(request=serializers.PlaceStatusSerializer)
    @action(detail=True, methods=["post"], url_path="status")
    def set_status(self, request: Request, pk: str) -> Response:
        ser = serializers.PlaceStatusSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = place_services.set_place_status(
            actor=cast(User, request.user),
            obj=self.get_object(),
            kind=self.kind,
            status=ser.validated_data["status"],
            reason=ser.validated_data.get("reason", ""),
            request=request,
        )
        return self._out(obj)


class GarageViewSet(_PlaceViewSet):
    kind = "garage"
    queryset = Garage.objects.select_related("owner_person")
    serializer_class = serializers.GarageSerializer
    write_serializer = serializers.GarageWriteSerializer
    # X7.3: a garage comes only from a licence
    creatable = False

    def _data(self, request: Request, partial: bool) -> dict[str, Any]:
        data = super()._data(request, partial)
        if "owner_person" in data:
            data["owner_person_id"] = data.pop("owner_person")
        return data

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.garages_geojson(qs)


class ChargingPointViewSet(_PlaceViewSet):
    kind = "charging_point"
    queryset = ChargingPoint.objects.all()
    serializer_class = serializers.ChargingPointSerializer


class ParkingAreaViewSet(_PlaceViewSet):
    kind = "parking_area"
    queryset = ParkingArea.objects.all()
    serializer_class = serializers.ParkingAreaSerializer
