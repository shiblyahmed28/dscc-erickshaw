from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.iam.models import User

from . import selectors
from .serializers import HealthSerializer, MobileMeSerializer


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
