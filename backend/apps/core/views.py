"""Core API views: health and the /api/v1/ catch-all 404."""

from typing import Any

from rest_framework import exceptions
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import health


class LiveView(APIView):
    """Process is up (no dependencies checked)."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class HealthView(APIView):
    """Database, Redis, S3, Keycloak and Celery status. 503 only when a hard dependency is down."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    def get(self, request: Request) -> Response:
        result = health.run_checks()
        return Response(result, status=503 if result["status"] == health.DOWN else 200)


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
