from rest_framework import serializers

from .enums import Language, Theme
from .models import User
from .selectors import ALL_SCOPE, effective_access, is_super_admin


class MeSerializer(serializers.ModelSerializer[User]):
    permissions = serializers.SerializerMethodField()
    scopes = serializers.SerializerMethodField()
    all_scope_codes = serializers.SerializerMethodField()
    is_super_admin = serializers.SerializerMethodField()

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
            "all_scope_codes",
            "is_super_admin",
        ]
        read_only_fields = fields

    def get_permissions(self, obj: User) -> list[str]:
        return sorted(effective_access(obj).permissions)

    def get_scopes(self, obj: User) -> dict[str, list[dict[str, object]]]:
        """Narrowed grants only, ``{code: [{type, ids}]}``; ALL codes are in all_scope_codes."""
        access = effective_access(obj)
        return {
            code: [s.as_dict() for s in scopes]
            for code, scopes in sorted(access.scopes.items())
            if ALL_SCOPE not in scopes
        }

    def get_is_super_admin(self, obj: User) -> bool:
        return is_super_admin(obj)

    def get_all_scope_codes(self, obj: User) -> list[str]:
        access = effective_access(obj)
        return sorted(code for code, scopes in access.scopes.items() if ALL_SCOPE in scopes)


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


# ---------------------------------------------------------------- administration (P1.2)

from rest_framework import serializers as s  # noqa: E402

from .enums import OfficeType, ScopeType  # noqa: E402
from .models import LoginEvent, Office, Permission, Role, UserRole  # noqa: E402
from .selectors import assignment_status  # noqa: E402


class OfficeBriefSerializer(s.ModelSerializer[Office]):
    class Meta:
        model = Office
        fields = ["id", "code", "name_bn", "name_en"]
        read_only_fields = fields


class OfficeSerializer(s.ModelSerializer[Office]):
    class Meta:
        model = Office
        fields = [
            "id",
            "code",
            "name_bn",
            "name_en",
            "office_type",
            "address_bn",
            "address_en",
            "phone",
            "op_zone",
            "admin_zone",
            "is_active",
            "is_sample",
        ]
        read_only_fields = ["id", "is_sample"]


class OfficeUpdateSerializer(s.Serializer[Office]):
    name_bn = s.CharField(max_length=150, required=False)
    name_en = s.CharField(max_length=150, required=False)
    office_type = s.ChoiceField(choices=OfficeType.choices, required=False)
    address_bn = s.CharField(allow_blank=True, required=False)
    address_en = s.CharField(allow_blank=True, required=False)
    phone = s.CharField(max_length=20, allow_blank=True, required=False)
    op_zone_id = s.UUIDField(allow_null=True, required=False)
    admin_zone_id = s.UUIDField(allow_null=True, required=False)
    is_active = s.BooleanField(required=False)


class RoleBriefSerializer(s.ModelSerializer[Role]):
    class Meta:
        model = Role
        fields = ["id", "code", "name_bn", "name_en", "rank"]
        read_only_fields = fields


class AssignmentSerializer(s.ModelSerializer[UserRole]):
    role = RoleBriefSerializer(read_only=True)
    status = s.SerializerMethodField()

    class Meta:
        model = UserRole
        fields = ["id", "role", "scope_type", "scope_ids", "valid_from", "valid_to", "status"]
        read_only_fields = fields

    def get_status(self, obj: UserRole) -> str:
        return assignment_status(obj)


class AssignmentInputSerializer(s.Serializer[UserRole]):
    role_id = s.UUIDField()
    scope_type = s.ChoiceField(choices=ScopeType.choices, default=ScopeType.ALL)
    scope_ids = s.ListField(child=s.UUIDField(), required=False, default=list)
    valid_from = s.DateField(required=False, allow_null=True, default=None)
    valid_to = s.DateField(required=False, allow_null=True, default=None)


class AssignmentUpdateSerializer(s.Serializer[UserRole]):
    scope_type = s.ChoiceField(choices=ScopeType.choices, required=False)
    scope_ids = s.ListField(child=s.UUIDField(), required=False)
    valid_from = s.DateField(required=False, allow_null=True)
    valid_to = s.DateField(required=False, allow_null=True)


