from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission, IsStaffUser

from . import selectors, services
from .engine import audience_of
from .reply import CITIZEN, OFFICER
from .serializers import LogReportSerializer, MessageInputSerializer, ReplySerializer
from .throttles import AssistantThrottle


def _answer(request: Request, audience: str) -> Response:
    body = MessageInputSerializer(data=request.data)
    body.is_valid(raise_exception=True)
    user: Any = request.user
    reply = services.respond(
        audience=audience,
        user=user if user.is_authenticated else None,
        message=body.validated_data["message"],
        lang=body.validated_data.get("lang"),
    )
    # the schema's fields only (an allowlist): the matched id and the audience are for the log
    return Response(ReplySerializer(reply).data)


class CitizenMessageView(APIView):
    """``POST /assistant/citizen/message/``: a visitor who is not signed in gets the public
    answers only; a citizen also gets their own records. A staff account is refused: officers
    have their own endpoint."""

    permission_classes = [AllowAny]
    throttle_classes = [AssistantThrottle]

    @extend_schema(request=MessageInputSerializer, responses=ReplySerializer)
    def post(self, request: Request) -> Response:
        if audience_of(request.user) == OFFICER:
            raise PermissionDenied
        return _answer(request, CITIZEN)


class OfficerMessageView(APIView):
    """``POST /assistant/officer/message/``: staff with ``assistant.use``; the lookups give what
    the officer's role and zones give in the portal, and each one is written to the audit log."""

    permission_classes = [IsStaffUser, HasPermission]
    permission_map = {"post": "assistant.use"}
    throttle_classes = [AssistantThrottle]

    @extend_schema(request=MessageInputSerializer, responses=ReplySerializer)
    def post(self, request: Request) -> Response:
        return _answer(request, OFFICER)


class LogReportView(APIView):
    """``GET /assistant/unanswered/``: what people asked that the bank could not answer."""

    permission_classes = [HasPermission]
    permission_map = {"get": "assistant.view_log"}

    @extend_schema(responses=LogReportSerializer)
    def get(self, request: Request) -> Response:
        return Response(selectors.report())
