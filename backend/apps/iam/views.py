from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import User
from .serializers import CitizenSignupSerializer, MeSerializer, PreferencesSerializer
from .throttles import SignupEmailThrottle, SignupIPThrottle


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=MeSerializer)
    def get(self, request: Request) -> Response:
        return Response(MeSerializer(cast(User, request.user)).data)


class PreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=PreferencesSerializer, responses=MeSerializer)
    def patch(self, request: Request) -> Response:
        serializer = PreferencesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.update_preferences(
            user=cast(User, request.user),
            language=serializer.validated_data.get("preferred_language"),
            theme=serializer.validated_data.get("preferred_theme"),
        )
        return Response(MeSerializer(user).data)


class CitizenSignupView(APIView):
    """Public sign-up. Always 202 for valid input, whether or not the address already existed."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [SignupEmailThrottle, SignupIPThrottle]

    @extend_schema(request=CitizenSignupSerializer, responses={202: dict})
    def post(self, request: Request) -> Response:
        serializer = CitizenSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        services.signup_citizen(
            email=data["email"],
            full_name_bn=data["full_name_bn"],
            full_name_en=data["full_name_en"],
        )
        return Response(
            {"login_hint": data["email"].strip().lower()}, status=status.HTTP_202_ACCEPTED
        )
