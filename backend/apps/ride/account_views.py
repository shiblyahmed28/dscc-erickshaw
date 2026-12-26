"""The ride accounts (RD1.2, docs/API.md ``ride``): sign-in, the rider's profile, how a driver
joins, and the officers' pages for drivers and riders. Mobile and licence numbers are only ever in
request bodies."""

from typing import Any, cast

from django.db.models import Exists, OuterRef, Prefetch, QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed, NotFound
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission, permission_codes_for
from apps.fleet.models import Vehicle
from apps.iam.enums import ScopeType
from apps.iam.scoping import ScopedQuerySetMixin, scope_queryset
from apps.iam.selectors import effective_access

from . import account_serializers as ser
from . import accounts, onboarding, selectors, tokens
from .account_models import DriverVehicleLink, RideAccount, RideDriver
from .authentication import HasRideAccount, RideAuthMixin
from .enums import AccountStatus, DriverStatus
from .throttles import RefreshThrottle, SignInThrottle

VIEW = "ride.view"
DRIVERS = "ride.manage_drivers"
RIDERS = "ride.manage_riders"
COUNTER = "application.create_counter"  # whoever serves an owner at the desk


def _account(request: Request) -> RideAccount:
    return cast(Any, request.user).account


def _ip(request: Request) -> str | None:
    from apps.core.audit import context_from_request

    return cast(Any, context_from_request(request)).get("ip")


