from rest_framework import serializers as s

from apps.core.models import File
from apps.licensing import committees

from .models import Speedometer


class SpeedometerSerializer(s.ModelSerializer[Speedometer]):
    certificate = s.PrimaryKeyRelatedField(queryset=File.objects.all())
    certificate_name = s.CharField(source="certificate.original_name", read_only=True)

    class Meta:
        model = Speedometer
        fields = [
            "id",
            "maker",
            "model_name",
            "buet_approval_no",
            "buet_approved_on",
            "valid_until",
            "certificate",
            "certificate_name",
            "is_active",
        ]
        read_only_fields = ["id"]


class SpeedometerOptionSerializer(s.Serializer[Speedometer]):
    """What an applicant picks from: no certificate, no history."""

    id = s.UUIDField()
    maker = s.CharField()
    model_name = s.CharField()
    buet_approval_no = s.CharField()


class ManufacturerFormOptionsSerializer(s.Serializer[None]):
    speedometers = SpeedometerOptionSerializer(many=True)
    max_speed_limiter_kmh = s.CharField()
    max_horn_db = s.CharField()
    seats = s.ListField(child=s.IntegerField())
    battery_types = s.ListField(child=s.CharField())
    max_owners = s.IntegerField()


class ManufacturerIssueSerializer(s.Serializer):
    waiting = s.BooleanField()
    issued = s.BooleanField()
    company_bn = s.CharField(allow_blank=True)
    company_en = s.CharField(allow_blank=True)
    model_name = s.CharField(allow_blank=True)
    seats = s.IntegerField(allow_null=True)
    quota = s.IntegerField(allow_null=True)
    login_email = s.CharField(allow_blank=True)
    email_usable = s.BooleanField()


class ManufacturerIssueInput(s.Serializer):
    login_email = s.EmailField(required=False, allow_blank=True, default="")
    quota = s.IntegerField(
        required=False,
        allow_null=True,
        default=None,
        min_value=1,
        max_value=committees.MAX_QUOTA,
    )
