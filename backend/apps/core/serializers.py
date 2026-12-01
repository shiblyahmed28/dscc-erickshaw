from typing import Any

from rest_framework import serializers

from .audit import open_sealed
from .enums import FilePurpose
from .models import AuditLog, File


class FileUploadSerializer(serializers.Serializer[None]):
    file = serializers.FileField()
    purpose = serializers.ChoiceField(choices=FilePurpose.choices)


class FileSerializer(serializers.ModelSerializer[File]):
    class Meta:
        model = File
        fields = ["id", "original_name", "mime_type", "size_bytes", "sha256", "purpose"]
        read_only_fields = fields


class AuditLogSerializer(serializers.ModelSerializer[AuditLog]):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "at",
            "actor",
            "actor_type",
            "action",
            "entity",
            "entity_id",
            "ip",
            "request_id",
        ]
        read_only_fields = fields

    def get_actor(self, obj: AuditLog) -> dict[str, str] | None:
        user = obj.actor_user
        return {"id": str(user.pk), "email": user.email} if user else None


class AuditLogDetailSerializer(AuditLogSerializer):
    class Meta(AuditLogSerializer.Meta):
        fields = [*AuditLogSerializer.Meta.fields, "before", "after", "user_agent"]
        read_only_fields = fields

    def to_representation(self, instance: AuditLog) -> dict[str, Any]:
        # a sealed NID is shown in full (ADR-X01); secrets stay "<redacted>"
        data = super().to_representation(instance)
        data["before"] = open_sealed(data.get("before"))
        data["after"] = open_sealed(data.get("after"))
        return data
