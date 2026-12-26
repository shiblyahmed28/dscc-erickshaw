from typing import Any, cast

from django.http import Http404, HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.pagination import StandardPagination
from apps.core.permissions import HasPermission
from apps.fleet.qr_views import QrResolveThrottle, log_resolution
from apps.iam.models import User

from . import case_list, cases, dashboard, files, profiles, scan, search, selectors, tags, tasks
from .serializers import (
    CaseDetailSerializer,
    CaseFiledSerializer,
    CaseFileInputSerializer,
    CaseOptionsSerializer,
    CasePageSerializer,
    CasePreviewInputSerializer,
    CasePreviewResultSerializer,
    DashboardSerializer,
    HealthSerializer,
    MobileMeSerializer,
    MobileTagCheckSerializer,
    ProfileSerializer,
    ScanInputSerializer,
    ScanResultSerializer,
    SearchInputSerializer,
    SearchResultSerializer,
    TagSimulateInputSerializer,
    TagSimulateResultSerializer,
    TagTapInputSerializer,
    TaskListSerializer,
)


class HealthView(APIView):
    """``GET /mobile/health/``: the app's "Test connection". No sign-in, nothing about the data."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    @extend_schema(responses=HealthSerializer)
    def get(self, request: Request) -> Response:
        return Response({"status": "ok", "service": "dscc-mobile"})


class MeView(APIView):
    """``GET /mobile/me/``: who signed in, and what the app may offer them."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MobileMeSerializer)
    def get(self, request: Request) -> Response:
        return Response(selectors.me(cast(User, request.user)))


class ScanView(APIView):
    """``POST /mobile/scan/``: where a scanned QR leads. Staff only (a citizen has no role that
    holds the permission), at the web resolver's rate."""

    permission_classes = [HasPermission]
    permission_map = {"post": scan.PERMISSION}
    throttle_classes = [QrResolveThrottle]

    @extend_schema(request=ScanInputSerializer, responses=ScanResultSerializer)
    def post(self, request: Request) -> Response:
        body = ScanInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(
            scan.resolve(
                actor=request.user,
                text=body.validated_data["qr"],
                log=lambda token, result, target: log_resolution(request, token, result, target),
            )
        )


class ProfileView(APIView):
    """``GET /mobile/profile/<vehicle|person|licence>/<id>/``: each builder applies the web's
    permission and scope for its type."""

    permission_classes = [HasPermission]
    permission_map = {"get": profiles.PERMISSIONS}

    @extend_schema(responses=ProfileSerializer)
    def get(self, request: Request, kind: str, pk: str) -> Response:
        builder = profiles.BUILDERS.get(kind)
        if builder is None:
            raise Http404
        return Response(builder(request.user, pk))


class PhotoView(APIView):
    """``GET /mobile/files/<id>/``: the bytes of a photo the officer may see."""

    permission_classes = [HasPermission]
    permission_map = {"get": (*profiles.PERMISSIONS, "document.view", *case_list.PERMISSIONS)}

    @extend_schema(responses={200: OpenApiTypes.BINARY})
    def get(self, request: Request, pk: str) -> HttpResponse:
        return files.photo(request.user, pk)


class OffencesView(APIView):
    """``GET /mobile/offences/``: today's fines and the divisions this officer may file for."""

    permission_classes = [HasPermission]
    permission_map = {"get": cases.PERMISSION}

    @extend_schema(responses=CaseOptionsSerializer)
    def get(self, request: Request) -> Response:
        return Response(cases.options(request.user))


class CasePreviewView(APIView):
    """``POST /mobile/cases/preview/``: who pays and how much, before anything is saved."""

    permission_classes = [HasPermission]
    permission_map = {"post": cases.PERMISSION}

    @extend_schema(request=CasePreviewInputSerializer, responses=CasePreviewResultSerializer)
    def post(self, request: Request) -> Response:
        body = CasePreviewInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(cases.preview(request.user, **body.validated_data))


