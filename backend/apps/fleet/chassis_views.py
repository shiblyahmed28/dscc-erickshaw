"""Chassis master API (docs/API.md `fleet/chassis`, R3.1): list/search, CRUD, block/unblock,
photos, Excel template, import (dry run / apply) and batch rollback."""

from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet
from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission, user_has_permission
from apps.iam.enums import OrganisationKind
from apps.iam.models import User, organisation_kind_of

from . import chassis_import, chassis_selectors, chassis_services, protection
from . import chassis_serializers as cs
from .enums import ChassisApproval
from .models import ChassisImportBatch, ChassisMaster

VIEW = "chassis.view"
MANAGE = "chassis.manage"
IMPORT = "chassis.import"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_UPLOAD = 5 * 1024 * 1024


def _user(request: Request) -> User:
    return cast(User, request.user)


class ChassisViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": VIEW,
        "retrieve": VIEW,
        "template": VIEW,
        "fields_setting": VIEW,
        "create": MANAGE,
        "partial_update": MANAGE,
        "destroy": MANAGE,
        "block": MANAGE,
        "unblock": MANAGE,
        "unfreeze": "chassis.unfreeze",
        "add_photo": MANAGE,
        "import_file": IMPORT,
        "batches": IMPORT,
        "rollback": IMPORT,
    }
    serializer_class = cs.ChassisSerializer
    queryset = ChassisMaster.objects.all()

    def get_queryset(self) -> QuerySet[ChassisMaster]:
        qs = chassis_selectors.chassis_queryset().exclude(
            approval_status=ChassisApproval.DRAFT  # a manufacturer's drafts stay private (W4.1)
        )
        user = self.request.user
        if organisation_kind_of(user) == OrganisationKind.MANUFACTURER:
            # a manufacturer's user never reads other makers' records, whatever role they hold
            qs = qs.filter(
                manufacturer__organisation_id=getattr(user, "organisation_id", None) or ""
            )
        if self.action == "list":
            p = self.request.query_params
            qs = chassis_selectors.chassis_search(
                qs,
                q=p.get("q", ""),
                manufacturer=p.get("manufacturer", ""),
                status=p.get("status", ""),
                year=p.get("year", ""),
            )
        return qs

    def _fresh(self, pk: Any) -> dict[str, Any]:
        return dict(cs.ChassisSerializer(chassis_selectors.chassis_queryset().get(pk=pk)).data)

    @extend_schema(
        parameters=[
            OpenApiParameter("q", str, required=False, description="chassis, motor, model, maker"),
            OpenApiParameter("manufacturer", str, required=False),
            OpenApiParameter("status", str, required=False),
            OpenApiParameter("year", int, required=False),
        ]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)

    @extend_schema(request=cs.ChassisWriteSerializer, responses={201: cs.ChassisSerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = cs.ChassisWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        sale = {k: data.pop(k) for k in ("sale_code", "buyer_nid") if k in data}
        with (
            transaction.atomic()
        ):  # X2 audit: a refused sale code must not leave the chassis behind
            obj = chassis_services.create_chassis(
                actor=_user(request),
                manufacturer_id=data.pop("manufacturer"),
                chassis_no=data.pop("chassis_no"),
                motor_no=data.pop("motor_no"),
                battery=data.pop("battery", None),
                request=request,
                **data,
            )
            if sale:
                chassis_services.set_sale(
                    actor=_user(request), chassis=obj, request=request, **sale
                )
        return Response(self._fresh(obj.pk), status=status.HTTP_201_CREATED)

    @extend_schema(request=cs.ChassisWriteSerializer, responses=cs.ChassisSerializer)
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = cs.ChassisWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        if "manufacturer" in data:
            data["manufacturer_id"] = data.pop("manufacturer")
        battery = data.pop("battery", None) if "battery" in data else None
        sale = {k: data.pop(k) for k in ("sale_code", "buyer_nid") if k in data}
        with transaction.atomic():
            obj = chassis_services.update_chassis(
                actor=_user(request),
                chassis=self.get_object(),
                battery=battery,
                request=request,
                **data,
            )
            if sale:
                chassis_services.set_sale(
                    actor=_user(request), chassis=obj, request=request, **sale
                )
        return Response(self._fresh(obj.pk))

    update = partial_update

    @extend_schema(responses={204: None})
    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        chassis_services.delete_chassis(
            actor=_user(request), chassis=self.get_object(), request=request
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=cs.ChassisBlockSerializer, responses=cs.ChassisSerializer)
    @action(detail=True, methods=["post"])
    def block(self, request: Request, pk: str) -> Response:
        ser = cs.ChassisBlockSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = chassis_services.block_chassis(
            actor=_user(request),
            chassis=self.get_object(),
            reason=ser.validated_data["reason"],
            request=request,
        )
        return Response(self._fresh(obj.pk))

    @extend_schema(request=None, responses=cs.ChassisSerializer)
    @action(detail=True, methods=["post"])
    def unblock(self, request: Request, pk: str) -> Response:
        obj = chassis_services.unblock_chassis(
            actor=_user(request), chassis=self.get_object(), request=request
        )
        return Response(self._fresh(obj.pk))

    @extend_schema(request=cs.ChassisUnfreezeSerializer, responses=cs.ChassisSerializer)
    @action(detail=True, methods=["post"])
    def unfreeze(self, request: Request, pk: str) -> Response:
        """X5.4: lift the freeze, with a reason. Never a manufacturer's own people."""
        if organisation_kind_of(request.user) == OrganisationKind.MANUFACTURER:
            raise PermissionDenied()
        ser = cs.ChassisUnfreezeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        obj = protection.unfreeze(
            actor=_user(request),
            chassis=self.get_object(),
            reason=ser.validated_data["reason"],
            request=request,
        )
        return Response(self._fresh(obj.pk))

    @extend_schema(request=cs.ChassisPhotoWriteSerializer, responses={201: cs.ChassisSerializer})
    @action(detail=True, methods=["post"], url_path="photos")
    def add_photo(self, request: Request, pk: str) -> Response:
        ser = cs.ChassisPhotoWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        chassis_services.set_chassis_photo(
            actor=_user(request),
            chassis=self.get_object(),
            view=ser.validated_data["view"],
            file_id=ser.validated_data["file"],
            request=request,
        )
        return Response(self._fresh(pk), status=status.HTTP_201_CREATED)

    @extend_schema(methods=["GET"], responses={200: cs.ChassisSettingSerializer})
    @extend_schema(
        methods=["PATCH"],
        request=cs.ChassisSettingSerializer,
        responses={200: cs.ChassisSettingSerializer},
    )
    @action(detail=False, methods=["get", "patch"], url_path="settings", pagination_class=None)
    def fields_setting(self, request: Request) -> Response:
        """``CHASSIS_FIELDS_EDITABLE``: may a vehicle filled from the master be edited?"""
        if request.method == "PATCH":
            if not user_has_permission(request.user, MANAGE):
                raise PermissionDenied()
            ser = cs.ChassisSettingSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            chassis_services.set_fields_editable(
                actor=_user(request),
                enabled=ser.validated_data["fields_editable"],
                request=request,
            )
        return Response({"fields_editable": chassis_services.fields_editable()})

    @extend_schema(responses={(200, XLSX): bytes})
    @action(detail=False, methods=["get"], pagination_class=None)
    def template(self, request: Request) -> HttpResponse:
        resp = HttpResponse(chassis_import.template_xlsx(), content_type=XLSX)
        resp["Content-Disposition"] = 'attachment; filename="chassis_template.xlsx"'
        return resp

    @extend_schema(
        request={"multipart/form-data": cs.ChassisImportSerializer}, responses={200: dict}
    )
    @action(
        detail=False,
        methods=["post"],
        url_path="import",
        parser_classes=[MultiPartParser, FormParser],
    )
    def import_file(self, request: Request) -> Response:
        """Dry run (default) or apply an Excel/CSV file as one batch."""
        ser = cs.ChassisImportSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        upload = ser.validated_data["file"]
        if upload.size > MAX_UPLOAD:
            raise BusinessRuleError.from_code("CHASSIS_FILE_INVALID")
        report = chassis_import.import_chassis(
            actor=_user(request),
            file_name=upload.name,
            content=upload.read(),
            dry_run=ser.validated_data["dry_run"],
            create_missing=ser.validated_data["create_missing"],
            request=request,
        )
        return Response(report.as_dict())

    @extend_schema(responses=cs.ChassisBatchSerializer(many=True))
    @action(detail=False, methods=["get"], pagination_class=None)
    def batches(self, request: Request) -> Response:
        rows = ChassisImportBatch.objects.all()[:50]
        return Response(cs.ChassisBatchSerializer(rows, many=True).data)

    @extend_schema(request=None, responses=cs.ChassisBatchSerializer)
    @action(detail=False, methods=["post"], url_path=r"batches/(?P<batch_id>[^/.]+)/rollback")
    def rollback(self, request: Request, batch_id: str) -> Response:
        batch = chassis_import.rollback_batch(
            actor=_user(request), batch_id=batch_id, request=request
        )
        return Response(cs.ChassisBatchSerializer(batch).data)
