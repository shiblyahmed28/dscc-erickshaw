"""Applications API (docs/API.md `workflow`): counter drafts, the wizard's lookups, and the
read-only application list/detail/timeline.

Drafts: ``application.create_counter`` (own drafts) or ``application.edit_draft`` (others' drafts in
scope). Applications: ``page.applications`` / ``application.view`` (zone scope, creator always).
Wizard lookups need only ``application.create_counter`` so a counter operator (who holds neither
``page.vehicles`` nor ``page.garages``) can finish the flow.
"""

from typing import Any, cast

from django.db.models import Count, QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import pii
from apps.core.permissions import HasPermission
from apps.fleet import selectors as fleet_selectors
from apps.fleet import services as fleet_services
from apps.fleet.models import ApprovedModel
from apps.geo import selectors as geo_selectors
from apps.geo.models import Garage, OpZone, Ward
from apps.iam.models import User
from apps.iam.selectors import effective_access

from . import selectors, serializers, services
from .enums import OPEN_STATES, ApplicationState
from .models import Application

CREATE = "application.create_counter"
EDIT = "application.edit_draft"
VIEW = ("page.applications", "application.view")


def _user(request: Request) -> User:
    return cast(User, request.user)


class DraftViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": (CREATE, EDIT),
        "retrieve": (CREATE, EDIT),
        "create": CREATE,
        "save_step": (CREATE, EDIT),
        "submit": (CREATE, EDIT),
        "withdraw": (CREATE, EDIT),
    }
    serializer_class = serializers.DraftSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[Application]:
        user = _user(self.request)
        qs = selectors.my_drafts(user)
        mine_only = self.action == "list" and self.request.query_params.get("mine") in {"1", "true"}
        if not mine_only and effective_access(user).has(EDIT):
            others = selectors.scope_applications(user, EDIT).filter(state=ApplicationState.DRAFT)
            qs = qs | others
        return qs.distinct().order_by("-updated_at")

    @extend_schema(
        request=serializers.DraftCreateSerializer, responses={201: serializers.DraftSerializer}
    )
    def create(self, request: Request) -> Response:
        ser = serializers.DraftCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = services.start_draft(
            actor=_user(request), type=ser.validated_data["type"], request=request
        )
        return Response(
            serializers.DraftSerializer(app, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=dict, responses={200: dict})
    @action(detail=True, methods=["put"], url_path=r"steps/(?P<step>[a-z_]+)")
    def save_step(self, request: Request, pk: str, step: str) -> Response:
        app, result = services.save_step(
            actor=_user(request),
            application=self.get_object(),
            step=step,
            data=dict(request.data) if hasattr(request.data, "items") else {},
            request=request,
        )
        fresh = self.get_queryset().get(pk=app.pk)
        body = serializers.DraftSerializer(fresh, context={"request": request}).data
        return Response(
            {
                "step": step,
                "data": serializers.clean_form_data(result.data, mask_mobile=False),
                "valid": result.valid,
                "errors": result.errors,
                "warnings": result.warnings,
                "flags": app.flags,
                "draft": body,
            }
        )

    @extend_schema(request=None, responses=serializers.ApplicationDetailSerializer)
    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: str) -> Response:
        app = services.submit_application(
            actor=_user(request), application=self.get_object(), request=request
        )
        fresh = selectors.application_queryset().get(pk=app.pk)
        return Response(
            serializers.ApplicationDetailSerializer(fresh, context={"request": request}).data
        )

    @extend_schema(request=serializers.WithdrawSerializer, responses=serializers.DraftSerializer)
    @action(detail=True, methods=["post"])
    def withdraw(self, request: Request, pk: str) -> Response:
        ser = serializers.WithdrawSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        app = services.withdraw_draft(
            actor=_user(request),
            application=self.get_object(),
            reason=ser.validated_data["reason"],
            request=request,
        )
        return Response(serializers.DraftSerializer(app, context={"request": request}).data)


class ApplicationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {"list": VIEW, "retrieve": VIEW, "timeline": VIEW}

    def get_serializer_class(self) -> Any:
        return (
            serializers.ApplicationListSerializer
            if self.action == "list"
            else serializers.ApplicationDetailSerializer
        )

    def get_queryset(self) -> QuerySet[Application]:
        user = _user(self.request)
        access = effective_access(user)
        held = [c for c in VIEW if access.has(c)] or [VIEW[0]]
        qs: QuerySet[Application] = selectors.application_queryset().none()
        for code in held:
            qs = qs | selectors.scope_applications(user, code)
        qs = qs.exclude(state=ApplicationState.DRAFT)  # drafts have their own endpoints
        if self.action == "list":
            p = self.request.query_params
            qs = selectors.application_search(
                qs,
                q=p.get("q", ""),
                state=p.get("state", ""),
                type=p.get("type", ""),
                zone=p.get("zone", ""),
                flags=p.get("flags", ""),
                date_from=p.get("date_from", ""),
                date_to=p.get("date_to", ""),
            )
        return qs.distinct()

    @extend_schema(responses=serializers.EventSerializer(many=True))
    @action(detail=True, methods=["get"], pagination_class=None)
    def timeline(self, request: Request, pk: str) -> Response:
        rows = self.get_object().events.select_related("actor")
        return Response(serializers.EventSerializer(rows, many=True).data)


# ------------------------------------------------------------------ wizard lookups


class _WizardView(APIView):
    permission_classes = [HasPermission]
    permission_map = {"get": CREATE}


class WizardZonesView(_WizardView):
    """Operating zones with colour, quota and how many open applications use it."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        used = dict(
            Application.objects.filter(state__in=OPEN_STATES, op_zone__isnull=False)
            .values("op_zone")
            .annotate(n=Count("id"))
            .values_list("op_zone", "n")
        )
        rows = OpZone.objects.filter(is_active=True).order_by("code")
        return Response(
            [
                {
                    "id": str(z.pk),
                    "code": z.code,
                    "area_code_bn": z.area_code_bn,
                    "area_code_en": z.area_code_en,
                    "name_bn": z.name_bn,
                    "name_en": z.name_en,
                    "colour_hex": z.colour_hex,
                    "colour_name_bn": z.colour_name_bn,
                    "colour_name_en": z.colour_name_en,
                    "quota": z.quota,
                    "used": used.get(z.pk, 0),
                    "is_sample": z.is_sample,
                }
                for z in rows
            ]
        )


class WizardGaragesView(_WizardView):
    """Garages an application can be linked to (not closed or suspended), with their pin."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = (
            Garage.objects.filter(is_active=True, status__in=["PENDING", "APPROVED"])
            .select_related("ward__op_zone")
            .order_by("garage_no")
        )
        return Response(
            [
                {
                    "id": str(g.pk),
                    "garage_no": g.garage_no,
                    "name_bn": g.name_bn,
                    "name_en": g.name_en,
                    "ward_number": g.ward.number,
                    "op_zone_code": g.ward.op_zone.code,
                    "colour_hex": g.ward.op_zone.colour_hex,
                    "lon": round(float(g.location.x), 6),
                    "lat": round(float(g.location.y), 6),
                    "has_charging": g.has_charging,
                    "is_sample": g.is_sample,
                }
                for g in rows
            ]
        )


class WizardModelsView(_WizardView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = ApprovedModel.objects.filter(status="APPROVED").select_related("manufacturer")
        return Response(
            [
                {
                    "id": str(m.pk),
                    "manufacturer": str(m.manufacturer_id),
                    "manufacturer_name_bn": m.manufacturer.name_bn,
                    "manufacturer_name_en": m.manufacturer.name_en,
                    "model_name": m.model_name,
                    "passenger_capacity": m.passenger_capacity,
                    "is_sample": m.is_sample,
                }
                for m in rows
            ]
        )


class WizardWardsView(_WizardView):
    """Ward outlines for the garage map (number and zone colour only)."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(geo_selectors.wards_geojson(Ward.objects.filter(is_active=True)))


class WizardVehiclesView(_WizardView):
    """Vehicles matching a chassis number, shown by their owner's name and masked NID only."""

    @extend_schema(parameters=[OpenApiParameter("chassis_no", str)], responses={200: dict})
    def get(self, request: Request) -> Response:
        term = fleet_services.normalise_serial(request.query_params.get("chassis_no", ""))
        if len(term) < 3:
            return Response([])
        out = []
        for vehicle in fleet_selectors.vehicle_queryset().filter(chassis_no__contains=term)[:10]:
            owner = fleet_selectors.current_owner(vehicle)
            out.append(
                {
                    "id": str(vehicle.pk),
                    "chassis_no": vehicle.chassis_no,
                    "motor_no": vehicle.motor_no,
                    "status": vehicle.status,
                    "capacity": vehicle.passenger_capacity,
                    "owner_name_bn": owner.person.name_bn if owner else "",
                    "owner_name_en": owner.person.name_en if owner else "",
                    "owner_nid_masked": pii.mask_nid(owner.person.nid_last4) if owner else "",
                }
            )
        return Response(out)
