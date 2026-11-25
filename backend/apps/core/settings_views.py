"""Master settings API (W1.2, docs/API.md `core/settings`).

Every call is checked against the permission of the setting's own group (``settings.dscc.<group>``,
``settings.police.<group>``, ``settings.system``, or the existing page permission of a structured
setting), so a DSCC admin never sees Police settings and the reverse; the super admin holds all.
A setting the caller may not use is simply absent from the list and a 404 on its own URL.
"""

from datetime import date
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import settings_registry, settings_services, settings_store
from .exceptions import BusinessRuleError
from .permissions import user_has_permission


def _visible(request: Request) -> list[settings_registry.SettingDef]:
    return [
        d
        for d in settings_registry.REGISTRY.values()
        if user_has_permission(request.user, d.permission)
    ]


def _definition(request: Request, key: str) -> settings_registry.SettingDef:
    definition = settings_registry.get_def(key)
    if definition is None or not user_has_permission(request.user, definition.permission):
        raise NotFound()  # what you may not use does not exist for you
    return definition


class SettingChangeSerializer(s.Serializer[None]):
    value = s.JSONField()
    effective_from = s.DateField(required=False, allow_null=True, default=None)
    reason = s.CharField(max_length=500, required=False, allow_blank=True, default="")


class SettingsListView(APIView):
    """``GET /core/settings/``: the settings the caller may change, with the value in effect and
    the next scheduled version."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        entries = [settings_services.entry(d) for d in _visible(request)]
        owners = sorted({e["owner"] for e in entries})
        return Response({"owners": owners, "settings": entries})


class SettingHistoryView(APIView):
    """``GET /core/settings/{key}/history/``: every version, newest first."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: dict})
    def get(self, request: Request, key: str) -> Response:
        definition = _definition(request, key)
        rows = [settings_services.version_dict(r) for r in settings_store.history(key)]
        return Response({**definition.as_dict(), "versions": rows})


class SettingVersionsView(APIView):
    """``POST /core/settings/{key}/versions/``: change a setting from a date (today by default);
    ``?dry_run=true`` reports the plan without writing."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=SettingChangeSerializer, responses={200: dict, 201: dict})
    def post(self, request: Request, key: str) -> Response:
        definition = _definition(request, key)
        if definition.managed:
            raise BusinessRuleError.from_code("SETTING_MANAGED", editor=definition.editor)
        ser = SettingChangeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data: dict[str, Any] = ser.validated_data
        dry = str(request.query_params.get("dry_run", "")).lower() in {"1", "true", "yes"}
        day: date | None = data["effective_from"]
        outcome = settings_services.change_setting(
            actor=request.user,
            key=key,
            value=data["value"],
            effective_from=day,
            reason=data["reason"],
            dry_run=dry,
        )
        body = {
            "plan": outcome.plan.as_dict(),
            "setting": settings_services.entry(definition),
        }
        return Response(body, status=status.HTTP_200_OK if dry else status.HTTP_201_CREATED)
