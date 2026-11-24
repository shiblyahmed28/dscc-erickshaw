"""Settings → Documents → Plate: read, change (audited) and preview the plate layout."""

import base64
from dataclasses import asdict
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission

from . import plate_settings as ps

MANAGE = "settings.plate_manage"


class PlateSettingsSerializer(s.Serializer[Any]):
    background = s.CharField(max_length=7, required=False)
    size = s.ChoiceField(choices=["A5", "A4", "CUSTOM"], required=False)
    custom_width_mm = s.FloatField(required=False)
    custom_height_mm = s.FloatField(required=False)
    vehicle_label = s.CharField(max_length=40, required=False)
    show_dates = s.ListField(child=s.ChoiceField(choices=list(ps.DATE_KEYS)), required=False)


def _body(layout: ps.PlateLayout) -> dict[str, Any]:
    return {**asdict(layout), "size_mm": list(layout.size_mm), "date_keys": list(ps.DATE_KEYS)}


class PlateSettingsView(APIView):
    """``GET/PUT /fleet/plate-settings/`` (GET ``page.settings``; PUT ``settings.plate_manage``)."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("page.settings", MANAGE), "put": MANAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(_body(ps.get_layout()))

    @extend_schema(request=PlateSettingsSerializer, responses={200: dict})
    def put(self, request: Request) -> Response:
        ser = PlateSettingsSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        layout = ps.save_layout(actor=request.user, data=dict(ser.validated_data), request=request)
        return Response(_body(layout))


class PlatePreviewView(APIView):
    """``POST /fleet/plate-settings/preview/``: a sample plate PDF (base64), unsaved settings."""

    permission_classes = [HasPermission]
    permission_map = {"post": ("page.settings", MANAGE)}

    @extend_schema(request=PlateSettingsSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        from apps.workflow import plate_print  # workflow sits above fleet; imported on use

        ser = PlateSettingsSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        layout = ps.validate({**asdict(ps.get_layout()), **ser.validated_data})
        pdf = plate_print.preview_pdf(layout=layout)
        return Response(
            {"content_type": "application/pdf", "pdf_base64": base64.b64encode(pdf).decode()}
        )
