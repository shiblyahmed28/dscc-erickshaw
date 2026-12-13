"""X16: the state of the chassis protections (for the banner and the settings page) and the
"Turn all protection off" button. The switches themselves are ordinary settings
(``POST /core/settings/{key}/versions/``, permission ``settings.dscc.chassis``)."""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission

from . import chassis_policy

MANAGE = "settings.dscc.chassis"


def _state() -> dict[str, Any]:
    policy = chassis_policy.read()
    return {
        "protections": {name: bool(getattr(policy, name)) for name in chassis_policy.SWITCHES},
        "allow_unknown": policy.allow_unknown,
        "off": chassis_policy.labels(policy.switched_off),
    }


class ChassisPolicyView(APIView):
    """``GET /fleet/chassis-policy/``: which protections are on. Staff who work with chassis, and
    the administrators of the setting."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("chassis.view", "chassis.manage", MANAGE)}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(_state())


class TurnAllOffSerializer(s.Serializer[Any]):
    reason = s.CharField(max_length=500, required=False, allow_blank=True, default="")


class TurnAllOffView(APIView):
    """``POST /fleet/chassis-policy/turn-all-off/``: untick every protection in one change. There
    is no "turn all on": the administrator ticks what they want."""

    permission_classes = [HasPermission]
    permission_map = {"post": MANAGE}

    @extend_schema(request=TurnAllOffSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        ser = TurnAllOffSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        changed = chassis_policy.turn_all_off(
            actor=request.user, reason=ser.validated_data["reason"], request=request
        )
        return Response({**_state(), "changed": changed})
