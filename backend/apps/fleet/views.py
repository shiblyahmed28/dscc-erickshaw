"""Fleet API (docs/API.md `fleet`): manufacturers, models, vehicles, photos, garage links, drivers.

Vehicles: read ``page.vehicles``, write ``vehicle.manage`` (zone / ward / creator scoping in
``selectors.scope_vehicles``). Manufacturers and models: read ``page.settings``, write
``settings.fleet_masters_manage``.
"""

from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core import pii
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.permissions import HasPermission, permission_codes_for
from apps.geo.models import Garage
from apps.iam.models import User
from apps.iam.scoping import scope_queryset
from apps.iam.selectors import effective_access, has_permission

from . import (
    bluebook_events,
    chassis_selectors,
    chassis_serializers,
    chassis_services,
    manufacturers,
    selectors,
    serializers,
    services,
)
from .enums import AcquiredBy
from .models import ApprovedModel, DriverAssignment, Manufacturer, Vehicle

READ_VEHICLES = "page.vehicles"
WRITE_VEHICLES = "vehicle.manage"
READ_MASTERS = "page.settings"
# the forms that pick a company and its model: a chassis, a chip allocation (X18 B-111)
PICK_MASTERS = (READ_MASTERS, "chassis.manage", "tags.allocate")
WRITE_MASTERS = "settings.fleet_masters_manage"


def _user(request: Request) -> User:
    return cast(User, request.user)


class ManufacturerViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": PICK_MASTERS,
        "create": WRITE_MASTERS,
        "partial_update": WRITE_MASTERS,
    }
    queryset = (
        Manufacturer.objects.order_by("name_en")
        .select_related("organisation")
        .prefetch_related("capacities")
    )
    serializer_class = serializers.ManufacturerSerializer
    pagination_class = None

    @extend_schema(
        request=serializers.ManufacturerWriteSerializer,
        responses={201: serializers.ManufacturerSerializer},
    )
    def create(self, request: Request) -> Response:
        ser = serializers.ManufacturerWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = {k: v for k, v in ser.validated_data.items() if k not in ("status", "is_active")}
        seats = data.pop("seats", (2, 4))
        create_admin = data.pop("create_admin", False)
        obj = services.create_manufacturer(
            actor=_user(request), request=request, seats=seats, create_admin=create_admin, **data
        )
        return Response(
            serializers.ManufacturerSerializer(obj).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        request=serializers.ManufacturerWriteSerializer,
        responses=serializers.ManufacturerSerializer,
    )
    def partial_update(self, request: Request, pk: str) -> Response:
        ser = serializers.ManufacturerWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        seats = data.pop("seats", None)
        data.pop("create_admin", None)  # only when a manufacturer is created
        current = self.get_object()
        with transaction.atomic():  # the seats and the rest change together or not at all
            if seats is not None:
                manufacturers.set_capacities(
                    actor=_user(request), manufacturer=current, seats=seats, request=request
                )
            obj = services.update_manufacturer(
                actor=_user(request), manufacturer=current, request=request, **data
            )
        obj = self.get_queryset().get(pk=obj.pk)
        return Response(serializers.ManufacturerSerializer(obj).data)

    update = partial_update


class ModelViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": (*PICK_MASTERS, READ_VEHICLES),
        "create": WRITE_MASTERS,
        "withdraw": WRITE_MASTERS,
    }
    queryset = ApprovedModel.objects.select_related("manufacturer")
    serializer_class = serializers.ApprovedModelSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[ApprovedModel]:
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("manufacturer"):
            qs = qs.filter(manufacturer_id=params["manufacturer"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        return qs

    @extend_schema(
        request=serializers.ModelWriteSerializer,
        responses={201: serializers.ApprovedModelSerializer},
    )
    def create(self, request: Request) -> Response:
        ser = serializers.ModelWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        obj = services.create_model(
            actor=_user(request),
            manufacturer_id=data.pop("manufacturer"),
            passenger_capacity=int(data.pop("passenger_capacity")),
            request=request,
            **data,
        )
        return Response(
            serializers.ApprovedModelSerializer(obj).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        request=serializers.ReasonSerializer, responses=serializers.ApprovedModelSerializer
    )
    @action(detail=True, methods=["post"])
    def withdraw(self, request: Request, pk: str) -> Response:
        ser = serializers.ReasonSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = services.withdraw_model(
            actor=_user(request),
            model=self.get_object(),
            reason=ser.validated_data["reason"],
            request=request,
        )
        return Response(serializers.ApprovedModelSerializer(obj).data)


class VehicleViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": READ_VEHICLES,
        "retrieve": READ_VEHICLES,
        "create": WRITE_VEHICLES,
        "partial_update": WRITE_VEHICLES,
        "check_duplicates": (READ_VEHICLES, WRITE_VEHICLES),
        "photos": READ_VEHICLES,
        "batteries": READ_VEHICLES,
        "replace_battery": WRITE_VEHICLES,
        "add_photo": WRITE_VEHICLES,
        "assign_driver": WRITE_VEHICLES,
        "end_assignment": WRITE_VEHICLES,
        "assign_garage": WRITE_VEHICLES,
    }

    def get_serializer_class(self) -> Any:
        return (
            serializers.VehicleListSerializer
            if self.action == "list"
            else serializers.VehicleDetailSerializer
        )

    def get_queryset(self) -> QuerySet[Vehicle]:
        user = _user(self.request)
        access = effective_access(user)
        codes = permission_codes_for(self, self.request)
        held = [c for c in codes if access.has(c)] or list(codes[:1])
        qs: QuerySet[Vehicle] = selectors.vehicle_queryset().none()
        for code in held:  # several codes may grant the view: the user sees the union
            qs = qs | selectors.scope_vehicles(user, permission=code)
        if self.action == "list":
            params = self.request.query_params
            qs = selectors.vehicle_search(
                qs,
                q=params.get("q", ""),
                status=params.get("status", ""),
                capacity=params.get("capacity", ""),
                zone=params.get("zone", ""),
            )
        return qs

    def _fresh(self, request: Request, vehicle: Vehicle) -> Response:
        fresh = selectors.vehicle_queryset().get(pk=vehicle.pk)
        return Response(
            serializers.VehicleDetailSerializer(fresh, context={"request": request}).data
        )

    @extend_schema(
        request=serializers.VehicleCreateSerializer,
        responses={201: serializers.VehicleDetailSerializer},
    )
    def create(self, request: Request) -> Response:
        ser = serializers.VehicleCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        master_id = data.pop("chassis_master", None)
        if data.get("acquired_by", AcquiredBy.NEW) == AcquiredBy.NEW:
            # X2 audit (decision "option a"): a new vehicle takes everything from a picked chassis
            if master_id is None:
                raise BusinessRuleError.from_code("CHASSIS_MASTER_REQUIRED")
            master = chassis_selectors.chassis_queryset().filter(pk=master_id).first()
            if master is None:
                raise BusinessRuleError.from_code("CHASSIS_NOT_FOUND")
            vehicle = chassis_services.create_vehicle_from_master(
                actor=_user(request),
                owner_person_id=data["owner_person"],
                chassis=master,
                op_zone_id=data.get("op_zone"),
                request=request,
                controller_no=data.get("controller_no", ""),
                insurance_policy_no=data.get("insurance_policy_no", ""),
            )
            response = self._fresh(request, vehicle)
            response.status_code = status.HTTP_201_CREATED
            return response
        capacity = data.pop("passenger_capacity", None)
        vehicle = services.create_vehicle(
            actor=_user(request),
            owner_person_id=data.pop("owner_person"),
            model_id=data.pop("model", None),
            op_zone_id=data.pop("op_zone", None),
            passenger_capacity=int(capacity) if capacity else None,
            request=request,
            **data,
        )
        response = self._fresh(request, vehicle)
        response.status_code = status.HTTP_201_CREATED
        return response

    @extend_schema(
        request=serializers.VehicleUpdateSerializer, responses=serializers.VehicleDetailSerializer
    )
    def partial_update(self, request: Request, pk: str) -> Response:
        ser = serializers.VehicleUpdateSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        extra: dict[str, Any] = {}
        if "model" in data:
            extra["model_id"] = data.pop("model")
        if "op_zone" in data:
            extra["op_zone_id"] = data.pop("op_zone")
        if "passenger_capacity" in data:
            data["passenger_capacity"] = int(data["passenger_capacity"])
        vehicle = services.update_vehicle(
            actor=_user(request), vehicle=self.get_object(), request=request, **extra, **data
        )
        return self._fresh(request, vehicle)

    @extend_schema(
        parameters=[
            OpenApiParameter("chassis_no", str),
            OpenApiParameter("motor_no", str),
            OpenApiParameter("exclude", str),
        ],
        responses={200: dict},
    )
    @action(detail=False, methods=["get"], url_path="check-duplicates", pagination_class=None)
    def check_duplicates(self, request: Request) -> Response:
        """Live form check: vehicles already using this chassis or motor number (any status).
        The owner is shown by name and NID."""
        params = request.query_params
        show_nid = has_permission(request.user, "page.owners") or has_permission(
            request.user, "page.drivers"
        )
        out = []
        for field, vehicle in services.find_duplicates(
            chassis_no=params.get("chassis_no", ""),
            motor_no=params.get("motor_no", ""),
            exclude=params.get("exclude") or None,
        ):
            owner = selectors.current_owner(vehicle)
            out.append(
                {
                    "field": field,
                    "vehicle_id": str(vehicle.pk),
                    "status": vehicle.status,
                    "owner_name_bn": owner.person.name_bn if owner else "",
                    "owner_name_en": owner.person.name_en if owner else "",
                    "owner_nid": pii.plain_nid(owner.person) if owner and show_nid else "",
                }
            )
        return Response({"duplicates": out})

    @extend_schema(responses=chassis_serializers.VehicleBatterySerializer(many=True))
    @action(detail=True, methods=["get"], pagination_class=None)
    def batteries(self, request: Request, pk: str) -> Response:
        """The battery history of a vehicle, newest first; the open row is the current set."""
        vehicle = self.get_object()
        rows = chassis_selectors.battery_history(vehicle.pk)
        return Response(chassis_serializers.VehicleBatterySerializer(rows, many=True).data)

    @extend_schema(
        request=chassis_serializers.ReplaceBatterySerializer,
        responses={201: chassis_serializers.VehicleBatterySerializer},
    )
    @action(detail=True, methods=["post"], url_path="replace-battery")
    def replace_battery(self, request: Request, pk: str) -> Response:
        ser = chassis_serializers.ReplaceBatterySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        row = chassis_services.replace_battery(
            actor=_user(request),
            vehicle=self.get_object(),
            reason=data.pop("reason"),
            on=data.pop("installed_on", None),
            battery=data,
            request=request,
        )
        return Response(
            chassis_serializers.VehicleBatterySerializer(row).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(responses=serializers.PhotoSerializer(many=True))
    @action(detail=True, methods=["get"], url_path="photos", pagination_class=None)
    def photos(self, request: Request, pk: str) -> Response:
        rows = self.get_object().photos.all()
        return Response(serializers.PhotoSerializer(rows, many=True).data)

    @extend_schema(
        request=serializers.PhotoWriteSerializer, responses={201: serializers.PhotoSerializer}
    )
    @photos.mapping.post
    def add_photo(self, request: Request, pk: str) -> Response:
        ser = serializers.PhotoWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        photo = services.set_vehicle_photo(
            actor=_user(request),
            vehicle=self.get_object(),
            view=ser.validated_data["view"],
            file_id=ser.validated_data["file_id"],
            request=request,
        )
        return Response(serializers.PhotoSerializer(photo).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=serializers.AssignDriverSerializer, responses=serializers.VehicleDetailSerializer
    )
    @action(detail=True, methods=["post"], url_path="assign-driver")
    def assign_driver(self, request: Request, pk: str) -> Response:
        ser = serializers.AssignDriverSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        vehicle = self.get_object()
        services.assign_driver(
            actor=_user(request),
            vehicle=vehicle,
            driver_person_id=ser.validated_data["driver_person"],
            shift=ser.validated_data["shift"],
            start=ser.validated_data.get("start"),
            request=request,
        )
        bluebook_events.queue_current_use(vehicle.pk)  # ADR-X94
        return self._fresh(request, vehicle)

    @extend_schema(
        request=serializers.EndAssignmentSerializer, responses=serializers.VehicleDetailSerializer
    )
    @action(detail=True, methods=["post"], url_path="end-assignment")
    def end_assignment(self, request: Request, pk: str) -> Response:
        ser = serializers.EndAssignmentSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        vehicle = self.get_object()
        assignment = DriverAssignment.objects.filter(
            pk=ser.validated_data["assignment"], vehicle=vehicle
        ).first()
        if assignment is None:
            bn, en = message_pair("ASSIGNMENT_NOT_FOUND")
            raise BusinessRuleError("ASSIGNMENT_NOT_FOUND", bn, en, status=404)
        services.end_assignment(
            actor=_user(request),
            assignment=assignment,
            reason=ser.validated_data["reason"],
            request=request,
        )
        bluebook_events.queue_current_use(vehicle.pk)  # ADR-X94
        return self._fresh(request, vehicle)

    @extend_schema(
        request=serializers.AssignGarageSerializer, responses=serializers.VehicleDetailSerializer
    )
    @action(detail=True, methods=["post"], url_path="assign-garage")
    def assign_garage(self, request: Request, pk: str) -> Response:
        ser = serializers.AssignGarageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        vehicle = self.get_object()
        garage_id = ser.validated_data["garage"]
        reachable = scope_queryset(
            Garage.objects.all(),
            _user(request),
            WRITE_VEHICLES,
            scope_paths={"OP_ZONE": "ward__op_zone_id", "WARD": "ward_id"},
        )
        if Garage.objects.filter(pk=garage_id).exists() and not reachable.filter(pk=garage_id):
            raise BusinessRuleError.from_code("GARAGE_NOT_FOUND")  # another zone's garage
        services.assign_garage(
            actor=_user(request),
            vehicle=vehicle,
            garage_id=ser.validated_data["garage"],
            primary=ser.validated_data["primary"],
            require_approved=True,  # the vehicle page: only an approved garage (audit X1)
            request=request,
        )
        bluebook_events.queue_current_use(vehicle.pk)  # ADR-X94
        return self._fresh(request, vehicle)
