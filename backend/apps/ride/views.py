"""The ride API of RD1.1 (docs/API.md ``ride``): the homepage's fare box (public), the app's fares
and landmarks (ride token), and the officer pages for the tariff, the landmarks and the areas."""

from typing import Any, cast

from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, user_has_permission
from apps.iam.models import User
from apps.iam.scoping import ScopedQuerySetMixin, scope_queryset

from . import fares, selectors, services
from . import serializers as ser
from .authentication import HasRideAccount, RideAuthMixin
from .models import Place, ServiceArea, Tariff
from .throttles import PublicFareThrottle, PublicPlacesThrottle

VIEW = "ride.view"
EDIT_TARIFF = "ride.tariff.edit"
APPROVE_TARIFF = "ride.tariff.approve"
SETTINGS = "settings.dscc.ride"
READ_TARIFF = (VIEW, EDIT_TARIFF, APPROVE_TARIFF)
READ_PLACES = (VIEW, SETTINGS)
# the calculator of the tariff offers the landmarks
LIST_PLACES = (*READ_PLACES, EDIT_TARIFF, APPROVE_TARIFF)


# ================================================================ public: the homepage's fare box
class PublicFareBoxView(APIView):
    """``GET /public/ride/places/``: whether the homepage shows the fare box, and its landmarks."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [PublicPlacesThrottle]

    @extend_schema(responses=ser.RideFareBoxSerializer)
    def get(self, request: Request) -> Response:
        on = selectors.fare_box_on()
        body = {"enabled": on, "places": selectors.places() if on else []}
        response = Response(ser.RideFareBoxSerializer(body).data)
        response["Cache-Control"] = "public, no-cache"
        return response


class PublicFareView(APIView):
    """``GET /public/ride/fare/``: the DSCC fare between two landmarks or two points, now. Nothing
    is stored: no quote, no account, no address."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [PublicFareThrottle]

    @extend_schema(
        parameters=[ser.RidePublicFareQuerySerializer], responses=ser.RidePublicFareSerializer
    )
    def get(self, request: Request) -> Response:
        if not selectors.fare_box_on():
            raise BusinessRuleError.from_code("RIDE_OFF")
        query = ser.RidePublicFareQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        priced = services.price(self._end(data, "from"), self._end(data, "to"))
        body = {
            "fare": priced.fare.fare,
            "distance_m": priced.way.distance_m,
            "duration_s": priced.way.duration_s,
            "approximate": priced.way.approximate,
            "night": priced.fare.night,
        }
        response = Response(ser.RidePublicFareSerializer(body).data)
        response["Cache-Control"] = "no-store"
        return response

    @staticmethod
    def _end(data: dict[str, Any], end: str) -> Any:
        place_id = data.get(f"{end}_place")
        if place_id is None:
            return services.make_point(data[f"{end}_lng"], data[f"{end}_lat"])
        place = selectors.places().filter(pk=place_id).first()
        if place is None:
            raise BusinessRuleError.from_code("PLACE_NOT_FOUND")
        return place.location


# ================================================================ the app
class RidePlacesView(RideAuthMixin, APIView):
    """``GET /ride/places/?q=``: the landmarks, by either name."""

    permission_classes = [HasRideAccount]

    @extend_schema(
        parameters=[OpenApiParameter("q", str)], responses=ser.RidePlaceSerializer(many=True)
    )
    def get(self, request: Request) -> Response:
        rows = selectors.places(request.query_params.get("q", ""))
        return Response(ser.RidePlaceSerializer(rows, many=True).data)


class RideReverseView(RideAuthMixin, APIView):
    """``GET /ride/reverse/?lat=&lng=``: what to call a point on the map."""

    permission_classes = [HasRideAccount]

    @extend_schema(parameters=[ser.RidePointSerializer], responses=ser.RideNameSerializer)
    def get(self, request: Request) -> Response:
        query = ser.RidePointSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        name = selectors.name_at(query.validated_data["lng"], query.validated_data["lat"])
        return Response(ser.RideNameSerializer(name).data)


