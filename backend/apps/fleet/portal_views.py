"""Manufacturer portal API (W4.1, ``/api/v1/fleet/portal/…``).

Every endpoint works for the one manufacturer the signed-in user's organisation belongs to;
anybody else (DSCC staff, other organisations) gets 403, except the super admin, who acts as the
manufacturer named in the header ``X-Act-As-Manufacturer``. A chassis of another manufacturer is
simply not found.
"""

import base64
from typing import Any, cast

from django.db.models import Count, QuerySet
from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import mixins, status, viewsets
from rest_framework import serializers as s
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.models import User

from . import chassis_policy, chassis_selectors, manufacturers, sales, submissions
from . import chassis_serializers as cs
from .enums import SaleMethod
from .models import ApprovedModel, ChassisBatch, ChassisMaster, Manufacturer

PAGE = "page.manufacturer"
MANAGE = "manufacturer.chassis_manage"
SALES = "manufacturer.sales"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
MAX_UPLOAD = 5 * 1024 * 1024
MAX_ZIP_UPLOAD = 200 * 1024 * 1024


def _user(request: Request) -> User:
    return cast(User, request.user)


def maker_of(request: Request) -> Manufacturer:
    """The signed-in user's manufacturer; the super admin acts as the one named in the header
    ``X-Act-As-Manufacturer`` (ADR-W-025, audited)."""
    from apps.iam import selectors as iam_selectors
    from apps.iam import super_admin

    user = _user(request)
    if iam_selectors.is_super_admin(user):
        wanted = super_admin.requested(request, super_admin.HEADER_MANUFACTURER)
        if not wanted:
            raise BusinessRuleError.from_code("ACT_AS_MANUFACTURER_REQUIRED")
        found = (
            Manufacturer.objects.filter(pk=wanted, is_active=True).first()
            if _uuid(wanted)
            else None
        )
        if found is None:
            raise BusinessRuleError.from_code("ACT_AS_MANUFACTURER_REQUIRED")
        super_admin.audit_act_as(user, request, kind="manufacturer", target_id=found.pk)
        return found
    maker = submissions.maker_for_user(user)
    if maker is None:
        raise PermissionDenied()
    return maker


def _uuid(value: str) -> bool:
    from uuid import UUID

    try:
        UUID(value)
    except ValueError:
        return False
    return True


def _licence(maker: Manufacturer) -> dict[str, Any]:
    return {
        "id": str(maker.pk),
        "code": maker.code,
        "name_bn": maker.name_bn,
        "name_en": maker.name_en,
        "licence_no": maker.licence_no,
        "licence_valid_to": maker.licence_valid_to,
        "status": maker.status,
        "licence_valid": manufacturers.licence_valid(maker),
        "licence_days_left": (
            (maker.licence_valid_to - timezone.localdate()).days if maker.licence_valid_to else None
        ),
        "seats": manufacturers.allowed_seats(maker),
        # X16: the entry form stops asking for the part numbers and the plate photo when DSCC
        # waives them; this is the only thing of the policy a manufacturer's page can read
        "components_required": chassis_policy.active().components,
    }


class PortalModelSerializer(s.ModelSerializer[ApprovedModel]):
    seats = s.IntegerField(source="passenger_capacity", read_only=True)

    class Meta:
        model = ApprovedModel
        fields = ["id", "model_name", "seats", "status", "created_at"]
        read_only_fields = fields


class PortalChassisWriteSerializer(s.Serializer[None]):
    chassis_no = s.CharField(max_length=60)
    motor_no = s.CharField(max_length=60)
    model = s.CharField(max_length=100, required=False, allow_blank=True)
    manufacture_year = s.IntegerField(
        required=False, allow_null=True, min_value=1990, max_value=2100
    )
    colour = s.CharField(max_length=50, required=False, allow_blank=True)
    body_type = s.CharField(max_length=60, required=False, allow_blank=True)
    length_mm = s.IntegerField(required=False, allow_null=True, min_value=0)
    width_mm = s.IntegerField(required=False, allow_null=True, min_value=0)
    height_mm = s.IntegerField(required=False, allow_null=True, min_value=0)
    controller_no = s.CharField(max_length=60, required=False, allow_blank=True)
    speedometer_no = s.CharField(max_length=60, required=False, allow_blank=True)
    # required when the chassis is entered (X5.4); later pictures use the photos action
    plate_photo = s.UUIDField(required=False)
    speed_limiter_kmh = s.DecimalField(
        max_digits=5, decimal_places=1, required=False, allow_null=True
    )
    horn_db = s.DecimalField(max_digits=5, decimal_places=1, required=False, allow_null=True)
    speedometer_fitted = s.BooleanField(required=False, allow_null=True)
    remarks = s.CharField(required=False, allow_blank=True)
    battery = cs.BatteryWriteSerializer(required=False, allow_null=True)


