"""The trips over HTTP (RD1.3, docs/API.md ``ride``). The web socket carries the same messages;
these also work without one, so an app on a bad line asks every few seconds."""

from collections.abc import Callable
from typing import Any

from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessRuleError
from apps.core.pagination import StandardPagination
from apps.core.permissions import HasPermission
from apps.iam.scoping import scope_queryset

from . import dispatch, positions, trip_selectors, trips
from . import trip_serializers as ser
from .account_models import RideDriver
from .account_views import _account, _App
from .trip_models import Trip


def _page(view: APIView, request: Request, rows: Any, serializer: Any) -> Response:
    paginator: PageNumberPagination = StandardPagination()
    page: Any = paginator.paginate_queryset(rows, request, view=view)
    return paginator.get_paginated_response(serializer(page, many=True).data)


def _input(serializer: Any, request: Request) -> Any:
    body = serializer(data=request.data)
    body.is_valid(raise_exception=True)
    return body.validated_data


class RideNowView(_App):
    @extend_schema(
        parameters=[OpenApiParameter("after", int, description="The last ``event_id`` seen")],
        responses=ser.RideActiveSerializer,
    )
    def get(self, request: Request) -> Response:
        after = str(request.query_params.get("after", "0"))
        now = trip_selectors.now_of(_account(request), int(after) if after.isdecimal() else 0)
        return Response(ser.RideActiveSerializer(now).data)


