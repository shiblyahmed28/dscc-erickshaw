from rest_framework import serializers as s

from apps.core.models import File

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
