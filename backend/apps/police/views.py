"""Police endpoints (W6.1): divisions and the ward map, inspection places, slots and bookings.
Booking lists are scoped by police division (a booking outside the caller's divisions is a 404)."""

from typing import Any, cast

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import demo
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.geo.models import Ward
from apps.iam.models import User
from apps.workflow.models import Application

from . import dashboard, selectors, serializers, services
from .models import (
    InspectionBooking,
    InspectionPlace,
    InspectionSlot,
    PoliceDivision,
    PoliceDivisionWard,
)

PAGE = selectors.PAGE
MANAGE = selectors.MANAGE
SLOT = "slot.manage"
DIVISION = "division.manage"


def _user(request: Request) -> User:
    return cast(User, request.user)


class DivisionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": (PAGE, DIVISION),
        "retrieve": (PAGE, DIVISION),
        "create": DIVISION,
        "update": DIVISION,
        "partial_update": DIVISION,
        "ward_map": (PAGE, DIVISION),
        "set_ward": DIVISION,
        "route": DIVISION,
    }
    serializer_class = serializers.DivisionSerializer
    pagination_class = None
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self) -> QuerySet[PoliceDivision]:
        return PoliceDivision.objects.all()

    def perform_create(self, serializer: Any) -> None:
        serializer.instance = services.save_division(
            actor=_user(self.request), **serializer.validated_data
        )

    def perform_update(self, serializer: Any) -> None:
        serializer.instance = services.save_division(
            actor=_user(self.request), division=serializer.instance, **serializer.validated_data
        )

    @extend_schema(responses={200: serializers.WardMapSerializer(many=True)})
    @action(detail=False, methods=["get"], url_path="ward-map", pagination_class=None)
    def ward_map(self, request: Request) -> Response:
        """Every ward with its division (a ward not yet mapped is listed with ``division`` null)."""
        links = {
            link.ward_id: link
            for link in PoliceDivisionWard.objects.select_related("ward", "division")
        }
        rows = []
        for ward in Ward.objects.filter(is_active=True).order_by("number"):
            link = links.get(ward.pk)
            rows.append(
                {
                    "ward_id": str(ward.pk),
                    "ward_number": ward.number,
                    "ward_name_bn": ward.name_bn,
                    "ward_name_en": ward.name_en,
                    "division": str(link.division_id) if link else None,
                    "needs_review": link.needs_review if link else True,
                }
            )
        return Response(rows)

    @extend_schema(
        request=serializers.WardMapWriteSerializer,
        responses={200: serializers.WardMapSerializer},
    )
    @action(detail=False, methods=["put"], url_path=r"ward-map/(?P<ward_id>[^/.]+)")
    def set_ward(self, request: Request, ward_id: str) -> Response:
        ward = get_object_or_404(Ward, pk=ward_id)
        body = serializers.WardMapWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        link = services.set_ward_division(
            actor=_user(request),
            ward_id=ward.pk,
            division=body.validated_data["division"],
            reviewed=body.validated_data["reviewed"],
        )
        return Response(serializers.WardMapSerializer(link).data)

    @extend_schema(
        request=serializers.RouteSerializer,
        responses={200: dict},
    )
    @action(detail=False, methods=["post"], url_path=r"route/(?P<application_id>[^/.]+)")
    def route(self, request: Request, application_id: str) -> Response:
        """Route an application to a division by hand (ward not mapped, or a correction)."""
        app = get_object_or_404(Application, pk=application_id)
        body = serializers.RouteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services.set_division(
            actor=_user(request), application=app, division=body.validated_data["division"]
        )
        return Response(
            {"application": str(app.pk), "division": str(body.validated_data["division"].pk)}
        )


class PlaceViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": (PAGE, DIVISION, SLOT),
        "create": DIVISION,
        "update": DIVISION,
        "partial_update": DIVISION,
    }
    serializer_class = serializers.PlaceSerializer
    pagination_class = None
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self) -> QuerySet[InspectionPlace]:
        qs = selectors.places(_user(self.request))
        if self.action in ("update", "partial_update", "create"):
            # writing needs ``division.manage`` over the place's division (W6 audit)
            return selectors.scope_by_division(
                InspectionPlace.objects.all(), _user(self.request), DIVISION
            )
        division = self.request.query_params.get("division")
        return qs.filter(**{"division_id": division}) if division else qs

    def perform_create(self, serializer: Any) -> None:
        if (
            not selectors.scope_by_division(
                InspectionPlace.objects.filter(division=serializer.validated_data["division"]),
                _user(self.request),
                DIVISION,
            ).exists()
            and InspectionPlace.objects.filter(
                division=serializer.validated_data["division"]
            ).exists()
        ):
            raise PermissionDenied()
        serializer.instance = services.save_place(
            actor=_user(self.request), **serializer.validated_data
        )

    def perform_update(self, serializer: Any) -> None:
        serializer.instance = services.save_place(
            actor=_user(self.request), place=serializer.instance, **serializer.validated_data
        )


class SlotViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": (PAGE, SLOT),
        "publish": SLOT,
        "close": SLOT,
    }
    serializer_class = serializers.SlotSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[InspectionSlot]:
        from django.db.models import Count, Q

        from .enums import OPEN_STATUSES

        open_now = Q(bookings__status__in=[s.value for s in OPEN_STATUSES])
        qs = (
            InspectionSlot.objects.select_related("place")
            .annotate(used=Count("bookings", filter=open_now))
            .filter(place__in=selectors.places(_user(self.request)))
        )
        params = self.request.query_params
        if params.get("place"):
            qs = qs.filter(**{"place_id": params["place"]})
        if params.get("from") and not demo.any_inspection_date():  # TEMPORARY (ADR-X93)
            qs = qs.filter(date__gte=params["from"])
        return qs.order_by("date", "start_time")

    @extend_schema(
        request=serializers.PublishSlotsSerializer,
        responses={201: serializers.SlotSerializer(many=True)},
    )
    @action(detail=False, methods=["post"])
    def publish(self, request: Request) -> Response:
        body = serializers.PublishSlotsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        place = data["place"]
        if not selectors.places(_user(request)).filter(pk=place.pk).exists():
            raise BusinessRuleError.from_code("SLOT_OTHER_DIVISION")
        slots = services.publish_slots(actor=_user(request), **data)
        return Response(
            serializers.SlotSerializer(slots, many=True).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(request=None, responses={200: serializers.SlotSerializer})
    @action(detail=True, methods=["post"])
    def close(self, request: Request, pk: str) -> Response:
        slot = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(
            serializers.SlotSerializer(services.close_slot(actor=_user(request), slot=slot)).data
        )


class BookingViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": PAGE,
        "retrieve": PAGE,
        "confirm": MANAGE,
        "reschedule": MANAGE,
        "cancel": MANAGE,
        "no_show": MANAGE,
        "claim": MANAGE,
    }
    serializer_class = serializers.BookingSerializer

    def get_queryset(self) -> QuerySet[InspectionBooking]:
        qs = selectors.scope_bookings(_user(self.request)).select_related(
            "application__applicant_person", "division", "place", "assigned_to", "slot"
        )
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status__in=params["status"].split(","))
        if params.get("division"):
            qs = qs.filter(**{"division_id": params["division"]})
        if params.get("mine") == "1":
            qs = qs.filter(assigned_to=_user(self.request))
        if params.get("unassigned") == "1":
            qs = qs.filter(assigned_to__isnull=True)
        return qs.order_by("scheduled_on", "created_at")

    def _one(self, pk: str) -> InspectionBooking:
        return get_object_or_404(self.get_queryset(), pk=pk)

    def _out(self, booking: InspectionBooking) -> Response:
        fresh = self.get_queryset().get(pk=booking.pk)
        return Response(serializers.BookingSerializer(fresh).data)

    @extend_schema(
        request=serializers.ConfirmSerializer, responses={200: serializers.BookingSerializer}
    )
    @action(detail=True, methods=["post"])
    def confirm(self, request: Request, pk: str) -> Response:
        body = serializers.ConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        booking = services.confirm(
            actor=_user(request),
            booking=self._one(pk),
            slot_id=d["slot"].pk if d.get("slot") else None,
            place_id=d["place"].pk if d.get("place") else None,
            on=d.get("date"),
            start=d.get("start_time"),
            end=d.get("end_time"),
        )
        return self._out(booking)

    @extend_schema(
        request=serializers.RescheduleSerializer, responses={200: serializers.BookingSerializer}
    )
    @action(detail=True, methods=["post"])
    def reschedule(self, request: Request, pk: str) -> Response:
        body = serializers.RescheduleSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        booking = services.reschedule(
            actor=_user(request),
            booking=self._one(pk),
            reason=d["reason"],
            slot_id=d["slot"].pk if d.get("slot") else None,
            place_id=d["place"].pk if d.get("place") else None,
            on=d.get("date"),
            start=d.get("start_time"),
            end=d.get("end_time"),
        )
        return self._out(booking)

    @extend_schema(
        request=serializers.CancelSerializer, responses={200: serializers.BookingSerializer}
    )
    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str) -> Response:
        body = serializers.CancelSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        booking = services.cancel(
            actor=_user(request), booking=self._one(pk), reason=body.validated_data["reason"]
        )
        return self._out(booking)

    @extend_schema(request=None, responses={200: serializers.BookingSerializer})
    @action(detail=True, methods=["post"], url_path="no-show")
    def no_show(self, request: Request, pk: str) -> Response:
        return self._out(services.mark_no_show(actor=_user(request), booking=self._one(pk)))

    @extend_schema(request=None, responses={200: serializers.BookingSerializer})
    @action(detail=True, methods=["post"])
    def claim(self, request: Request, pk: str) -> Response:
        return self._out(services.claim(actor=_user(request), booking=self._one(pk)))


DASHBOARD = dashboard.PAGE


class DashboardView(APIView):
    """What the police divisions have to do now (counts only, cut by division scope)."""

    permission_classes = [HasPermission]
    required_permission = DASHBOARD

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(dashboard.dashboard(_user(request)))


class FleetMapView(APIView):
    """Divisions, inspection places and the garages with their vehicles by fitness state.
    ``?state=EXPIRED,EXPIRING`` keeps only vehicles in those states."""

    permission_classes = [HasPermission]
    required_permission = DASHBOARD

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        raw = request.query_params.get("state", "")
        states = [s for s in raw.split(",") if s in dashboard.STATES]
        return Response(dashboard.fleet_map(_user(request), states=states or None))