class UserAdminSerializer(s.ModelSerializer[User]):
    posting_office = OfficeBriefSerializer(read_only=True)
    roles = AssignmentSerializer(source="role_assignments", many=True, read_only=True)
    has_signature = s.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "user_type",
            "full_name_bn",
            "full_name_en",
            "phone",
            "job_role",
            "designation_bn",
            "designation_en",
            "posting_office",
            "is_active",
            "last_login",
            "roles",
            "has_signature",
        ]
        read_only_fields = fields

    def get_has_signature(self, obj: User) -> bool:
        profile = getattr(obj, "staff_profile", None)
        return bool(profile and profile.signature_file_id)


class UserCreateSerializer(s.Serializer[User]):
    email = s.EmailField(max_length=254)
    full_name_bn = s.CharField(max_length=150)
    full_name_en = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    phone = s.CharField(max_length=20, required=False, allow_blank=True, default="")
    job_role = s.CharField(max_length=100, required=False, allow_blank=True, default="")
    designation_bn = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    designation_en = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    posting_office_id = s.UUIDField(required=False, allow_null=True, default=None)
    roles = AssignmentInputSerializer(many=True, required=False, default=list)
    password_mode = s.ChoiceField(choices=["temporary", "email_link"], default="temporary")
    temporary_password = s.CharField(
        max_length=128, required=False, allow_blank=True, write_only=True, default=""
    )


class UserUpdateSerializer(s.Serializer[User]):
    full_name_bn = s.CharField(max_length=150, required=False)
    full_name_en = s.CharField(max_length=150, required=False, allow_blank=True)
    phone = s.CharField(max_length=20, required=False, allow_blank=True)
    job_role = s.CharField(max_length=100, required=False, allow_blank=True)
    designation_bn = s.CharField(max_length=150, required=False, allow_blank=True)
    designation_en = s.CharField(max_length=150, required=False, allow_blank=True)
    posting_office_id = s.UUIDField(required=False, allow_null=True)


class ActiveChangeSerializer(s.Serializer[User]):
    reason = s.CharField(max_length=300, required=False, allow_blank=True, default="")


class DisableSerializer(ActiveChangeSerializer):
    reason = s.CharField(min_length=3, max_length=300)


class ResetPasswordSerializer(s.Serializer[User]):
    mode = s.ChoiceField(choices=["temporary", "email_link"], default="temporary")
    temporary_password = s.CharField(
        max_length=128, required=False, allow_blank=True, write_only=True, default=""
    )


class RoleSerializer(s.ModelSerializer[Role]):
    user_count = s.IntegerField(read_only=True, default=0)
    permission_count = s.IntegerField(read_only=True, default=0)

    class Meta:
        model = Role
        fields = [
            "id",
            "code",
            "name_bn",
            "name_en",
            "description_bn",
            "description_en",
            "rank",
            "is_system",
            "is_active",
            "user_count",
            "permission_count",
        ]
        read_only_fields = fields


class RoleCreateSerializer(s.Serializer[Role]):
    code = s.CharField(max_length=50)
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    description_bn = s.CharField(allow_blank=True, required=False, default="")
    description_en = s.CharField(allow_blank=True, required=False, default="")
    rank = s.IntegerField(min_value=0, max_value=100, default=0)
    copy_from = s.UUIDField(required=False, allow_null=True, default=None)
    permissions = s.ListField(child=s.CharField(max_length=80), required=False, default=list)


class RoleUpdateSerializer(s.Serializer[Role]):
    name_bn = s.CharField(max_length=150, required=False)
    name_en = s.CharField(max_length=150, required=False)
    description_bn = s.CharField(allow_blank=True, required=False)
    description_en = s.CharField(allow_blank=True, required=False)
    rank = s.IntegerField(min_value=0, max_value=100, required=False)
    is_active = s.BooleanField(required=False)


class RolePermissionsSerializer(s.Serializer[Role]):
    codes = s.ListField(child=s.CharField(max_length=80))


class PermissionSerializer(s.ModelSerializer[Permission]):
    class Meta:
        model = Permission
        fields = [
            "id",
            "code",
            "module",
            "kind",
            "name_bn",
            "name_en",
            "description_bn",
            "description_en",
            "is_active",
        ]
        read_only_fields = fields


class _UserBriefSerializer(s.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ["id", "email", "full_name_bn", "full_name_en"]
        read_only_fields = fields


class LoginEventSerializer(s.ModelSerializer[LoginEvent]):
    user = _UserBriefSerializer(read_only=True)

    class Meta:
        model = LoginEvent
        fields = ["id", "at", "user", "result", "source", "ip", "user_agent"]
        read_only_fields = fields