class RideQuoteView(RideAuthMixin, APIView):
    """``POST /ride/quotes/``: the fare for a trip, kept for a few minutes."""

    permission_classes = [HasRideAccount]

    @extend_schema(request=ser.RideQuoteInputSerializer, responses={201: ser.RideQuoteSerializer})
    def post(self, request: Request) -> Response:
        body = ser.RideQuoteInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        quote = services.make_quote(
            pickup=services.make_point(data["pickup"]["lng"], data["pickup"]["lat"]),
            drop=services.make_point(data["drop"]["lng"], data["drop"]["lat"]),
            when=data.get("pickup_at"),
            party_size=data["party_size"],
            prebook=data["prebook"],
            account_id=cast(Any, request.user).ride_account_id,
        )
        return Response(ser.RideQuoteSerializer(quote).data, status=status.HTTP_201_CREATED)


# ================================================================ officers: the tariff
class TariffViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet[Tariff],
):
    """The versions of the fare table. The fares are one for the whole city, so a user whose
    permission is limited to a zone sees none of them (fail closed)."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": READ_TARIFF,
        "retrieve": READ_TARIFF,
        "calculate": READ_TARIFF,
        "create": EDIT_TARIFF,
        "partial_update": EDIT_TARIFF,
        "retire": (EDIT_TARIFF, APPROVE_TARIFF),
        "approve": APPROVE_TARIFF,
    }
    queryset = Tariff.objects.select_related("created_by", "approved_by")
    serializer_class = ser.RideTariffSerializer
    filter_backends: list[Any] = []

    def get_serializer_context(self) -> dict[str, Any]:
        now = timezone.now()
        current = selectors.tariff_at(now)
        return {
            **super().get_serializer_context(),
            "now": now,
            "current_id": current.pk if current else None,
            "two_person": bool(settings_store.get_value("RIDE_TARIFF_TWO_PERSON")),
            "may_approve": user_has_permission(self.request.user, APPROVE_TARIFF),
        }

    def _city_wide(self, permission: str) -> User:
        """A new version has no row to scope yet: the permission must cover the whole city."""
        user = cast(User, self.request.user)
        _need_city_wide(user, permission)
        return user

    def get_queryset(self) -> Any:
        qs = super().get_queryset()
        if self.action == "list" and self.request.query_params.get("in_force") == "true":
            current = selectors.tariff_at(timezone.now())
            return qs.filter(pk=current.pk if current else None)
        return qs

    @extend_schema(
        parameters=[OpenApiParameter("in_force", bool, description="Only the version in force")]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)

    def _out(self, tariff: Tariff, code: int = 200) -> Response:
        fresh = self.queryset.get(pk=tariff.pk)
        return Response(self.get_serializer(fresh).data, status=code)

    @extend_schema(request=ser.RideTariffInputSerializer, responses={201: ser.RideTariffSerializer})
    def create(self, request: Request) -> Response:
        actor = self._city_wide(EDIT_TARIFF)
        body = ser.RideTariffInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        tariff = services.create_tariff(actor=actor, request=request, **body.validated_data)
        return self._out(tariff, status.HTTP_201_CREATED)

    @extend_schema(request=ser.RideTariffInputSerializer, responses=ser.RideTariffSerializer)
    def partial_update(self, request: Request, pk: str) -> Response:
        current = self.get_object()
        body = ser.RideTariffInputSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        return self._out(
            services.update_tariff(
                actor=request.user, tariff_id=current.pk, request=request, **body.validated_data
            )
        )

    @extend_schema(request=ser.RideTariffApprovalSerializer, responses=ser.RideTariffSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str) -> Response:
        current = self.get_object()
        body = ser.RideTariffApprovalSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return self._out(
            services.approve_tariff(
                actor=request.user,
                tariff_id=current.pk,
                seen=body.validated_data["seen"],
                request=request,
            )
        )

    @extend_schema(request=None, responses=ser.RideTariffSerializer)
    @action(detail=True, methods=["post"])
    def retire(self, request: Request, pk: str) -> Response:
        current = self.get_object()
        return self._out(
            services.retire_tariff(actor=request.user, tariff_id=current.pk, request=request)
        )

    @extend_schema(
        request=ser.RideCalculatorInputSerializer, responses=ser.RideCalculationSerializer
    )
    @action(detail=False, methods=["post"])
    def calculate(self, request: Request) -> Response:
        """Try a draft's numbers without saving them."""
        body = ser.RideCalculatorInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        numbers = data["tariff"]
        zones = services.zone_multipliers(numbers["zone_multiplier"])
        draft = Tariff(**{**numbers, "zone_multiplier": zones})
        when = data.get("at") or timezone.now()
        if data.get("pickup") and data.get("drop"):
            priced = services.price(
                services.make_point(data["pickup"]["lng"], data["pickup"]["lat"]),
                services.make_point(data["drop"]["lng"], data["drop"]["lat"]),
                when=when,
                prebook=data["prebook"],
                tariff=draft,
            )
            fare = priced.fare
            metres, seconds, approximate = (
                priced.way.distance_m,
                priced.way.duration_s,
                priced.way.approximate,
            )
        else:
            metres, seconds, approximate = int(data["km"] * 1000), None, False
            fare = fares.quote(
                draft,
                distance_m=metres,
                when=when,
                zone_code=data["zone_code"] or None,
                prebook=data["prebook"],
            )
        return Response(
            ser.RideCalculationSerializer(
                {
                    "distance_m": metres,
                    "duration_s": seconds,
                    "approximate": approximate,
                    "fare": fare.fare,
                    "breakdown": fare.as_dict(),
                }
            ).data
        )