class PortalChassisSerializer(cs.ChassisSerializer):
    """The chassis as the manufacturer sees it: also what is still missing before it can be
    submitted."""

    missing = s.SerializerMethodField()

    class Meta(cs.ChassisSerializer.Meta):
        fields = [*cs.ChassisSerializer.Meta.fields, "missing"]
        read_only_fields = fields

    @extend_schema_field(s.ListField(child=s.CharField()))
    def get_missing(self, obj: ChassisMaster) -> list[str]:
        if obj.approval_status not in submissions.EDITABLE:
            return []
        return submissions.missing_for_submit(obj)


class PortalSaleSerializer(s.Serializer[None]):
    method = s.ChoiceField(choices=SaleMethod.choices)
    dealer_name = s.CharField(max_length=150)
    sold_on = s.DateField()
    invoice_no = s.CharField(max_length=60)
    buyer_nid = s.CharField(max_length=40, required=False, allow_blank=True)


class PortalSaleResultSerializer(s.Serializer[None]):
    chassis = cs.ChassisSerializer()
    # shown this once; empty for a sale by NID
    sale_code = s.CharField(allow_blank=True)
    file_name = s.CharField()
    invoice_pdf = s.CharField(help_text="The invoice PDF, base64")


class PortalSubmitSerializer(s.Serializer[None]):
    chassis = s.ListField(child=s.UUIDField(), required=False, allow_empty=False)
    batch = s.UUIDField(required=False)


class PortalImportSerializer(s.Serializer[None]):
    file = s.FileField()
    images = s.FileField(required=False)
    dry_run = s.BooleanField(default=True)


class PortalBatchSerializer(s.ModelSerializer[ChassisBatch]):
    counts = s.SerializerMethodField()

    class Meta:
        model = ChassisBatch
        fields = [
            "id",
            "batch_no",
            "source_file_name",
            "status",
            "submitted_at",
            "created_at",
            "counts",
        ]
        read_only_fields = fields

    def get_counts(self, obj: ChassisBatch) -> dict[str, int]:
        rows = obj.chassis.values("approval_status").annotate(n=Count("id"))
        return {r["approval_status"]: r["n"] for r in rows}


class PortalViewSet(viewsets.GenericViewSet):
    """``GET portal/me/`` — the manufacturer, its licence and the seats it may build."""

    permission_classes = [HasPermission]
    permission_map = {"me": PAGE, "template": PAGE}
    queryset = Manufacturer.objects.none()
    pagination_class = None

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"])
    def me(self, request: Request) -> Response:
        return Response(_licence(maker_of(request)))

    @extend_schema(responses={(200, XLSX): bytes})
    @action(detail=False, methods=["get"])
    def template(self, request: Request) -> HttpResponse:
        resp = HttpResponse(submissions.template_xlsx(maker_of(request)), content_type=XLSX)
        resp["Content-Disposition"] = 'attachment; filename="chassis_list_template.xlsx"'
        return resp


class PortalModelViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """The company's models (read only). A new one comes from a model-approval application
    (``/manufacturing/portal/applications/``, X5.3)."""

    permission_classes = [HasPermission]
    permission_map = {"list": PAGE}
    serializer_class = PortalModelSerializer
    queryset = ApprovedModel.objects.none()
    pagination_class = None

    def get_queryset(self) -> QuerySet[ApprovedModel]:
        return ApprovedModel.objects.filter(manufacturer=maker_of(self.request)).order_by(
            "model_name"
        )


class PortalChassisViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    permission_map = {
        "list": PAGE,
        "retrieve": PAGE,
        "create": MANAGE,
        "partial_update": MANAGE,
        "destroy": MANAGE,
        "add_photo": MANAGE,
        "submit": MANAGE,
        "sale": SALES,
        "sale_code": SALES,
        "sale_invoice": SALES,
    }
    serializer_class = PortalChassisSerializer
    queryset = ChassisMaster.objects.none()

    def get_queryset(self) -> QuerySet[ChassisMaster]:
        qs = chassis_selectors.chassis_queryset().filter(manufacturer=maker_of(self.request))
        if self.action == "list":
            p = self.request.query_params
            if p.get("approval_status"):
                qs = qs.filter(approval_status=p["approval_status"])
            if p.get("batch"):
                qs = qs.filter(batch__pk=p["batch"])
            if p.get("q"):
                qs = chassis_selectors.chassis_search(qs, q=p["q"])
        return qs

    def _row(self, pk: Any) -> dict[str, Any]:
        obj = chassis_selectors.chassis_queryset().get(pk=pk)
        return dict(PortalChassisSerializer(obj).data)

    @extend_schema(
        parameters=[
            OpenApiParameter("approval_status", str, required=False),
            OpenApiParameter("batch", str, required=False),
            OpenApiParameter("q", str, required=False),
        ]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return super().list(request, *args, **kwargs)

    @extend_schema(request=PortalChassisWriteSerializer, responses={201: cs.ChassisSerializer})
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = PortalChassisWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        obj = submissions.add_chassis(
            actor=_user(request),
            maker=maker_of(request),
            chassis_no=data.pop("chassis_no"),
            motor_no=data.pop("motor_no"),
            battery=data.pop("battery", None),
            request=request,
            **data,
        )
        return Response(self._row(obj.pk), status=status.HTTP_201_CREATED)

    @extend_schema(request=PortalChassisWriteSerializer, responses=cs.ChassisSerializer)
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = PortalChassisWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        battery = data.pop("battery", None) if "battery" in data else None
        data.pop("plate_photo", None)
        obj = submissions.update_chassis(
            actor=_user(request),
            maker=maker_of(request),
            chassis=self.get_object(),
            battery=battery,
            request=request,
            **data,
        )
        return Response(self._row(obj.pk))

    update = partial_update

    @extend_schema(responses={204: None})
    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        submissions.delete_draft(actor=_user(request), chassis=self.get_object(), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=cs.ChassisPhotoWriteSerializer, responses={201: cs.ChassisSerializer})
    @action(detail=True, methods=["post"], url_path="photos")
    def add_photo(self, request: Request, pk: str) -> Response:
        ser = cs.ChassisPhotoWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        submissions.set_photo(
            actor=_user(request),
            chassis=self.get_object(),
            view=ser.validated_data["view"],
            file_id=ser.validated_data["file"],
            request=request,
        )
        return Response(self._row(pk), status=status.HTTP_201_CREATED)

    def _sold(self, pk: Any, sale: Any, code: str, document: bytes) -> Response:
        body = {
            "chassis": self._row(pk),
            "sale_code": code,
            "file_name": f"invoice-{sale.invoice_no}.pdf",
            "invoice_pdf": base64.b64encode(document).decode("ascii"),
        }
        # the code is in this answer only: no cache may keep it
        return Response(body, headers={"Cache-Control": "no-store"})

    @extend_schema(request=PortalSaleSerializer, responses=PortalSaleResultSerializer)
    @action(detail=True, methods=["post"])
    def sale(self, request: Request, pk: str) -> Response:
        """Record the sale; the answer carries the sale code and the invoice PDF once."""
        chassis = self.get_object()  # another maker's record is 404 before anything else
        ser = PortalSaleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        sale, code, document = sales.record_sale(
            actor=_user(request),
            maker=maker_of(request),
            chassis=chassis,
            request=request,
            **ser.validated_data,
        )
        return self._sold(pk, sale, code, document)

    @extend_schema(request=None, responses=PortalSaleResultSerializer)
    @action(detail=True, methods=["post"], url_path="sale-code")
    def sale_code(self, request: Request, pk: str) -> Response:
        """A new sale code; the old one stops working."""
        sale, code, document = sales.regenerate_code(
            actor=_user(request),
            maker=maker_of(request),
            chassis=self.get_object(),
            request=request,
        )
        return self._sold(pk, sale, code, document)

    @extend_schema(responses={(200, "application/pdf"): bytes})
    @action(detail=True, methods=["get"], url_path="sale-invoice")
    def sale_invoice(self, request: Request, pk: str) -> HttpResponse:
        """The current invoice again, without the code."""
        sale, document = sales.reprint(maker=maker_of(request), chassis=self.get_object())
        response = HttpResponse(document, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="invoice-{sale.pk}.pdf"'
        return response

    @extend_schema(request=PortalSubmitSerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def submit(self, request: Request) -> Response:
        """Submit the chosen draft chassis (``chassis``) or every draft of a ``batch``."""
        ser = PortalSubmitSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        chassis_ids = ser.validated_data.get("chassis")
        batch_id = ser.validated_data.get("batch")
        if not chassis_ids and not batch_id:
            raise BusinessRuleError.from_code("SUBMIT_NOTHING")
        done = submissions.submit(
            actor=_user(request),
            maker=maker_of(request),
            chassis_ids=[str(i) for i in chassis_ids] if chassis_ids else None,
            batch_id=batch_id,
            request=request,
        )
        return Response({"submitted": len(done)})


class PortalBatchViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {"list": PAGE, "retrieve": PAGE, "import_file": MANAGE}
    serializer_class = PortalBatchSerializer
    queryset = ChassisBatch.objects.none()

    def get_queryset(self) -> QuerySet[ChassisBatch]:
        return ChassisBatch.objects.filter(manufacturer=maker_of(self.request))

    @extend_schema(request={"multipart/form-data": PortalImportSerializer}, responses={200: dict})
    @action(
        detail=False,
        methods=["post"],
        url_path="import",
        parser_classes=[MultiPartParser, FormParser],
    )
    def import_file(self, request: Request) -> Response:
        """Check (``dry_run`` true, the default) or apply a list and its pictures ZIP."""
        ser = PortalImportSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        upload = ser.validated_data["file"]
        images = ser.validated_data.get("images")
        if upload.size > MAX_UPLOAD or (images is not None and images.size > MAX_ZIP_UPLOAD):
            raise BusinessRuleError.from_code("CHASSIS_FILE_INVALID")
        report = submissions.import_file(
            actor=_user(request),
            maker=maker_of(request),
            file_name=upload.name or "chassis.xlsx",
            content=upload.read(),
            images_content=images.read() if images is not None else None,
            dry_run=ser.validated_data["dry_run"],
            request=request,
        )
        return Response(report.as_dict())
