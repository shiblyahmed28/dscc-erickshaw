"""Settings → Registration number: read, change (audited) and preview the number format."""

from dataclasses import asdict
from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers as s
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core import bangla_calendar, settings_store
from apps.core.permissions import HasPermission

from . import numbering_format as nf

MANAGE = "settings.number_format_manage"


class NumberFormatSerializer(s.Serializer[Any]):
    use_city_prefix = s.BooleanField(required=False)
    city_prefix_bn = s.CharField(max_length=40, required=False, allow_blank=True)
    city_prefix_en = s.CharField(max_length=40, required=False, allow_blank=True)
    zone_part_mode = s.ChoiceField(choices=nf.ZONE_MODES, required=False)
    zone_fixed_bn = s.CharField(max_length=8, required=False, allow_blank=True)
    zone_fixed_en = s.CharField(max_length=8, required=False, allow_blank=True)
    separator = s.ChoiceField(choices=nf.SEPARATORS, required=False, allow_blank=True)
    serial_digits = s.IntegerField(min_value=3, max_value=8, required=False)
    label_bn = s.CharField(max_length=80, required=False)
    effective_from = s.DateField(required=False)  # a later day; default today


class PreviewSerializer(NumberFormatSerializer):
    zone_letter_bn = s.CharField(max_length=4, default="ক")
    zone_letter_en = s.CharField(max_length=4, default="KA")
    zone_number = s.IntegerField(min_value=1, max_value=99, default=1)
    ward = s.IntegerField(min_value=0, max_value=99, default=7)
    serial = s.IntegerField(min_value=1, default=1)


def _body(fmt: nf.NumberFormat) -> dict[str, Any]:
    scheduled = settings_store.upcoming(nf.KEY)
    return {
        **asdict(fmt),
        "serial_limit": fmt.serial_limit,
        "label_bn": nf.get_label_bn(),
        # the next version, when a change from a later day has been scheduled
        "next": (
            {"effective_from": scheduled.effective_from.isoformat(), **scheduled.value}
            if scheduled is not None
            else None
        ),
    }


class NumberFormatView(APIView):
    """``GET/PUT /fleet/number-format/``: the format in force (``page.settings``) and its change
    (``settings.number_format_manage``)."""

    permission_classes = [HasPermission]
    permission_map = {"get": ("page.settings", MANAGE), "put": MANAGE}

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response(_body(nf.get_format()))

    @extend_schema(request=NumberFormatSerializer, responses={200: dict})
    def put(self, request: Request) -> Response:
        ser = NumberFormatSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        label = data.pop("label_bn", None)
        start = data.pop("effective_from", None)
        fmt = nf.save_format(
            actor=request.user, data=data, label_bn=label, effective_from=start, request=request
        )
        return Response(_body(fmt))


class NumberFormatPreviewView(APIView):
    """``POST /fleet/number-format/preview/``: what a number would look like with these settings
    and this zone, ward and serial. Nothing is saved."""

    permission_classes = [HasPermission]
    permission_map = {"post": ("page.settings", MANAGE)}

    @extend_schema(request=PreviewSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        ser = PreviewSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        v = dict(ser.validated_data)
        sample = {
            k: v.pop(k)
            for k in ("zone_letter_bn", "zone_letter_en", "zone_number", "ward", "serial")
        }
        v.pop("label_bn", None)
        fmt = nf.validate({**asdict(nf.get_format()), **v})
        bn, en = nf.format_number(
            fmt,
            letter_bn=sample["zone_letter_bn"],
            letter_en=sample["zone_letter_en"],
            zone_number=sample["zone_number"],
            ward_number=sample["ward"],
            serial=sample["serial"],
        )
        today = timezone.localdate()
        return Response(
            {
                "bn": bn,
                "en": en,
                "serial_limit": fmt.serial_limit,
                "today_bn": bangla_calendar.format_date_bn(today),
                "today_gregorian_bn": bangla_calendar.format_gregorian_bn(today),
            }
        )
