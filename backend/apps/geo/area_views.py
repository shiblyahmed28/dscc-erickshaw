"""Areas API (docs/API.md `geo/areas`): search, per-ward text box, import, unlisted queue (R1.2).

Reads follow the geography pages (``page.map`` / ``page.settings``); changes need
``geo.area_manage``; the unlisted-areas queue also opens to ``geo.area_add_unlisted``.
Everything is limited to the caller's scope (zone of the ward).
"""

from typing import Any, cast

from django.db.models import QuerySet
from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.models import User
from apps.iam.scoping import ScopedQuerySetMixin, scope_queryset
from apps.iam.selectors import effective_access

from . import area_services, filters, mapquery, selectors, serializers
from .models import Area, AreaImportBatch, UnlistedArea, Ward

READ = ("page.map", "page.settings")
MANAGE = "geo.area_manage"
UNLISTED = ("geo.area_add_unlisted", MANAGE)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SCOPE = {"OP_ZONE": "ward__op_zone_id", "WARD": "ward_id"}
WARD_SCOPE = {"OP_ZONE": "op_zone_id", "WARD": "id"}


def ward_in_scope(request: Request, ward_id: Any, code: str | tuple[str, ...]) -> Ward:
    """The ward, if the caller may act on it with ``code``; else 404/403 like a hidden row."""
    codes = (code,) if isinstance(code, str) else code
    access = effective_access(request.user)
    for c in codes:
        if not access.has(c):
            continue
        qs = scope_queryset(Ward.objects.all(), request.user, c, scope_paths=WARD_SCOPE)
        ward = qs.filter(pk=str(ward_id)).first()
        if ward is not None:
            return ward
    raise PermissionDenied()


class AreaViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [HasPermission]
    pagination_class = None
    filter_backends: list[Any] = []
    permission_map = {
        "list": READ,
        "retrieve": READ,
        "create": MANAGE,
        "update": MANAGE,
        "partial_update": MANAGE,
        "import_file": MANAGE,
        "template": READ,
        "geojson": READ,
        "batches": MANAGE,
        "rollback": MANAGE,
    }
    scope_paths = SCOPE
    serializer_class = serializers.AreaSerializer
    queryset = Area.objects.all()

    def get_queryset(self) -> QuerySet[Area]:
        scoped = super().get_queryset()
        return area_services.areas_qs().filter(pk__in=scoped.values("pk"))

    @extend_schema(
        parameters=[
            OpenApiParameter("q", str, required=False, description="English, Bangla or alias"),
            OpenApiParameter("ward", str, required=False),
            OpenApiParameter("zone", str, required=False, description="effective colour zone id"),
            OpenApiParameter("include_inactive", bool, required=False),
            OpenApiParameter("limit", int, required=False),
        ],
        responses=serializers.AreaSerializer(many=True),
    )
    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """With ``q`` the best 20 matches; without it the filtered list (up to 1000)."""
        q = request.query_params.get("q", "").strip()
        limit = min(int(request.query_params.get("limit") or (20 if q else 1000)), 1000)
        rows = area_services.search_areas(
            q,
            base=self.get_queryset(),
            ward=request.query_params.get("ward"),
            zone=request.query_params.get("zone"),
            limit=limit,
            include_inactive=request.query_params.get("include_inactive") in ("1", "true"),
        )
        return Response(serializers.AreaSerializer(rows, many=True).data)

    @extend_schema(
        parameters=[OpenApiParameter("bbox", str, required=False)], responses={200: dict}
    )
    @action(detail=False, methods=["get"])
    def geojson(self, request: Request) -> Response:
        """Area label points for the map (zoom 15+), limited to the viewport and scope."""
        qs = mapquery.narrow(self.get_queryset().filter(is_active=True), "location", request)
        return Response(selectors.areas_geojson(qs))

    @extend_schema(request=serializers.AreaWriteSerializer, responses=serializers.AreaSerializer)
    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.AreaWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ward_in_scope(request, ser.validated_data.get("ward_id"), MANAGE)
        area = area_services.save_area(
            actor=cast(User, request.user), instance=None, data=dict(ser.validated_data)
        )
        return Response(
            serializers.AreaSerializer(self.get_queryset().get(pk=area.pk)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(request=serializers.AreaWriteSerializer, responses=serializers.AreaSerializer)
    def partial_update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        ser = serializers.AreaWriteSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        area = area_services.save_area(
            actor=cast(User, request.user),
            instance=self.get_object(),
            data=dict(ser.validated_data),
        )
        return Response(serializers.AreaSerializer(self.get_queryset().get(pk=area.pk)).data)

    update = partial_update

    @extend_schema(responses={(200, XLSX): bytes})
    @action(detail=False, methods=["get"])
    def template(self, request: Request) -> HttpResponse:
        resp = HttpResponse(area_services.template_xlsx(), content_type=XLSX)
        resp["Content-Disposition"] = 'attachment; filename="areas_template.xlsx"'
        return resp

    @extend_schema(
        request={"multipart/form-data": serializers.AreaImportSerializer}, responses={200: dict}
    )
    @action(
        detail=False,
        methods=["post"],
        url_path="import",
        parser_classes=[MultiPartParser, FormParser],
    )
    def import_file(self, request: Request) -> Response:
        """Dry run (default) or apply an Excel/CSV file; DSCC-wide, so it needs the permission
        for all of DSCC."""
        if not effective_access(request.user).is_all(MANAGE):
            raise PermissionDenied()
        ser = serializers.AreaImportSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        upload = ser.validated_data["file"]
        if upload.size > 5 * 1024 * 1024:
            raise BusinessRuleError.from_code("AREA_FILE_INVALID")
        report = area_services.import_areas(
            actor=cast(User, request.user),
            file_name=upload.name,
            content=upload.read(),
            dry_run=ser.validated_data["dry_run"],
        )
        return Response(report.as_dict())

    @extend_schema(responses=serializers.AreaBatchSerializer(many=True))
    @action(detail=False, methods=["get"])
    def batches(self, request: Request) -> Response:
        rows = AreaImportBatch.objects.all()[:50]
        return Response(serializers.AreaBatchSerializer(rows, many=True).data)

    @extend_schema(request=None, responses=serializers.AreaBatchSerializer)
    @action(detail=False, methods=["post"], url_path=r"batches/(?P<batch_id>[^/.]+)/rollback")
    def rollback(self, request: Request, batch_id: str) -> Response:
        if not effective_access(request.user).is_all(MANAGE):
            raise PermissionDenied()
        batch = area_services.rollback_batch(actor=cast(User, request.user), batch_id=batch_id)
        return Response(serializers.AreaBatchSerializer(batch).data)


class UnlistedAreaViewSet(
    ScopedQuerySetMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """The "Unlisted areas" queue: texts typed under Other, waiting for an officer."""

    permission_classes = [HasPermission]
    pagination_class = None
    permission_map = {"list": UNLISTED, "add": UNLISTED, "dismiss": UNLISTED}
    scope_paths = SCOPE
    serializer_class = serializers.UnlistedAreaSerializer
    queryset = UnlistedArea.objects.all()

    def get_queryset(self) -> QuerySet[UnlistedArea]:
        return super().get_queryset().select_related("ward")

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        qs = filters.UnlistedAreaFilter(request.query_params, queryset=self.get_queryset()).qs
        return Response(serializers.UnlistedAreaSerializer(qs[:500], many=True).data)

    @extend_schema(request=serializers.UnlistedAddSerializer, responses=serializers.AreaSerializer)
    @action(detail=True, methods=["post"])
    def add(self, request: Request, pk: str) -> Response:
        item = self.get_object()
        ser = serializers.UnlistedAddSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ward_in_scope(request, ser.validated_data["ward"], UNLISTED)
        area = area_services.add_unlisted_to_ward(
            actor=cast(User, request.user),
            unlisted_id=item.pk,
            ward_id=ser.validated_data["ward"],
            name_en=ser.validated_data["name_en"] or item.text,
            name_bn=ser.validated_data["name_bn"],
        )
        row = area_services.areas_qs().get(pk=area.pk)
        return Response(serializers.AreaSerializer(row).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses=serializers.UnlistedAreaSerializer)
    @action(detail=True, methods=["post"])
    def dismiss(self, request: Request, pk: str) -> Response:
        item = self.get_object()
        done = area_services.dismiss_unlisted(actor=cast(User, request.user), unlisted_id=item.pk)
        return Response(serializers.UnlistedAreaSerializer(done).data)


class _LookupView(APIView):
    """Address lookups (R1.3): geography is not sensitive and every address form needs it (counter
    staff, citizens, garage and person screens), so any signed-in user may read it."""

    permission_classes = [IsAuthenticated]
    pagination_class = None


class AreaLookupView(_LookupView):
    @extend_schema(
        parameters=[
            OpenApiParameter("q", str, required=False),
            OpenApiParameter("ward", str, required=False),
            OpenApiParameter("id", str, required=False, description="one area by id"),
            OpenApiParameter("limit", int, required=False),
        ],
        responses={200: dict},
    )
    def get(self, request: Request) -> Response:
        # nothing typed: the whole list to scroll through; typed: the best matches
        q = request.query_params.get("q", "").strip()
        most = 100 if q else area_services.LIST_LIMIT
        limit = min(int(request.query_params.get("limit") or most), most)
        # without the outlines of the ward and zone: they were read again for every row
        base = area_services.areas_qs().defer(
            "ward__boundary", "ward__op_zone__boundary", "op_zone_override__boundary"
        )
        if request.query_params.get("id"):
            base = base.filter(pk=request.query_params["id"])
        rows = area_services.search_areas(
            q,
            base=base,
            ward=request.query_params.get("ward") or None,
            limit=limit,
            include_inactive=bool(request.query_params.get("id")),
        )
        out = []
        for a in rows:
            zone = a.op_zone_override or a.ward.op_zone
            out.append(
                {
                    "id": str(a.pk),
                    "name_bn": a.name_bn,
                    "name_en": a.name_en,
                    "ward": str(a.ward_id),
                    "ward_number": a.ward.number,
                    "op_zone": str(zone.pk),
                    "op_zone_code": zone.code,
                    "colour_hex": zone.colour_hex,
                }
            )
        return Response(out)


class WardLookupView(_LookupView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        rows = Ward.objects.filter(is_active=True).select_related("op_zone").order_by("number")
        return Response(
            [
                {
                    "id": str(w.pk),
                    "number": w.number,
                    "name_bn": w.name_bn,
                    "name_en": w.name_en,
                    "op_zone": str(w.op_zone_id),
                    "op_zone_code": w.op_zone.code,
                    "colour_hex": w.op_zone.colour_hex,
                }
                for w in rows
            ]
        )