class _Open(APIView):
    """Before the sign-in: nobody is known, so no token is read either."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [SignInThrottle]


class RideOtpStartView(_Open):
    @extend_schema(request=ser.RideOtpStartSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        body = ser.RideOtpStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        selectors.need_ride_on()
        accounts.start_sign_in(mobile=body.validated_data["mobile"], ip=_ip(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class RideOtpVerifyView(_Open):
    @extend_schema(request=ser.RideOtpVerifySerializer, responses=ser.RideSignedInSerializer)
    def post(self, request: Request) -> Response:
        body = ser.RideOtpVerifySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        selectors.need_ride_on()
        account, session = accounts.finish_sign_in(**body.validated_data)
        return _no_store(
            ser.RideSignedInSerializer(
                {
                    "access_token": session.access_token,
                    "expires_in": session.expires_in,
                    "refresh_token": session.refresh_token,
                    "account": account,
                }
            ).data
        )


class RideRefreshView(_Open):
    throttle_classes = [RefreshThrottle]

    @extend_schema(request=ser.RideRefreshSerializer, responses=ser.RideSessionSerializer)
    def post(self, request: Request) -> Response:
        body = ser.RideRefreshSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            session = tokens.refresh(
                body.validated_data["refresh_token"], body.validated_data["device_id"]
            )
        except tokens.TokenInvalid:
            raise AuthenticationFailed() from None
        return _no_store(ser.RideSessionSerializer(session).data)

    def get_authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="ride"'  # so a refused token is a 401, not a 403


class RideLogoutView(_Open):
    throttle_classes = [RefreshThrottle]

    @extend_schema(request=ser.RideLogoutSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        body = ser.RideLogoutSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        tokens.close(body.validated_data["refresh_token"])
        return Response(status=status.HTTP_204_NO_CONTENT)


def _no_store(data: Any, code: int = 200) -> Response:
    response = Response(data, status=code)
    response["Cache-Control"] = "no-store"
    return response


# ================================================================ the rider
class _App(RideAuthMixin, APIView):
    permission_classes = [HasRideAccount]


class RideMeView(_App):
    @extend_schema(responses=ser.RideMeSerializer)
    def get(self, request: Request) -> Response:
        return Response(ser.RideMeSerializer(_account(request)).data)

    @extend_schema(request=ser.RideMeInputSerializer, responses=ser.RideMeSerializer)
    def patch(self, request: Request) -> Response:
        body = ser.RideMeInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        account = accounts.update_profile(account=_account(request), **body.validated_data)
        return Response(ser.RideMeSerializer(account).data)

    @extend_schema(responses={204: None})
    def delete(self, request: Request) -> Response:
        accounts.delete_account(account=_account(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class RideContactsView(_App):
    @extend_schema(request=ser.RideContactSerializer, responses={201: ser.RideContactSerializer})
    def post(self, request: Request) -> Response:
        body = ser.RideContactSerializer(data=request.data)
        selectors.need_ride_on()
        body.is_valid(raise_exception=True)
        contact = accounts.add_contact(account=_account(request), **body.validated_data)
        return Response(ser.RideContactSerializer(contact).data, status=201)


class RideContactView(_App):
    @extend_schema(responses={204: None})
    def delete(self, request: Request, pk: str) -> Response:
        if not accounts.remove_contact(account=_account(request), contact_id=pk):
            raise NotFound()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ================================================================ the driver joins
def driver_status(account: RideAccount) -> dict[str, Any]:
    driver = (
        RideDriver.objects.select_related("licence__holder_person", "account")
        .filter(account=account)
        .first()
    )
    if driver is None:
        reason = onboarding._reason("RIDE_LICENCE_FIRST")
        return {
            "status": None, "reason": "", "name_bn": "", "name_en": "", "licence_no": "",
            "licence_valid_until": None, "missing": [reason], "vehicles": [],
        }  # fmt: skip
    person = driver.licence.holder_person
    links = (
        DriverVehicleLink.objects.select_related("vehicle", "driver__licence")
        .prefetch_related("vehicle__registrations")
        .filter(driver=driver, revoked_at__isnull=True)
    )
    return {
        "status": driver.status,
        "reason": driver.reason,
        "name_bn": getattr(person, "name_bn", ""),
        "name_en": getattr(person, "name_en", ""),
        "licence_no": driver.licence.licence_no,
        "licence_valid_until": driver.licence.valid_until,
        "missing": onboarding.problems(driver),
        "vehicles": links,
    }


class _Driver(_App):
    def _answer(self, request: Request) -> Response:
        return Response(ser.RideDriverStatusSerializer(driver_status(_account(request))).data)


class RideDriverStatusView(_Driver):
    @extend_schema(responses=ser.RideDriverStatusSerializer)
    def get(self, request: Request) -> Response:
        return self._answer(request)


class RideOnboardLicenceView(_Driver):
    @extend_schema(request=ser.RideLicenceInputSerializer, responses={204: None})
    def post(self, request: Request) -> Response:
        body = ser.RideLicenceInputSerializer(data=request.data)
        selectors.need_ride_on()
        body.is_valid(raise_exception=True)
        onboarding.start_licence(account=_account(request), **body.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RideOnboardLicenceVerifyView(_Driver):
    @extend_schema(request=ser.RideCodeSerializer, responses=ser.RideDriverStatusSerializer)
    def post(self, request: Request) -> Response:
        body = ser.RideCodeSerializer(data=request.data)
        selectors.need_ride_on()
        body.is_valid(raise_exception=True)
        onboarding.finish_licence(account=_account(request), code=body.validated_data["code"])
        return self._answer(request)


class RideOnboardVehicleView(_Driver):
    """204: a code went to the owner. 200 with the status: no code was needed, it is linked."""

    @extend_schema(
        request=ser.RideVehicleInputSerializer,
        responses={200: ser.RideDriverStatusSerializer, 204: None},
    )
    def post(self, request: Request) -> Response:
        body = ser.RideVehicleInputSerializer(data=request.data)
        selectors.need_ride_on()
        body.is_valid(raise_exception=True)
        link = onboarding.start_vehicle(
            account=_account(request), number=body.validated_data["registration_no"]
        )
        return self._answer(request) if link else Response(status=status.HTTP_204_NO_CONTENT)


class RideOnboardVehicleVerifyView(_Driver):
    @extend_schema(request=ser.RideCodeSerializer, responses=ser.RideDriverStatusSerializer)
    def post(self, request: Request) -> Response:
        body = ser.RideCodeSerializer(data=request.data)
        selectors.need_ride_on()
        body.is_valid(raise_exception=True)
        onboarding.finish_vehicle(account=_account(request), code=body.validated_data["code"])
        return self._answer(request)


# ================================================================ officers
class DriverViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet[RideDriver],
):
    """The drivers of the app. A driver belongs to the zones of the e-rickshaws they are linked
    to; without one yet, to the users of the whole city."""

    permission_classes = [HasPermission]
    permission_map = {
        "list": (VIEW, DRIVERS),
        "retrieve": (VIEW, DRIVERS),
        "approve": DRIVERS,
        "refuse": DRIVERS,
        "suspend": DRIVERS,
        "reinstate": DRIVERS,
        "unlink": DRIVERS,
    }
    scope_paths = {"OP_ZONE": "links__vehicle__op_zone_id"}
    queryset = RideDriver.objects.select_related(
        "account", "licence__holder_person", "decided_by"
    ).exclude(status=DriverStatus.CLOSED)
    filter_backends: list[Any] = []

    def get_serializer_class(self) -> Any:
        return (
            ser.RideDriverRowSerializer
            if self.action == "list"
            else (ser.RideDriverDetailSerializer)
        )

    def get_queryset(self) -> QuerySet[RideDriver]:
        qs = self._with_links(super().get_queryset().distinct())
        if not self._whole_city():
            # a consent that has ended gives the zone no say any more
            here = self._links().filter(driver=OuterRef("pk"), revoked_at__isnull=True)
            qs = qs.filter(Exists(here))
        wanted = self.request.query_params.get("status", "")
        if self.action == "list" and wanted in DriverStatus.values:
            qs = qs.filter(status=wanted)
        return qs

    def _codes(self) -> list[str]:
        codes = permission_codes_for(self, self.request)
        return [c for c in codes if effective_access(self.request.user).has(c)]

    def _whole_city(self) -> bool:
        access = effective_access(self.request.user)
        return any(s.type == ScopeType.ALL for c in self._codes() for s in access.scopes_for(c))

    def _links(self) -> QuerySet[DriverVehicleLink]:
        """The consents for e-rickshaws of the officer's own zones."""
        found = DriverVehicleLink.objects.none()
        for code in self._codes():
            found = found | scope_queryset(
                DriverVehicleLink.objects.all(),
                self.request.user,
                code,
                scope_field="vehicle__op_zone_id",
            )
        return found

    def _with_links(self, qs: QuerySet[RideDriver]) -> QuerySet[RideDriver]:
        links = self._links().select_related("vehicle", "owner_person", "driver__licence")
        return qs.prefetch_related(
            Prefetch("links", links.prefetch_related("vehicle__registrations"))
        )

    def _show(self, driver: RideDriver) -> Response:
        """The driver after an action, also when the officer just ended the zone's last consent."""
        row = self._with_links(self.queryset.all()).get(pk=driver.pk)
        return Response(self.get_serializer(row).data)

    @extend_schema(parameters=[OpenApiParameter("status", str, enum=DriverStatus.values)])
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)

    def _decide(self, request: Request, what: str) -> Response:
        driver = self.get_object()
        body = ser.RideReasonInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        onboarding.officer_decides(
            actor=request.user,
            driver_id=driver.pk,
            action=what,
            reason=body.validated_data["reason"],
            request=request,
        )
        return self._show(driver)

    @extend_schema(request=ser.RideReasonInputSerializer, responses=ser.RideDriverDetailSerializer)
    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str) -> Response:
        return self._decide(request, "approve")

    @extend_schema(request=ser.RideReasonInputSerializer, responses=ser.RideDriverDetailSerializer)
    @action(detail=True, methods=["post"])
    def refuse(self, request: Request, pk: str) -> Response:
        return self._decide(request, "refuse")

    @extend_schema(request=ser.RideReasonInputSerializer, responses=ser.RideDriverDetailSerializer)
    @action(detail=True, methods=["post"])
    def suspend(self, request: Request, pk: str) -> Response:
        return self._decide(request, "suspend")

    @extend_schema(request=ser.RideReasonInputSerializer, responses=ser.RideDriverDetailSerializer)
    @action(detail=True, methods=["post"])
    def reinstate(self, request: Request, pk: str) -> Response:
        return self._decide(request, "reinstate")

    @extend_schema(request=ser.RideUnlinkInputSerializer, responses=ser.RideDriverDetailSerializer)
    @action(detail=True, methods=["post"])
    def unlink(self, request: Request, pk: str) -> Response:
        driver = self.get_object()
        body = ser.RideUnlinkInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        link = self._links().filter(driver=driver, pk=body.validated_data["link_id"]).first()
        if link is None:
            raise NotFound()
        onboarding.revoke_link(
            link=link,
            actor=request.user,
            reason=accounts.need_reason(body.validated_data["reason"]),
            request=request,
        )
        return self._show(driver)


