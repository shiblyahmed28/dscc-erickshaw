from typing import Any, cast

from django.http import Http404, HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission
from apps.fleet.qr_views import QrResolveThrottle, log_resolution
from apps.iam.models import User

from . import cases, files, profiles, scan, selectors
from .serializers import (
    CaseFiledSerializer,
    CaseFileInputSerializer,
    CaseOptionsSerializer,
    CasePreviewInputSerializer,
    CasePreviewResultSerializer,
    HealthSerializer,
    MobileMeSerializer,
    ProfileSerializer,
    ScanInputSerializer,
    ScanResultSerializer,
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
    permission_map = {"get": (*profiles.PERMISSIONS, "document.view")}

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
    """``POST /mobile/cases/`` (multipart, ``Idempotency-Key``): file one case per offence."""

    permission_classes = [HasPermission]
    permission_map = {"post": cases.PERMISSION}
    parser_classes = [MultiPartParser, FormParser]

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
