from collections.abc import Callable
from typing import Any

from rest_framework import serializers

from .enums import FilePurpose
from .models import AuditLog, File
from .permissions import user_has_permission


class FileUploadSerializer(serializers.Serializer[None]):
    file = serializers.FileField()
    purpose = serializers.ChoiceField(choices=FilePurpose.choices)


class FileSerializer(serializers.ModelSerializer[File]):
    class Meta:
        model = File
        fields = ["id", "original_name", "mime_type", "size_bytes", "sha256", "purpose"]
        read_only_fields = fields


class AuditActorSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    email = serializers.EmailField()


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


class MaskedField(serializers.Field[Any, Any, Any, Any]):
    """Read-only field that returns the raw value only to users holding the FIELD permission
    ``perm`` (docs/RBAC.md §6); everyone else gets ``mask_fn(value)``. The check uses the request
    user in the serializer context, so a missing request masks the value (fail closed)."""

    def __init__(self, *, perm: str, mask_fn: Callable[[Any], Any], **kwargs: Any) -> None:
        kwargs["read_only"] = True
        super().__init__(**kwargs)
        self.perm = perm
        self.mask_fn = mask_fn

    def to_representation(self, value: Any) -> Any:
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is not None and user_has_permission(user, self.perm):
            return value
        return self.mask_fn(value)