class RiderViewSet(ScopedQuerySetMixin, viewsets.GenericViewSet[RideAccount]):
    """The accounts of the app. A rider belongs to no zone, so only a permission for the whole
    city shows them (fail closed)."""

    permission_classes = [HasPermission]
    permission_map = {
        "search": (VIEW, RIDERS),
        "block": RIDERS,
        "unblock": RIDERS,
        "end_sessions": RIDERS,
    }
    queryset = RideAccount.objects.exclude(status=AccountStatus.DELETED).annotate(
        is_driver=Exists(
            RideDriver.objects.filter(account=OuterRef("pk")).exclude(status=DriverStatus.CLOSED)
        )
    )
    serializer_class = ser.RideRiderSerializer
    filter_backends: list[Any] = []

    @extend_schema(
        request=ser.RideRiderSearchSerializer, responses=ser.RideRiderSerializer(many=True)
    )
    @action(detail=False, methods=["post"])
    def search(self, request: Request) -> Response:
        body = ser.RideRiderSearchSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        qs = self.get_queryset()
        if body.validated_data.get("mobile"):
            qs = qs.filter(mobile=accounts.mobile_of(body.validated_data["mobile"]))
        if body.validated_data.get("status"):
            qs = qs.filter(status=body.validated_data["status"])
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def _act(self, request: Request, do: Any) -> Response:
        rider = self.get_object()
        body = ser.RideReasonInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        do(
            actor=request.user,
            account_id=rider.pk,
            reason=body.validated_data["reason"],
            request=request,
        )
        return Response(self.get_serializer(self.get_object()).data)

    @extend_schema(request=ser.RideReasonInputSerializer, responses=ser.RideRiderSerializer)
    @action(detail=True, methods=["post"])
    def block(self, request: Request, pk: str) -> Response:
        return self._act(request, lambda **kw: accounts.set_blocked(blocked=True, **kw))

    @extend_schema(request=ser.RideReasonInputSerializer, responses=ser.RideRiderSerializer)
    @action(detail=True, methods=["post"])
    def unblock(self, request: Request, pk: str) -> Response:
        return self._act(request, lambda **kw: accounts.set_blocked(blocked=False, **kw))

    @extend_schema(request=ser.RideReasonInputSerializer, responses=ser.RideRiderSerializer)
    @action(detail=True, methods=["post"], url_path="end-sessions")
    def end_sessions(self, request: Request, pk: str) -> Response:
        return self._act(request, accounts.end_sessions)


