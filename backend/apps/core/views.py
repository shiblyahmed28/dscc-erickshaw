"""Core API views: health and the /api/v1/ catch-all 404."""

import json
import logging
from typing import Any
from urllib.parse import urlsplit

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import appearance, city, csp, files, health, storage
from .filters import AuditLogFilter
from .models import AuditLog, File
from .permissions import HasPermission
from .serializers import (
    AuditLogDetailSerializer,
    AuditLogSerializer,
    FileSerializer,
    FileUploadSerializer,
)

logger = logging.getLogger(__name__)


class LiveView(APIView):
    """Process is up (no dependencies checked)."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes: list[Any] = []  # container health checks poll it

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class CspHeadersView(APIView):
    """nginx's ``auth_request`` target: answers 204 with the policy headers (X18, G-009). It carries
    only a public policy and nothing about a person."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes: list[Any] = []  # nginx asks for every page

    @extend_schema(responses={204: None}, summary="The Content-Security-Policy headers for nginx")
    def get(self, request: Request) -> Response:
        response = Response(status=204)
        for name, value in csp.headers().items():
            response[name] = value
        return response


class CspReportView(APIView):
    """A browser reports a policy violation here. Logged at warning level with the blocked and the
    document origin only (no query string, no body of the page); never stored."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes: list[Any] = []

    @extend_schema(
        request=None, responses={204: None}, summary="A browser reports a policy violation"
    )
    def post(self, request: Request) -> Response:
        raw = request.body[:8192]
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = {}
        report = data.get("csp-report") if isinstance(data, dict) else None
        if isinstance(report, dict):

            def _origin(value: Any) -> str:
                parts = urlsplit(str(value or ""))
                return f"{parts.scheme}://{parts.netloc}"[:200] if parts.netloc else str(value)[:40]

            logger.warning(
                "csp violation: directive=%s blocked=%s document=%s",
                str(report.get("effective-directive") or report.get("violated-directive"))[:60],
                _origin(report.get("blocked-uri")),
                _origin(report.get("document-uri")),
            )
        return Response(status=204)


class HealthView(APIView):
    """Database, Redis, S3, Keycloak and Celery status. 503 only when a hard dependency is down."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes: list[Any] = []  # container health checks and the frontend poll it

    def get(self, request: Request) -> Response:
        result = health.run_checks()
        return Response(result, status=503 if result["status"] == health.DOWN else 200)


class CityView(APIView):
    """``GET /api/v1/core/city/``: the corporation's name, contact lines, logo link and map centre
    (X2.5). Public: the sign-in pages and the QR page show it before anyone is known. Nothing
    secret is in it (``core.city.public``)."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        response = Response(city.public())
        response["Cache-Control"] = "public, max-age=60"
        return response


class AppearanceView(APIView):
    """``GET /api/v1/core/appearance/``: the default UI style, the styles on offer and whether
    users may choose (X12.1). Public: the sign-in pages are styled too."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        response = Response(appearance.public())
        response["Cache-Control"] = "public, max-age=60"
        return response


class CityLogoView(APIView):
    """``GET /api/v1/core/city/logo/``: the uploaded logo, or the bundled one. Public, like the
    page that shows it; the link carries the file id, so a new logo is a new URL."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    @extend_schema(responses={200: bytes})
    def get(self, request: Request) -> HttpResponse:
        data, mime = city.logo_bytes()
        response = HttpResponse(data, content_type=mime)
        response["Cache-Control"] = "public, max-age=3600"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class ApiNotFoundView(APIView):
    """Any unmatched /api/v1/ path: 404 in the standard error envelope."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    def initial(self, request: Request, *args: Any, **kwargs: Any) -> None:
        super().initial(request, *args, **kwargs)
        raise exceptions.NotFound()

    def get(self, request: Request) -> Response:  # pragma: no cover - never reached
        raise exceptions.NotFound()

    post = put = patch = delete = get


class FileUploadView(APIView):
    """``POST /api/v1/core/files/``: multipart ``file`` + ``purpose``."""

    permission_classes = [HasPermission]
    required_permission = "file.upload"
    parser_classes = [MultiPartParser]

    @extend_schema(request=FileUploadSerializer, responses={201: FileSerializer})
    def post(self, request: Request) -> Response:
        serializer = FileUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = files.upload(
            actor=request.user,
            uploaded_file=serializer.validated_data["file"],
            purpose=serializer.validated_data["purpose"],
            request=request,
        )
        return Response(FileSerializer(record).data, status=status.HTTP_201_CREATED)


class FileUrlView(APIView):
    """``GET /api/v1/core/files/{id}/url/[?inline=1]``: a presigned link valid for 5 minutes; with
    ``inline`` the browser shows the file (document viewer) instead of downloading it."""

    permission_classes = [IsAuthenticated]  # the object check below decides (404 when not allowed)

    @extend_schema(responses={200: dict})
    def get(self, request: Request, pk: str) -> Response:
        record = get_object_or_404(File, pk=pk)
        if not files.can_access(request.user, record):
            raise exceptions.NotFound()  # same answer as a missing file: no existence leak
        inline = request.query_params.get("inline") in ("1", "true")
        url, expires_at = storage.presign_get(
            record.object_key, record.original_name, inline=inline
        )
        return Response(
            {
                "url": url,
                "expires_at": expires_at.isoformat(),
                "mime_type": record.mime_type,
                "name": record.original_name,
            }
        )


class AuditLogListView(generics.ListAPIView):
    """``GET /api/v1/core/audit-logs/``: newest first; filter by entity, actor, action, dates."""

    permission_classes = [HasPermission]
    required_permission = "audit.view"
    serializer_class = AuditLogSerializer
    filterset_class = AuditLogFilter
    queryset = AuditLog.objects.select_related("actor_user").order_by("-at", "-id")


class AuditLogDetailView(generics.RetrieveAPIView):
    """``GET /api/v1/core/audit-logs/{id}/``: includes the redacted before/after snapshots."""

    permission_classes = [HasPermission]
    required_permission = "audit.view"
    serializer_class = AuditLogDetailSerializer
    queryset = AuditLog.objects.select_related("actor_user")