def _need_city_wide(user: Any, permission: str) -> None:
    from apps.iam.enums import ScopeType
    from apps.iam.selectors import effective_access

    if not any(x.type == ScopeType.ALL for x in effective_access(user).scopes_for(permission)):
        raise BusinessRuleError.from_code("OUTSIDE_YOUR_AREA", status=403)


# ================================================================ officers: landmarks and areas
class PlaceViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet[Place],
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": LIST_PLACES,
        "retrieve": READ_PLACES,
        "create": SETTINGS,
        "partial_update": SETTINGS,
    }
    queryset = Place.objects.select_related("zone")
    serializer_class = ser.RidePlaceSerializer
    scope_paths = {"OP_ZONE": "zone_id"}
    pagination_class = None  # a list people know by heart: some dozens, all on the map
    filter_backends: list[Any] = []

    def _in_scope(self, place: Place) -> None:
        """A new or moved landmark must lie in the writer's zones; raising undoes the write."""
        mine = scope_queryset(
            Place.objects.all(), self.request.user, SETTINGS, scope_paths=self.scope_paths
        )
        if not mine.filter(pk=place.pk).exists():
            raise BusinessRuleError.from_code("OUTSIDE_YOUR_AREA", status=403)

    @staticmethod
    def _fields(data: dict[str, Any]) -> dict[str, Any]:
        out = dict(data)
        if "lng" in out or "lat" in out:
            if not ("lng" in out and "lat" in out):
                raise BusinessRuleError.from_code("LOCATION_INVALID")
            out["lon"] = out.pop("lng")
        return out

    @transaction.atomic
    @extend_schema(request=ser.RidePlaceInputSerializer, responses={201: ser.RidePlaceSerializer})
    def create(self, request: Request) -> Response:
        body = ser.RidePlaceInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        place = services.save_place(
            actor=request.user, request=request, **self._fields(body.validated_data)
        )
        self._in_scope(place)
        return Response(self.get_serializer(place).data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    @extend_schema(request=ser.RidePlaceInputSerializer, responses=ser.RidePlaceSerializer)
    def partial_update(self, request: Request, pk: str) -> Response:
        body = ser.RidePlaceInputSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        place = services.save_place(
            actor=request.user,
            place=self.get_object(),
            request=request,
            **self._fields(body.validated_data),
        )
        self._in_scope(place)
        return Response(self.get_serializer(place).data)


class AreaViewSet(mixins.ListModelMixin, viewsets.GenericViewSet[ServiceArea]):
    """The service areas. Whoever may read the ride pages sees them all (they are the background
    of every map); changing one needs the permission for the whole city."""

    permission_classes = [HasPermission]
    permission_map = {"list": READ_PLACES, "create": SETTINGS, "partial_update": SETTINGS}
    queryset = ServiceArea.objects.all()
    serializer_class = ser.RideAreaSerializer
    pagination_class = None
    filter_backends: list[Any] = []

    @extend_schema(request=ser.RideAreaInputSerializer, responses={201: ser.RideAreaSerializer})
    def create(self, request: Request) -> Response:
        _need_city_wide(request.user, SETTINGS)
        body = ser.RideAreaInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        area = services.save_area(actor=request.user, request=request, **body.validated_data)
        return Response(self.get_serializer(area).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=ser.RideAreaInputSerializer, responses=ser.RideAreaSerializer)
    def partial_update(self, request: Request, pk: str) -> Response:
        _need_city_wide(request.user, SETTINGS)
        body = ser.RideAreaInputSerializer(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        area = services.save_area(
            actor=request.user, area=self.get_object(), request=request, **body.validated_data
        )
        return Response(self.get_serializer(area).data)
