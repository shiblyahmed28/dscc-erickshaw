"""Public verify endpoints (mounted at /api/v1/public/). Minimal on purpose: no NID, no phone, no
address; only what is already printed on the plate plus the owner's initials."""

from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.fleet import qr
from apps.fleet.models import QrToken

from . import eligibility
from .throttles import VerifyThrottle

UNKNOWN: dict[str, Any] = {"status": "UNKNOWN", "signature_valid": False}


def _initials(name: str) -> str:
    return " ".join(f"{w[0]}." for w in name.split() if w)


class VerifyView(APIView):
    """``GET /public/verify/{token}/?s=<signature>``. A bad signature or an unknown token gets the
    same empty ``UNKNOWN`` answer, so the response never confirms that a token exists."""

    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []
    throttle_classes = [VerifyThrottle]

    @extend_schema(responses={200: dict})
    def get(self, request: Request, token: str) -> Response:
        row = (
            QrToken.objects.select_related("registration__op_zone", "registration__owner_person")
            .filter(token=token)
            .first()
        )
        if row is None:
            return Response(UNKNOWN)
        reg = row.registration
        signature = request.query_params.get("s", "")
        if not qr.verify(signature, row.token, reg.registration_no, row.issued_at):
            return Response(UNKNOWN)
        status = "REVOKED" if row.revoked_at else eligibility.public_status(reg)
        zone = reg.op_zone
        return Response(
            {
                "status": status,
                "signature_valid": True,
                "plate_no_bn": reg.plate_no_bn,
                "plate_no_en": reg.plate_no_en,
                "zone": {
                    "code": zone.code,
                    "name_bn": zone.name_bn,
                    "name_en": zone.name_en,
                    "colour_hex": zone.colour_hex,
                },
                "valid_until": reg.valid_until,
                "owner_initials": _initials(reg.owner_person.name_en or reg.owner_person.name_bn),
                "checked_at": timezone.now(),
            }
        )


class QrPublicKeyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response({"algorithm": "Ed25519", "public_key": qr.public_key_b64()})
