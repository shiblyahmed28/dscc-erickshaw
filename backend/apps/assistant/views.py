from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission, user_has_permission

from . import selectors, services
from .engine import OFFICER, audience_of
from .serializers import LogReportSerializer, MessageInputSerializer, ReplySerializer
from .throttles import AssistantThrottle

REPLY_FIELDS = ("text", "quick_replies", "links", "intent", "confidence", "lang")


class MessageView(APIView):
    """``POST /assistant/message/``: one question, one reply. A visitor who is not signed in gets
    the public answers only (no data intents); a citizen gets their own records; a staff user needs
    ``assistant.use`` and gets what their role and zones allow."""

    permission_classes = [AllowAny]
    throttle_classes = [AssistantThrottle]

    @extend_schema(request=MessageInputSerializer, responses=ReplySerializer)
    def post(self, request: Request) -> Response:
        body = MessageInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user: Any = request.user
        if audience_of(user) == OFFICER and not user_has_permission(user, "assistant.use"):
            raise PermissionDenied
        reply = services.respond(
            user=user if user.is_authenticated else None,
            message=body.validated_data["message"],
            lang=body.validated_data.get("lang"),
        )
        data = reply.as_dict()
        # the schema's fields only: the matched id and the audience are for the log, not the page
        return Response({key: data[key] for key in REPLY_FIELDS})


class LogReportView(APIView):
    """``GET /assistant/unanswered/``: what people asked that the bank could not answer."""

    permission_classes = [HasPermission]
    permission_map = {"get": "assistant.view_log"}

    @extend_schema(responses=LogReportSerializer)
    def get(self, request: Request) -> Response:
        return Response(selectors.report())
