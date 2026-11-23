"""Retired public verify endpoints (R2.2, ADR-R-004).

A QR now opens a login-only link (``/q/{token}``, resolved by ``/api/v1/qr/{token}/resolve/``), so
nothing about a vehicle is public any more. The old addresses answer ``410 Gone`` with a bilingual
message and no data.
"""

from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

GONE = {
    "type": "gone",
    "code": "PUBLIC_VERIFY_RETIRED",
    "message_bn": "এই সেবা বন্ধ হয়েছে। কিউআর কোড দেখতে কর্মকর্তা অ্যাপে সাইন ইন করুন।",
    "message_en": "This service has been retired. Sign in to the officer app to view a QR code.",
}


class _Gone(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list[Any] = []

    @extend_schema(responses={410: dict})
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return Response(GONE, status=410)


class VerifyView(_Gone):
    pass


class QrPublicKeyView(_Gone):
    pass
