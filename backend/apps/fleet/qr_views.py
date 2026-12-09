"""``GET /api/v1/qr/{token}/resolve/``: where a scanned QR leads (R2.2, ADR-R-004).

Signed-in only. Staff with ``profile.view_via_qr`` get the profile path (vehicle for a plate, owner
for a card, the licence profile for a licence, X3.1); a citizen gets a neutral "use the officer
app" answer with no data; an unknown or revoked token gets the same neutral 404 whoever asks, so
the answer never confirms a token. Every attempt is logged in ``ops_qr_resolution``. The response
carries ids and a path only: no name, NID or plate.
"""

from typing import Any, cast

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import client_ip
from apps.core.permissions import user_has_permission
from apps.iam.models import User
from apps.iam.throttles import _RateInSeconds
from apps.ops.models import QrResolution

from . import selectors
from .enums import QrTargetType
from .models import QrToken

PATHS = {
    QrTargetType.VEHICLE: "/vehicles/{id}",
    QrTargetType.OWNER: "/owners/{id}",
    QrTargetType.LICENCE: "/licences/{id}",  # X3.1: the licence profile (same rule as plates)
}


FILE_CASE_PATH = "/enforcement/new?subject=VEHICLE&id={id}"


class QrResolveThrottle(_RateInSeconds):
    """60 a minute per user (the token space is 128 bits; this stops scripted probing)."""

    scope = "qr_resolve"
    rate = "60/60"

    def get_cache_key(self, request: Any, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": str(request.user.pk)}


def log_resolution(request: Request, token: str, result: str, target_type: str = "") -> None:
    QrResolution.objects.create(
        user=cast(User, request.user),
        token=token[:32],
        target_type=target_type,
        result=result,
        ip=client_ip(request.META),
        user_agent=request.META.get("HTTP_USER_AGENT", "")[:300],
    )


class QrResolveView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [QrResolveThrottle]

    @extend_schema(responses={200: dict, 404: dict})
    def get(self, request: Request, token: str) -> Response:
        user = cast(User, request.user)
        row = QrToken.objects.filter(token=token, revoked_at__isnull=True).first()
        if row is None or row.target_id is None:
            log_resolution(request, token, "NOT_FOUND")
            return Response({"result": "NOT_FOUND"}, status=404)
        if user.user_type != "STAFF":
            log_resolution(request, token, "CITIZEN", row.target_type)
            return Response({"result": "CITIZEN"})
        if not user_has_permission(user, "profile.view_via_qr"):
            log_resolution(request, token, "NOT_ALLOWED", row.target_type)
            return Response({"result": "NOT_ALLOWED"}, status=403)
        log_resolution(request, token, "OK", row.target_type)
        path = PATHS[QrTargetType(row.target_type)]
        # X4.1 (ADR-X37): a police officer's division scope opens no vehicle profile, but they
        # may file a case about the plate they scanned: take them to the form instead of a 404
        if (
            row.target_type == QrTargetType.VEHICLE
            and user_has_permission(user, "violation.record")
            and not selectors.may_open_profile(user, row.target_id)
        ):
            path = FILE_CASE_PATH
        return Response(
            {
                "result": "OK",
                "target_type": row.target_type,
                "target_id": str(row.target_id),
                "path": path.format(id=row.target_id),
            }
        )
