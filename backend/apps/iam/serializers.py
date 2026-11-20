from rest_framework import serializers

from .enums import Language, Theme
from .models import User


class MeSerializer(serializers.ModelSerializer[User]):
    # Permissions and scopes arrive with RBAC in P1.2; empty but present so the shape is stable.
    permissions = serializers.SerializerMethodField()
    scopes = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name_bn",
            "full_name_en",
            "user_type",
            "preferred_language",
            "preferred_theme",
            "permissions",
            "scopes",
        ]
        read_only_fields = fields

    def get_permissions(self, obj: User) -> list[str]:
        return []

    def get_scopes(self, obj: User) -> dict[str, list[str]]:
        return {}


class _CaseInsensitiveChoice(serializers.ChoiceField):
    """Accepts 'bn' or 'BN'; stores the UPPER_SNAKE enum value (DATABASE.md §1)."""

    def to_internal_value(self, data: object) -> str:
        return super().to_internal_value(str(data).upper())


class PreferencesSerializer(serializers.Serializer[User]):
    preferred_language = _CaseInsensitiveChoice(choices=Language.choices, required=False)
    preferred_theme = _CaseInsensitiveChoice(choices=Theme.choices, required=False)

    def validate(self, attrs: dict[str, str]) -> dict[str, str]:
        if not attrs:
            raise serializers.ValidationError("Provide preferred_language and/or preferred_theme.")
        return attrs


class CitizenSignupSerializer(serializers.Serializer[None]):
    email = serializers.EmailField(max_length=254)
    full_name_bn = serializers.CharField(max_length=150)
    full_name_en = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
