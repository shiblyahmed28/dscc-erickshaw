"""Notification endpoints (docs/API.md). Templates and rules need `notification.templates_manage`,
the delivery log `notification.log_view`; a signed-in user always reads their own notifications."""

from typing import Any, cast

from django.conf import settings
from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import HasPermission
from apps.iam.models import User

from . import catalogue, matrix, rendering, services
from . import serializers as ser
from .enums import AUDIENCES, Channel
from .models import EventRule, Message, SmsMessage, SmsOutbox, Template

MANAGE = "notification.templates_manage"
MATRIX = "notification.manage"  # the matrix: super admin and DSCC admin (W2.2)
LOG = "notification.log_view"
SMS_LOG = "notification.sms_log_view"  # the SMS log (X8.2)


def _user(request: Request) -> User:
    return cast(User, request.user)


class _AuditedModelViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Create and edit with an audit row; nothing is deleted (switch ``is_active`` off instead)."""

    entity = ""
    pagination_class = None

    def perform_create(self, serializer: Any) -> None:
        obj = serializer.save(created_by=_user(self.request), updated_by=_user(self.request))
        audit.record(
            actor=_user(self.request),
            action=AuditAction.CREATE,
            entity=self.entity,
            entity_id=obj.pk,
            after=serializer.data,
            request=self.request,
        )

    def perform_update(self, serializer: Any) -> None:
        before = type(serializer)(serializer.instance).data
        obj = serializer.save(updated_by=_user(self.request))
        audit.record(
            actor=_user(self.request),
            action=AuditAction.UPDATE,
            entity=self.entity,
            entity_id=obj.pk,
            before=dict(before),
            after=serializer.data,
            request=self.request,
        )


class TemplateViewSet(_AuditedModelViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": MANAGE,
        "retrieve": MANAGE,
        "create": MANAGE,
        "update": MANAGE,
        "partial_update": MANAGE,
        "preview": MANAGE,
    }
    serializer_class = ser.TemplateSerializer
    queryset = Template.objects.all()
    entity = "notify.template"

    def get_queryset(self) -> QuerySet[Template]:
        qs = Template.objects.all()
        code = self.request.query_params.get("event_code")
        return qs.filter(event_code=code) if code else qs

    @extend_schema(request=ser.PreviewSerializer, responses={200: dict})
    @action(detail=False, methods=["post"])
    def preview(self, request: Request) -> Response:
        """Render a draft with made-up values of the event: what the editor shows live."""
        body = ser.PreviewSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        code, lang = data["event_code"], data["lang"]
        if code not in catalogue.codes():
            raise BusinessRuleError.from_code("NOTIFY_EVENT_UNKNOWN")
        problems: list[dict[str, str]] = []
        for field in ("subject", "body"):
            try:
                rendering.validate(data[field], code)
            except rendering.TemplateProblem as exc:
                problems.append({"field": field, "code": exc.code, "detail": exc.detail})
        if problems:
            return Response({"ok": False, "problems": problems})
        values = catalogue.sample_values(code)
        text = rendering.render(data["body"], values, lang)
        return Response(
            {
                "ok": True,
                "subject": rendering.render_subject(data["subject"], values, lang),
                "body": text,
                "length": len(text),
                "sms_too_long": data["channel"] == Channel.SMS and len(text) > rendering.SMS_MAX,
            }
        )


class EventRuleViewSet(_AuditedModelViewSet):
    permission_classes = [HasPermission]
    permission_map = {
        "list": MANAGE,
        "retrieve": MANAGE,
        "create": MANAGE,
        "update": MANAGE,
        "partial_update": MANAGE,
    }
    serializer_class = ser.EventRuleSerializer
    queryset = EventRule.objects.all()
    entity = "notify.event_rule"


class MatrixView(APIView):
    """``GET /notify/matrix/``: events x recipient kinds, with the channels of every cell."""

    permission_classes = [HasPermission]
    permission_map = {"get": MATRIX}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(matrix.build())


class MatrixCellView(APIView):
    """``PUT /notify/matrix/cell/``: set the channels of one cell (empty list = off)."""

    permission_classes = [HasPermission]
    permission_map = {"put": MATRIX}

    @extend_schema(request=ser.MatrixCellSerializer, responses={200: dict})
    def put(self, request: Request) -> Response:
        body = ser.MatrixCellSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        return Response(
            matrix.set_cell(
                actor=_user(request),
                event_code=data["event_code"],
                audience=data["audience"],
                channels=list(data["channels"]),
                request=request,
            )
        )


class DevSmsOutboxView(APIView):
    """``GET /notify/dev/sms-outbox/``: what the mock SMS provider "sent" (development and demos
    only; 404 once a real provider is chosen)."""

    permission_classes = [HasPermission]
    permission_map = {"get": LOG}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        if str(settings.SMS_PROVIDER).lower() != "mock":
            raise NotFound()
        rows = SmsOutbox.objects.all()[:100]
        return Response(
            {
                "results": [
                    {
                        "id": r.pk,
                        "to": r.to,
                        "sender": r.sender,
                        "text": r.text,
                        "created_at": r.created_at,
                    }
                    for r in rows
                ]
            }
        )


class MetaView(APIView):
    """What the editors need: events with their variables, audiences and channels."""

    permission_classes = [HasPermission]
    permission_map = {"get": (MANAGE, LOG)}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(
            {
                "events": [
                    {
                        "code": code,
                        "variables": [
                            {"name": n, "en": d[0], "bn": d[1]}
                            for n, d in catalogue.variables_of(code).items()
                        ],
                    }
                    for code in catalogue.codes()
                ],
                "audiences": list(AUDIENCES),
                "audience_prefixes": ["ZONE_ROLE:<role>", "USER:<id>", "PERMISSION:<code>"],
                "channels": list(Channel.values),
            }
        )


class MessageViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """The delivery log."""

    permission_classes = [HasPermission]
    permission_map = {"list": LOG, "retrieve": LOG, "resend": LOG}
    serializer_class = ser.MessageSerializer

    def get_queryset(self) -> QuerySet[Message]:
        qs = Message.objects.select_related("recipient_user", "recipient_person")
        p = self.request.query_params
        for key in ("event_code", "channel", "status"):
            if p.get(key):
                qs = qs.filter(**{key: p[key]})
        if p.get("recipient"):
            qs = qs.filter(to_address__icontains=p["recipient"])
        return qs

    @extend_schema(request=None, responses={200: ser.MessageSerializer})
    @action(detail=True, methods=["post"])
    def resend(self, request: Request, pk: str) -> Response:
        message = self.get_object()
        if message.channel == Channel.IN_APP:
            raise BusinessRuleError.from_code("NOTIFY_NOT_RESENDABLE")
        row = services.resend(actor=_user(request), message=message)
        return Response(self.get_serializer(row).data)


class SmsMessageViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """The SMS log (X8.2): every text message the system sent or tried to send.

    The phone is shown in full (ADR-X01), the status says how it went and the provider's own
    words are beside it, so a message that never arrived can be explained. A one-time code is
    shown as "OTP (hidden)" — the code is never readable here.
    """

    permission_classes = [HasPermission]
    permission_map = {"list": SMS_LOG, "retrieve": SMS_LOG}
    serializer_class = ser.SmsMessageSerializer

    def get_queryset(self) -> QuerySet[SmsMessage]:
        qs = SmsMessage.objects.all()
        p = self.request.query_params
        for key in ("event_code", "status", "purpose"):
            if p.get(key):
                qs = qs.filter(**{key: p[key]})
        if p.get("recipient"):
            qs = qs.filter(to_number__contains=p["recipient"])
        if p.get("otp") == "1":
            qs = qs.filter(is_otp=True)
        return qs


def inbox_page(user: User, params: Any) -> dict[str, Any]:
    """Own in-app notifications (newest first) with the unread count; shared by the officer and
    the citizen routes."""
    qs = services.inbox(user)
    if params.get("unread") == "1":
        qs = qs.filter(read_at__isnull=True)
    if params.get("event_code"):
        qs = qs.filter(event_code=params["event_code"])
    limit = min(int(params.get("limit", 50)), 100)
    return {
        "unread": services.unread_count(user),
        "results": ser.InboxSerializer(qs[:limit], many=True).data,
    }


class MeViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict})
    def list(self, request: Request) -> Response:
        return Response(inbox_page(_user(request), request.query_params))

    @extend_schema(responses={200: dict})
    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request: Request) -> Response:
        return Response({"unread": services.unread_count(_user(request))})

    @extend_schema(request=None, responses={200: dict})
    @action(detail=True, methods=["post"])
    def read(self, request: Request, pk: str) -> Response:
        if not services.inbox(_user(request)).filter(pk=pk).exists():  # someone else's: 404
            return Response(status=status.HTTP_404_NOT_FOUND)
        services.mark_read(_user(request), pk)
        return Response({"unread": services.unread_count(_user(request))})

    @extend_schema(request=ser.DeviceSerializer, responses={201: dict})
    @action(detail=False, methods=["post"], url_path="devices")
    def register_device(self, request: Request) -> Response:
        """The app registers the phone for push messages (stored; nothing is sent yet)."""
        body = ser.DeviceSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        d = body.validated_data
        device = services.register_device(
            user=_user(request), platform=d["platform"], token=d["token"], label=d["name"]
        )
        return Response({"id": str(device.pk)}, status=status.HTTP_201_CREATED)

    @extend_schema(request=ser.DeviceSerializer, responses={200: dict})
    @action(detail=False, methods=["post"], url_path="devices/remove")
    def remove_device(self, request: Request) -> Response:
        body = ser.DeviceSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        done = services.unregister_device(user=_user(request), token=body.validated_data["token"])
        return Response({"removed": done})

    @extend_schema(request=None, responses={200: dict})
    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request: Request) -> Response:
        n = services.mark_all_read(_user(request))
        return Response({"marked": n, "unread": 0})
