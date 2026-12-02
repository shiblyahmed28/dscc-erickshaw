"""``GET /reports/modules/{module}/`` (X3.5): the key counts of a module landing page. Staff only;
each count asks its own permission and scope (``reports.modules``), so there is nothing to see
without them."""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.modules import MODULE_CODES
from apps.core.permissions import IsStaffUser

from . import modules


class _ModuleCount(s.Serializer):
    key = s.CharField()
    path = s.CharField()
    value = s.IntegerField()


class ModuleSummarySerializer(s.Serializer):
    module = s.CharField()
    counts = _ModuleCount(many=True)


class ModuleSummaryView(APIView):
    permission_classes = [IsStaffUser]

    @extend_schema(responses={200: ModuleSummarySerializer})
    def get(self, request: Request, module: str) -> Response:
        if module not in MODULE_CODES:
            raise NotFound()
        user: Any = request.user
        return Response({"module": module, "counts": modules.summary(user, module)})