# ================================================================ the rider
class RideTripsView(_App):
    @extend_schema(responses=ser.RideRiderTripSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = trip_selectors.of_rider(_account(request))
        return _page(self, request, rows, ser.RideRiderTripSerializer)

    @extend_schema(
        request=ser.RideTripInputSerializer, responses={201: ser.RideRiderTripSerializer}
    )
    def post(self, request: Request) -> Response:
        trip = trips.request_trip(
            account=_account(request), **_input(ser.RideTripInputSerializer, request)
        )
        return self._show(request, trip, status.HTTP_201_CREATED)

    def _show(self, request: Request, trip: Trip, code: int = 200) -> Response:
        row = trip_selectors.of_rider(_account(request)).get(pk=trip.pk)
        return Response(ser.RideRiderTripSerializer(row).data, status=code)


class RideTripView(_App):
    @extend_schema(responses=ser.RideRiderTripSerializer)
    def get(self, request: Request, pk: str) -> Response:
        trip = trip_selectors.of_rider(_account(request)).filter(pk=pk).first()
        if trip is None:
            raise NotFound()
        return Response(ser.RideRiderTripSerializer(trip).data)


class RideTripCancelView(RideTripsView):
    http_method_names = ["post", "options"]

    @extend_schema(request=ser.RideTripReasonSerializer, responses=ser.RideRiderTripSerializer)
    def post(self, request: Request, pk: str) -> Response:  # type: ignore[override]
        body = _input(ser.RideTripReasonSerializer, request)
        trip = trips.rider_cancels(account=_account(request), trip_id=pk, reason=body["reason"])
        return self._show(request, trip)


# ================================================================ the driver
class _Driver(_App):
    def driver(self, request: Request) -> RideDriver:
        driver = trip_selectors.driver_of(_account(request))
        if driver is None:
            raise BusinessRuleError.from_code("RIDE_LICENCE_FIRST")
        return driver

    def _show(self, driver: RideDriver, trip: Trip) -> Response:
        row = trip_selectors.full().get(pk=trip.pk)
        if row.driver_id != driver.pk:  # given back: nothing of the rider is theirs any more
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(ser.RideDriverTripSerializer(row).data)


class RideOnlineView(_Driver):
    @extend_schema(request=ser.RideOnlineSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        body = _input(ser.RideOnlineSerializer, request)
        positions.go_online(driver=self.driver(request), vehicle_id=body["vehicle_id"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class RideOfflineView(_Driver):
    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request) -> Response:
        positions.go_offline(driver=self.driver(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class RideLocationView(_Driver):
    @extend_schema(request=ser.RideLocationSerializer, responses=ser.RideLocationAnswerSerializer)
    def post(self, request: Request) -> Response:
        body = _input(ser.RideLocationSerializer, request)
        answer = positions.report(driver_id=self.driver(request).pk, **body)
        return Response(ser.RideLocationAnswerSerializer(answer).data)


class RideOffersView(_Driver):
    @extend_schema(responses=ser.RideOfferSerializer(many=True))
    def get(self, request: Request) -> Response:
        offer = trip_selectors.open_offer(self.driver(request))
        rows = [offer] if offer else []
        return Response(ser.RideOfferSerializer(rows, many=True).data)


class RideOfferAcceptView(_Driver):
    @extend_schema(request=None, responses=ser.RideDriverTripSerializer)
    def post(self, request: Request, pk: str) -> Response:
        driver = self.driver(request)
        return self._show(driver, dispatch.accept(driver=driver, offer_id=pk))


class RideOfferDeclineView(_Driver):
    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request, pk: str) -> Response:
        dispatch.decline(driver=self.driver(request), offer_id=pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RideDrivesView(_Driver):
    @extend_schema(responses=ser.RideDriverTripSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = trip_selectors.of_driver(self.driver(request))
        return _page(self, request, rows, ser.RideDriverTripSerializer)


class RideDriveView(_Driver):
    @extend_schema(responses=ser.RideDriverTripSerializer)
    def get(self, request: Request, pk: str) -> Response:
        trip = trip_selectors.of_driver(self.driver(request)).filter(pk=pk).first()
        if trip is None:
            raise NotFound()
        return Response(ser.RideDriverTripSerializer(trip).data)


class RideDriveStepView(_Driver):
    """One tap of the driver on their trip; ``do`` comes with the address."""

    do: Callable[..., Trip] = staticmethod(trips.arrived)

    @extend_schema(request=None, responses=ser.RideDriverTripSerializer)
    def post(self, request: Request, pk: str) -> Response:
        driver = self.driver(request)
        return self._show(driver, self.do(driver=driver, trip_id=pk))


class RideDriveStartView(_Driver):
    @extend_schema(request=ser.RidePinSerializer, responses=ser.RideDriverTripSerializer)
    def post(self, request: Request, pk: str) -> Response:
        driver = self.driver(request)
        body = _input(ser.RidePinSerializer, request)
        return self._show(driver, trips.start(driver=driver, trip_id=pk, pin=body["pin"]))


class RideDriveCancelView(_Driver):
    """204: the trip looks for another driver."""

    @extend_schema(
        request=ser.RideTripReasonSerializer,
        responses={200: ser.RideDriverTripSerializer, 204: None},
    )
    def post(self, request: Request, pk: str) -> Response:
        driver = self.driver(request)
        body = _input(ser.RideTripReasonSerializer, request)
        return self._show(
            driver, trips.driver_cancels(driver=driver, trip_id=pk, reason=body["reason"])
        )


class RideBookingsView(_Driver):
    @extend_schema(responses=ser.RideBookingSerializer(many=True))
    def get(self, request: Request) -> Response:
        rows = trip_selectors.bookings(self.driver(request))
        return _page(self, request, rows, ser.RideBookingSerializer)


class RideBookingClaimView(_Driver):
    @extend_schema(request=None, responses=ser.RideDriverTripSerializer)
    def post(self, request: Request, pk: str) -> Response:
        driver = self.driver(request)
        return self._show(driver, trips.claim(driver=driver, trip_id=pk))


class RideBookingReleaseView(_Driver):
    @extend_schema(request=ser.RideTripReasonSerializer, responses={204: None})
    def post(self, request: Request, pk: str) -> Response:
        body = _input(ser.RideTripReasonSerializer, request)
        trips.unclaim(driver=self.driver(request), trip_id=pk, reason=body["reason"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# ================================================================ officers
class RideOfficeCancelView(APIView):
    """An officer ends a trip, with a reason. The pages of the trips come with RD1.5."""

    permission_classes = [HasPermission]
    permission_map = {"post": "ride.monitor"}

    @extend_schema(request=ser.RideTripReasonSerializer, responses={204: None})
    def post(self, request: Request, pk: str) -> Response:
        here = scope_queryset(
            Trip.objects.all(), request.user, "ride.monitor", scope_field="pickup_zone_id"
        )
        if not here.filter(pk=pk).exists():
            raise NotFound()
        body = _input(ser.RideTripReasonSerializer, request)
        trips.office_cancels(actor=request.user, trip_id=pk, reason=body["reason"], request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)