class CasesView(APIView):
    """``GET /mobile/cases/``: the officer's own cases, or with ``mine=0`` all they may read.
    ``POST`` (multipart, ``Idempotency-Key``): file one case per offence."""

    permission_classes = [HasPermission]
    permission_map = {"get": case_list.PERMISSIONS, "post": cases.PERMISSION}
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        parameters=[
            OpenApiParameter("mine", str, description="0: also colleagues' cases"),
            OpenApiParameter("period", str, enum=list(case_list.PERIODS)),
            OpenApiParameter("page", int),
            OpenApiParameter("page_size", int),
        ],
        responses=CasePageSerializer,
    )
    def get(self, request: Request) -> Response:
        rows = case_list.listing(
            request.user,
            mine=request.query_params.get("mine", "1") != "0",
            period=request.query_params.get("period", ""),
        )
        pages = StandardPagination()
        page: list[Any] = pages.paginate_queryset(rows, request, view=self) or []
        return pages.get_paginated_response([case_list.row(c) for c in page])

    @extend_schema(request=CaseFileInputSerializer, responses={201: CaseFiledSerializer})
    def post(self, request: Request) -> Response:
        body = CaseFileInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        photos = data.pop("photos", [])
        if photos and not cases.may_attach(request.user):
            raise PermissionDenied
        filed, replayed = cases.file(request, photos=photos, **data)
        return Response(
            cases.result(filed),
            status=status.HTTP_200_OK if replayed else status.HTTP_201_CREATED,
        )


class DashboardView(APIView):
    """``GET /mobile/dashboard/``: the signed-in officer's own scans, cases and fines today."""

    permission_classes = [HasPermission]
    permission_map = {"get": dashboard.PERMISSIONS}

    @extend_schema(responses=DashboardSerializer)
    def get(self, request: Request) -> Response:
        return Response(dashboard.build(request.user))


class SearchThrottle(QrResolveThrottle):
    """The same rate as the QR resolver, counted on its own."""

    scope = "mobile_search"


class SearchView(APIView):
    """``POST /mobile/search/``: a POST, so that an NID never sits in an address."""

    permission_classes = [HasPermission]
    permission_map = {"post": search.PERMISSIONS}
    throttle_classes = [SearchThrottle]

    @extend_schema(request=SearchInputSerializer, responses=SearchResultSerializer)
    def post(self, request: Request) -> Response:
        body = SearchInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(search.search(request.user, body.validated_data["q"]))


class CaseDetailView(APIView):
    """``GET /mobile/cases/<id>/``: a case the officer filed or may read on the web."""

    permission_classes = [HasPermission]
    permission_map = {"get": case_list.PERMISSIONS}

    @extend_schema(responses=CaseDetailSerializer)
    def get(self, request: Request, pk: str) -> Response:
        return Response(case_list.detail(request.user, pk))


class TasksView(APIView):
    """``GET /mobile/tasks/``: open approval tasks; each is done in the officer portal."""

    permission_classes = [HasPermission]
    permission_map = {"get": tasks.PERMISSION}

    @extend_schema(responses=TaskListSerializer)
    def get(self, request: Request) -> Response:
        return Response(tasks.build(request.user))


class TagsView(APIView):
    """``/mobile/vehicles/<id>/tags/`` (M7.1): ``GET`` starts a check of the plate and the chassis
    chip, ``POST {step, url}`` judges one tap. The address goes in the body, never in a URL."""

    permission_classes = [HasPermission]
    permission_map = {"get": tags.PERMISSION, "post": tags.PERMISSION}

    @extend_schema(responses=MobileTagCheckSerializer)
    def get(self, request: Request, pk: str) -> Response:
        return Response(tags.start(user=request.user, pk=pk))

    @extend_schema(request=TagTapInputSerializer, responses={200: MobileTagCheckSerializer})
    def post(self, request: Request, pk: str) -> Response:
        body = TagTapInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(tags.tap(user=request.user, pk=pk, **body.validated_data))


class TagSimulatorView(APIView):
    """``POST {step, tap}``: a test tap for the demo without chips. Refused unless
    ``TAG_SIMULATOR_ENABLED`` (hard rule 18)."""

    permission_classes = [HasPermission]
    permission_map = {"post": tags.PERMISSION}

    @extend_schema(request=TagSimulateInputSerializer, responses={200: TagSimulateResultSerializer})
    def post(self, request: Request, pk: str) -> Response:
        body = TagSimulateInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        return Response(
            {"url": tags.simulate(user=request.user, pk=pk, step=d["step"], kind=d["tap"])}
        )
