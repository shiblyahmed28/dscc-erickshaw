"""Geography API (docs/API.md `geo`): lists, writes and GeoJSON for the map.

Read needs ``page.map`` or ``page.settings``; every write needs ``settings.geo_manage``. Zone and
ward lists are filtered by the caller's scope (zone-scoped officers see only their zone).
"""

from typing import Any, cast

from django.db.models import Count, QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission
from apps.iam.models import User
from apps.iam.scoping import ScopedQuerySetMixin
from apps.iam.selectors import effective_access

from . import area_services, filters, mapquery, selectors, serializers, services
from .models import AdminZone, OpZone, RestrictedRoad, Route, SlowArea, Ward

READ = ("page.map", "page.settings")
WRITE = "settings.geo_manage"
# the dashboards filter and draw by zone and ward, so their holders read the zones (ADR-X86)
CHOOSE = (*READ, "page.dashboard", "page.zone_dashboard")


class _Base(viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    pagination_class = None
    filter_backends: list[Any] = []

    geo_field = "geom"  # the geometry column ``?bbox=`` is matched against

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        raise NotImplementedError

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "bbox", str, required=False, description="minLon,minLat,maxLon,maxLat"
            ),
            OpenApiParameter(
                "zoom", int, required=False, description="simplifies by zoom, cached 5 min"
            ),
        ],
        responses={200: dict},
    )
    @action(detail=False, methods=["get"])
    def geojson(self, request: Request) -> Response:
        qs = mapquery.narrow(self.filter_queryset(self.get_queryset()), self.geo_field, request)
        scope = ";".join(
            sorted(
                f"{s.type}:{','.join(sorted(map(str, s.ids)))}"
                for code in READ
                for s in effective_access(request.user).scopes_for(code)
            )
        )
        return Response(
            mapquery.cached_geojson(
                request, type(self).__name__, scope, lambda: self.geojson_of(qs)
            )
        )


class OpZoneViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    _Base,
):
    permission_map = {
        "list": CHOOSE,
        "retrieve": READ,
        "geojson": CHOOSE,
        "update": WRITE,
        "partial_update": WRITE,
    }
    scope_paths = {"OP_ZONE": "id"}
    geo_field = "boundary"
    serializer_class = serializers.OpZoneSerializer
    queryset = OpZone.objects.all()

    def get_queryset(self) -> QuerySet[OpZone]:
        return super().get_queryset().annotate(ward_count=Count("wards")).order_by("code")

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.zones_geojson(qs.filter(is_active=True))

    @extend_schema(
        request=serializers.OpZoneUpdateSerializer, responses=serializers.OpZoneSerializer
    )
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.OpZoneUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        zone = services.update_op_zone(
            actor=cast(User, request.user), zone=self.get_object(), changes=dict(ser.validated_data)
        )
        return Response(serializers.OpZoneSerializer(self.get_queryset().get(pk=zone.pk)).data)

    update = partial_update


class AdminZoneViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    _Base,
):
    geo_field = "boundary"
    permission_map = {
        "list": READ,
        "retrieve": READ,
        "geojson": READ,
        "create": WRITE,
        "update": WRITE,
        "partial_update": WRITE,
    }
    serializer_class = serializers.AdminZoneSerializer
    queryset = AdminZone.objects.order_by("number")

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.admin_zones_geojson(qs.filter(is_active=True))

    @extend_schema(
        request=serializers.AdminZoneWriteSerializer,
        responses={201: serializers.AdminZoneSerializer},
    )
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.AdminZoneWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        zone = services.save_admin_zone(
            actor=cast(User, request.user), instance=None, data=dict(ser.validated_data)
        )
        return Response(serializers.AdminZoneSerializer(zone).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=serializers.AdminZoneWriteSerializer, responses=serializers.AdminZoneSerializer
    )
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.AdminZoneWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        zone = services.save_admin_zone(
            actor=cast(User, request.user),
            instance=self.get_object(),
            data=dict(ser.validated_data),
        )
        return Response(serializers.AdminZoneSerializer(zone).data)

    update = partial_update


class WardViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    _Base,
):
    permission_map = {
        # audit X3: the ward filter of the licence list needs the names (scoped like the rest)
        "list": (*CHOOSE, "page.licences"),
        "retrieve": READ,
        "geojson": READ,
        "update": WRITE,
        "partial_update": WRITE,
        "assign": WRITE,
        "areas_text": "geo.area_manage",
        "areas_bulk_text": "geo.area_manage",
    }
    scope_paths = {"OP_ZONE": "op_zone_id", "WARD": "id"}
    geo_field = "boundary"
    serializer_class = serializers.WardSerializer
    queryset = Ward.objects.all()
    filter_backends = [*_Base.filter_backends]
    filterset_class = filters.WardFilter

    def get_queryset(self) -> QuerySet[Ward]:
        return super().get_queryset().select_related("op_zone").order_by("number")

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.wards_geojson(qs.filter(is_active=True))

    def filter_queryset(self, queryset: QuerySet[Any]) -> QuerySet[Any]:
        return filters.WardFilter(self.request.query_params, queryset=queryset).qs

    @extend_schema(request=serializers.WardUpdateSerializer, responses=serializers.WardSerializer)
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.WardUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ward = services.update_ward(
            actor=cast(User, request.user), ward=self.get_object(), changes=dict(ser.validated_data)
        )
        return Response(serializers.WardSerializer(self.get_queryset().get(pk=ward.pk)).data)

    update = partial_update

    @extend_schema(responses={200: dict})
    @action(detail=True, methods=["get"], url_path="areas/text")
    def areas_text(self, request: Request, pk: str) -> Response:
        """The ward's active areas as the text box content (one per line)."""
        return Response({"text": area_services.ward_text(self.get_object())})

    @extend_schema(request=serializers.AreaTextSerializer, responses={200: dict})
    @action(detail=True, methods=["post"], url_path="areas/bulk-text")
    def areas_bulk_text(self, request: Request, pk: str) -> Response:
        """Preview (``apply=false``, the default) or apply the text box: shows what would be
        added, renamed, re-activated and deactivated."""
        ward = self.get_object()
        ser = serializers.AreaTextSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        text = ser.validated_data["text"]
        if ser.validated_data["apply"]:
            plan = area_services.apply_ward_text(
                actor=cast(User, request.user), ward=ward, text=text
            )
        else:
            plan = area_services.preview_ward_text(ward=ward, text=text)
        return Response({"applied": ser.validated_data["apply"], **plan.as_dict()})

    @extend_schema(request=serializers.WardAssignSerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def assign(self, request: Request) -> Response:
        """Move wards to an operating zone (bulk). Needs the permission for all of DSCC."""
        if not effective_access(request.user).is_all(WRITE):
            raise PermissionDenied()
        ser = serializers.WardAssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        moved = services.assign_wards(
            actor=cast(User, request.user),
            zone_id=ser.validated_data["zone"],
            ward_ids=ser.validated_data["wards"],
        )
        return Response({"moved": [w.number for w in moved]})


class _LayerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    _Base,
):
    permission_map = {
        "list": READ,
        "retrieve": READ,
        "geojson": READ,
        "create": WRITE,
        "update": WRITE,
        "partial_update": WRITE,
    }
    write_serializer: Any
    detail_serializer: Any

    def get_serializer_class(self) -> Any:
        return self.detail_serializer if self.action == "retrieve" else self.serializer_class

    def save(self, instance: Any, data: dict[str, Any]) -> Any:
        raise NotImplementedError

    def _write(self, request: Request, instance: Any) -> Response:
        ser = self.write_serializer(data=request.data, partial=instance is not None)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        make_valid = bool(data.pop("make_valid", False))
        saved = self.save_layer(request, instance, data, make_valid)
        detail = self.detail_serializer(saved).data
        return Response(detail, status=status.HTTP_201_CREATED if instance is None else 200)

    def save_layer(
        self, request: Request, instance: Any, data: dict[str, Any], make_valid: bool
    ) -> Any:
        raise NotImplementedError

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return self._write(request, None)

    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return self._write(request, self.get_object())

    update = partial_update


class RouteViewSet(ScopedQuerySetMixin, _LayerViewSet):
    scope_paths = {"OP_ZONE": "op_zone_id"}
    serializer_class = serializers.RouteSerializer
    detail_serializer = serializers.RouteDetailSerializer
    write_serializer = serializers.RouteWriteSerializer
    queryset = Route.objects.select_related("op_zone").order_by("code")

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.layers_geojson("routes", qs.filter(is_active=True))

    def save_layer(
        self, request: Request, instance: Any, data: dict[str, Any], make_valid: bool
    ) -> Any:
        return services.save_route(
            actor=cast(User, request.user), instance=instance, data=data, make_valid=make_valid
        )


class RestrictedRoadViewSet(_LayerViewSet):
    serializer_class = serializers.RestrictedRoadSerializer
    detail_serializer = serializers.RestrictedRoadDetailSerializer
    write_serializer = serializers.RestrictedRoadWriteSerializer
    queryset = RestrictedRoad.objects.order_by("name_en")

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.layers_geojson("restricted-roads", qs.filter(is_active=True))

    def save_layer(
        self, request: Request, instance: Any, data: dict[str, Any], make_valid: bool
    ) -> Any:
        return services.save_restricted_road(
            actor=cast(User, request.user), instance=instance, data=data, make_valid=make_valid
        )


class SlowAreaViewSet(_LayerViewSet):
    serializer_class = serializers.SlowAreaSerializer
    detail_serializer = serializers.SlowAreaDetailSerializer
    write_serializer = serializers.SlowAreaWriteSerializer
    queryset = SlowArea.objects.order_by("name_en")

    def geojson_of(self, qs: QuerySet[Any]) -> dict[str, Any]:
        return selectors.layers_geojson("slow-areas", qs.filter(is_active=True))

    def save_layer(
        self, request: Request, instance: Any, data: dict[str, Any], make_valid: bool
    ) -> Any:
        return services.save_slow_area(
            actor=cast(User, request.user), instance=instance, data=data, make_valid=make_valid
        )


class PublicZonesView(APIView):
    """``GET /api/v1/public/zones/``: zone codes, names and colours for the verify page and the
    citizen portal. No geometry, no login."""

    permission_classes = [AllowAny]
    throttle_classes: list[Any] = []  # public, cached and harmless; many citizens share one address
    authentication_classes: list[Any] = []

    @extend_schema(responses=serializers.PublicZoneSerializer(many=True))
    def get(self, request: Request) -> Response:
        zones = OpZone.objects.filter(is_active=True).order_by("code")
        response = Response(serializers.PublicZoneSerializer(zones, many=True).data)
        response["Cache-Control"] = "public, max-age=300"
        return response


__all__ = ["NotFound"]
