"""DSCC's review of submitted chassis (W4.2, ``/api/v1/fleet/chassis-review/…``).

``stage=verify`` lists what waits for a verification officer (SUBMITTED), ``stage=approve`` what
waits for the CRO (VERIFIED). Seeing a stage needs its permission; acting needs the same one.
"""

from typing import Any, cast

from django.db.models import Count, QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, viewsets
from rest_framework import serializers as s
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.permissions import HasPermission, user_has_permission
from apps.iam.models import User

from . import chassis_approval
from . import chassis_serializers as cs
from .enums import ChassisApproval
from .models import ChassisMaster

PAGE = "page.chassis_review"
VERIFY = "chassis.verify"
APPROVE = "chassis.approve"
STAGES = {
    "verify": (ChassisApproval.SUBMITTED, VERIFY),
    "approve": (ChassisApproval.VERIFIED, APPROVE),
}
MAX_ROWS = 300


def _user(request: Request) -> User:
    return cast(User, request.user)


def _stage(request: Request) -> tuple[str, str]:
    """(approval status waiting at the requested stage, permission needed for it)."""
    name = request.query_params.get("stage", "verify")
    if name not in STAGES:
        name = "verify"
    waiting, perm = STAGES[name]
    if not user_has_permission(_user(request), perm):
        raise PermissionDenied()
    return waiting, perm


class VerifySerializer(s.Serializer[None]):
    decision = s.ChoiceField(choices=[c.value for c in chassis_approval.VERIFY_DECISIONS])
    chassis = s.ListField(child=s.UUIDField(), required=False, allow_empty=False)
    batch = s.UUIDField(required=False)
    note = s.CharField(max_length=500, required=False, allow_blank=True, default="")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("chassis") and not attrs.get("batch"):
            raise s.ValidationError("chassis or batch is required")
        return attrs


class DecideSerializer(s.Serializer[None]):
    approve = s.BooleanField()
    chassis = s.ListField(child=s.UUIDField(), required=False, allow_empty=False)
    batch = s.UUIDField(required=False)
    note = s.CharField(max_length=500, required=False, allow_blank=True, default="")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs.get("chassis") and not attrs.get("batch"):
            raise s.ValidationError("chassis or batch is required")
        return attrs


class ChassisReviewViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [HasPermission]
    permission_map = {"list": PAGE, "batches": PAGE, "verify": VERIFY, "decide": APPROVE}
    serializer_class = cs.ChassisSerializer
    pagination_class = None

    def get_queryset(self) -> QuerySet[ChassisMaster]:
        if getattr(self, "swagger_fake_view", False):
            return ChassisMaster.objects.none()
        waiting, _ = _stage(self.request)
        rows = ChassisMaster.objects.filter(approval_status=waiting).select_related(
            "manufacturer", "battery"
        )
        batch = self.request.query_params.get("batch")
        if batch:
            rows = rows.filter(batch__pk=batch)
        return rows.prefetch_related("photos").order_by("manufacturer__name_en", "chassis_no")

    @extend_schema(
        parameters=[
            OpenApiParameter("stage", str, enum=["verify", "approve"]),
            OpenApiParameter("batch", str),
        ]
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        rows = self.get_queryset()[:MAX_ROWS]
        return Response({"results": cs.ChassisSerializer(rows, many=True).data})

    @extend_schema(
        parameters=[OpenApiParameter("stage", str, enum=["verify", "approve"])],
        responses={200: dict},
    )
    @action(detail=False, methods=["get"])
    def batches(self, request: Request) -> Response:
        waiting, _ = _stage(request)
        rows = (
            ChassisMaster.objects.filter(approval_status=waiting)
            .values(
                "batch_id",
                "batch__batch_no",
                "batch__submitted_at",
                "manufacturer__code",
                "manufacturer__name_bn",
                "manufacturer__name_en",
            )
            .annotate(waiting=Count("id"))
            .order_by("batch__submitted_at", "batch__batch_no")
        )
        return Response(
            {
                "results": [
                    {
                        "id": str(r["batch_id"]) if r["batch_id"] else None,
                        "batch_no": r["batch__batch_no"],
                        "submitted_at": r["batch__submitted_at"],
                        "manufacturer_code": r["manufacturer__code"],
                        "manufacturer_name_bn": r["manufacturer__name_bn"],
                        "manufacturer_name_en": r["manufacturer__name_en"],
                        "waiting": r["waiting"],
                    }
                    for r in rows
                ]
            }
        )

    @extend_schema(request=VerifySerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def verify(self, request: Request) -> Response:
        data = VerifySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        rows = chassis_approval.verify(
            actor=_user(request),
            decision=v["decision"],
            chassis_ids=v.get("chassis"),
            batch_id=v.get("batch"),
            note=v["note"],
            request=request,
        )
        return Response({"count": len(rows), "decision": v["decision"]})

    @extend_schema(request=DecideSerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def decide(self, request: Request) -> Response:
        data = DecideSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        v = data.validated_data
        rows = chassis_approval.decide(
            actor=_user(request),
            approve=v["approve"],
            chassis_ids=v.get("chassis"),
            batch_id=v.get("batch"),
            note=v["note"],
            request=request,
        )
        return Response({"count": len(rows), "approved": v["approve"]})
