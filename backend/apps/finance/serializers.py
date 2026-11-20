from typing import Any

from django.utils import timezone
from rest_framework import serializers as s

from apps.core.config_views import version_status

from .models import FeeType


class FeeVersionSerializer(s.ModelSerializer[FeeType]):
    amount = s.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=True, read_only=True)
    status = s.SerializerMethodField()
    editable = s.SerializerMethodField()

    class Meta:
        model = FeeType
        fields = [
            "id",
            "code",
            "name_bn",
            "name_en",
            "amount",
            "passenger_capacity",
            "gazette_ref",
            "is_active",
            "note_bn",
            "note_en",
            "effective_from",
            "effective_to",
            "status",
            "editable",
        ]
        read_only_fields = fields

    def get_status(self, obj: FeeType) -> str:
        return version_status(obj, timezone.localdate())

    def get_editable(self, obj: FeeType) -> bool:
        return bool(obj.effective_from > timezone.localdate())


class FeeChangeSerializer(s.Serializer[Any]):
    # a string or number: parsed to Decimal by the service (never a float)
    amount = s.JSONField()
    effective_from = s.DateField()
    gazette_ref = s.CharField(max_length=120, allow_blank=True)
    reason = s.CharField(max_length=500, allow_blank=True)
    is_active = s.BooleanField(required=False, allow_null=True, default=None)


class FeeEditSerializer(s.Serializer[Any]):
    amount = s.JSONField(required=False)
    effective_from = s.DateField(required=False)
    gazette_ref = s.CharField(max_length=120, required=False, allow_blank=True)
    is_active = s.BooleanField(required=False)
    reason = s.CharField(max_length=500, allow_blank=True)


class FeeReasonSerializer(s.Serializer[Any]):
    reason = s.CharField(max_length=500, allow_blank=True)
