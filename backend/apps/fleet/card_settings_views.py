"""Settings → Documents → Card: read, change (audited) and preview the registration card."""

import base64
from dataclasses import asdict
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import HasPermission

from . import card_settings as cs

MANAGE = "settings.card_manage"


class CardSettingsSerializer(s.Serializer[Any]):
    background = s.CharField(max_length=7, required=False)
    size = s.ChoiceField(choices=list(cs.SIZES), required=False)
    show_dates = s.ListField(child=s.ChoiceField(choices=list(cs.DATE_KEYS)), required=False)
    crop_marks = s.BooleanField(required=False)
    rules = s.CharField(max_length=20000, required=False, allow_blank=True)


def _body(layout: cs.CardLayout) -> dict[str, Any]:
    from apps.workflow import card_print

    rules = cs.get_rules()
    out: dict[str, Any] = {
        **asdict(layout),
        "size_mm": list(layout.size_mm),
        "date_keys": list(cs.DATE_KEYS),
        "sizes": list(cs.SIZES),
        "rules": rules,
        "rules_is_draft": cs.is_default_rules(),
        "rules_max_chars": cs.RULES_MAX_CHARS,
    }
    pt, fits = card_print.fit_rules(cs.sanitise_rules(rules), layout.size)
    out["rules_font_pt"] = pt
    out["rules_fit"] = fits
    return out


class CardSettingsView(APIView):
    """``GET/PUT /fleet/card-settings/`` (GET ``page.settings``; PUT ``settings.card_manage``)."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("page.settings", MANAGE), "put": MANAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(_body(cs.get_layout()))

    @extend_schema(request=CardSettingsSerializer, responses={200: dict})
    def put(self, request: Request) -> Response:
        ser = CardSettingsSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        rules = data.pop("rules", None)
        layout = cs.save(actor=request.user, data=data, rules=rules, request=request)
        return Response(_body(layout))


class CardPreviewView(APIView):
    """``POST /fleet/card-settings/preview/``: a sample two-page card (base64), unsaved settings."""

    permission_classes = [HasPermission]
    permission_map = {"post": ("page.settings", MANAGE)}

    @extend_schema(request=CardSettingsSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        from apps.workflow import card_print

        ser = CardSettingsSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        rules = data.pop("rules", None)
        layout = cs.validate({**asdict(cs.get_layout()), **data})
        pdf = card_print.preview_pdf(layout=layout, rules=rules)
        return Response({"pdf_base64": base64.b64encode(pdf).decode()})
