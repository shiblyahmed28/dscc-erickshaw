"""Extra URLs for exercising the error envelope (used via @override_settings(ROOT_URLCONF))."""

from django.urls import include, path
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessRuleError, ConflictError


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


class RuleView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        raise BusinessRuleError(
            "NID_LIMIT_EXCEEDED",
            "বাংলা বার্তা",
            "English message",
            data={"limit": 5, "current": 5},
        )


class RuleByCodeView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        raise BusinessRuleError.from_code("FILE_TOO_LARGE", max_mb=5)


class AuditProbeView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        from apps.core import audit

        audit.record(actor=None, action="CONFIG_CHANGE", entity="probe", entity_id="1")
        return Response({})


class ConflictView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        raise ConflictError("STATE_CONFLICT", "অবস্থা মেলেনি", "State conflict")


urlpatterns = [
    path("t/rule/", RuleView.as_view()),
    path("t/rule-by-code/", RuleByCodeView.as_view()),
    path("t/conflict/", ConflictView.as_view()),
    path("t/audit-probe/", AuditProbeView.as_view()),
    path("t/validate/", ValidateView.as_view()),
    path("t/forbidden/", ForbiddenView.as_view()),
    path("t/boom/", BoomView.as_view()),
    path("", include("config.urls")),
]
