"""Extra URLs for exercising the error envelope (used via @override_settings(ROOT_URLCONF))."""

from django.urls import include, path
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class _In(serializers.Serializer):
    name = serializers.CharField()


class ValidateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        _In(data=request.data).is_valid(raise_exception=True)
        return Response({})


class ForbiddenView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        raise PermissionDenied()


class BoomView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        raise RuntimeError("secret internal detail")


urlpatterns = [
    path("t/validate/", ValidateView.as_view()),
    path("t/forbidden/", ForbiddenView.as_view()),
    path("t/boom/", BoomView.as_view()),
    path("", include("config.urls")),
]