class VehicleRideDriversView(APIView):
    """The app's drivers of one e-rickshaw, for its profile page. The counter ends a consent here
    when the owner asks for it (spec §3.3 step 4)."""

    permission_classes = [HasPermission]
    permission_map = {"get": (VIEW, DRIVERS, COUNTER), "post": (DRIVERS, COUNTER)}

    def _vehicle(self, request: Request, pk: str) -> Vehicle:
        reachable = Vehicle.objects.none()
        for permission in self.permission_map[str(request.method).lower()]:
            reachable = reachable | scope_queryset(
                Vehicle.objects.all(), request.user, permission, scope_field="op_zone_id"
            )
        vehicle = reachable.filter(pk=pk).first()
        if vehicle is None:
            raise NotFound()
        return vehicle

    @extend_schema(responses=ser.RideOwnerLinkSerializer(many=True))
    def get(self, request: Request, pk: str) -> Response:
        return Response(_links_of(self._vehicle(request, pk)))

    @extend_schema(
        request=ser.RideUnlinkInputSerializer, responses=ser.RideOwnerLinkSerializer(many=True)
    )
    def post(self, request: Request, pk: str) -> Response:
        vehicle = self._vehicle(request, pk)
        body = ser.RideUnlinkInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        end_consent(
            vehicle=vehicle,
            link_id=body.validated_data["link_id"],
            actor=request.user,
            reason=accounts.need_reason(body.validated_data["reason"]),
            request=request,
        )
        return Response(_links_of(vehicle))


def _links_of(vehicle: Vehicle) -> Any:
    return ser.RideOwnerLinkSerializer(onboarding.links_of_vehicle(vehicle), many=True).data


def end_consent(*, vehicle: Vehicle, link_id: Any, actor: Any, reason: str, request: Any) -> None:
    link = onboarding.links_of_vehicle(vehicle).filter(pk=link_id).first()
    if link is None:
        raise NotFound()
    onboarding.revoke_link(link=link, actor=actor, reason=reason, request=request)
