from typing import Any

from rest_framework import serializers

from apps.core import demo
from apps.core.settings_registry import UI_STYLES

from .contact import ContactError, local_mobile, normalise_mobile
from .enums import Language, Theme
from .models import User
from .selectors import ALL_SCOPE, effective_access, is_super_admin, valid_today_q


class MeSerializer(serializers.ModelSerializer[User]):
    permissions = serializers.SerializerMethodField()
    scopes = serializers.SerializerMethodField()
    all_scope_codes = serializers.SerializerMethodField()
    is_super_admin = serializers.SerializerMethodField()
    organisation = serializers.SerializerMethodField()
    roles = serializers.SerializerMethodField()
    unit = serializers.SerializerMethodField()
    contacts = serializers.SerializerMethodField()
    demo_any_inspection_date = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name_bn",
            "full_name_en",
            "designation_bn",
            "designation_en",
            "rank_bn",
            "rank_en",
            "organisation",
            "roles",
            "unit",
            "contacts",
            "demo_any_inspection_date",
            "user_type",
            "preferred_language",
            "preferred_theme",
            "permissions",
            "scopes",
            "all_scope_codes",
            "is_super_admin",
        ]
        read_only_fields = fields

    def get_demo_any_inspection_date(self, obj: User) -> bool:
        """TEMPORARY (ADR-X93): the screens then offer past dates and early completion."""
        return demo.any_inspection_date()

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

    def get_organisation(self, obj: User) -> dict[str, object] | None:
        """Header data (W1.1): who the user works for. ``logo_url`` is the file-link endpoint of
        the logo (null while none is set); W1.3 draws the branding from it."""
        org = obj.organisation
        if org is None:
            return None
        return {
            "id": str(org.pk),
            "code": org.code,
            "kind": org.kind,
            "name_bn": org.name_bn,
            "name_en": org.name_en,
            "header_text_bn": org.header_text_bn,
            "header_text_en": org.header_text_en,
            "logo_url": f"/api/v1/core/files/{org.logo_file_id}/url/" if org.logo_file_id else None,
        }

    def get_contacts(self, obj: User) -> dict[str, bool]:
        """Which contacts the account has (never the values): drives the "add your mobile / email"
        card of the citizen portal."""
        from .contact import has_real_email

        return {"email": has_real_email(obj.email), "mobile": bool(obj.phone)}

    def get_roles(self, obj: User) -> list[dict[str, str]]:
        """The roles in force today (code and names), highest rank first."""
        rows = (
            obj.role_assignments.filter(role__is_active=True)
            .filter(valid_today_q())
            .select_related("role")
            .order_by("-role__rank", "role__code")
        )
        seen: dict[str, dict[str, str]] = {}
        for a in rows:
            seen.setdefault(
                a.role.code,
                {"code": a.role.code, "name_bn": a.role.name_bn, "name_en": a.role.name_en},
            )
        return list(seen.values())

    def get_unit(self, obj: User) -> dict[str, str] | None:
        """The zone (or office) the user is posted to; police divisions arrive with W6.1."""
        office = obj.posting_office
        if office is None:
            return None
        zone = office.op_zone
        named = zone if zone is not None else office
        return {
            "type": "OP_ZONE" if zone is not None else "OFFICE",
            "name_bn": named.name_bn,
            "name_en": named.name_en,
        }

    def get_all_scope_codes(self, obj: User) -> list[str]:
        access = effective_access(obj)
        return sorted(code for code, scopes in access.scopes.items() if ALL_SCOPE in scopes)


class _CaseInsensitiveChoice(serializers.ChoiceField):
    """Accepts 'bn' or 'BN'; stores the UPPER_SNAKE enum value (DATABASE.md §1)."""

    def to_internal_value(self, data: object) -> str:
        return super().to_internal_value(str(data).upper())


class MeWithStyleSerializer(MeSerializer):
    """``PATCH /iam/me/preferences/``: the account as ``/iam/me/`` gives it, with the chosen UI
    style (X12.1)."""

    class Meta(MeSerializer.Meta):
        fields = [*MeSerializer.Meta.fields, "ui_style"]
        read_only_fields = fields


class SavedPreferencesSerializer(serializers.ModelSerializer[User]):
    class Meta:
        model = User
        fields = ["preferred_language", "preferred_theme", "ui_style"]
        read_only_fields = fields


class PreferencesSerializer(serializers.Serializer[User]):
    preferred_language = _CaseInsensitiveChoice(choices=Language.choices, required=False)
    preferred_theme = _CaseInsensitiveChoice(choices=Theme.choices, required=False)
    ui_style = serializers.ChoiceField(choices=UI_STYLES, required=False, allow_blank=True)

    def validate(self, attrs: dict[str, str]) -> dict[str, str]:
        if not attrs:
            raise serializers.ValidationError(
                "Provide preferred_language, preferred_theme and/or ui_style."
            )
        return attrs


class CitizenCodeRequestSerializer(serializers.Serializer[None]):
    """Ask for a sign-up or password-reset code: a mobile number or an email address.

    X8.2: ``channel`` says where the code should go (SMS or e-mail). It is optional: without it
    the channel is taken from the contact itself (an address is an e-mail, a number is an SMS),
    which is how it always worked.
    """

    contact = serializers.CharField(max_length=254)
    purpose = serializers.ChoiceField(choices=["SIGNUP", "RESET"])
    lang = serializers.ChoiceField(choices=["bn", "en"], required=False, default="bn")
    channel = serializers.ChoiceField(choices=["SMS", "EMAIL"], required=False)


class CitizenCodeRulesSerializer(serializers.Serializer[None]):
    code_length = serializers.IntegerField()
    resend_seconds = serializers.IntegerField()
    valid_minutes = serializers.IntegerField()
    password_rule_bn = serializers.CharField()
    password_rule_en = serializers.CharField()


class CitizenSignupSerializer(serializers.Serializer[None]):
    contact = serializers.CharField(max_length=254)
    code = serializers.CharField(max_length=12)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)
    full_name_bn = serializers.CharField(max_length=150)
    full_name_en = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    # X8.2: where the code was sent (the citizen chose); the contact decides without it
    channel = serializers.ChoiceField(choices=["SMS", "EMAIL"], required=False)


class CitizenPasswordResetSerializer(serializers.Serializer[None]):
    contact = serializers.CharField(max_length=254)
    code = serializers.CharField(max_length=12)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)
    # X8.2: where the code was sent (the citizen chose); the contact decides without it
    channel = serializers.ChoiceField(choices=["SMS", "EMAIL"], required=False)


class SetPasswordLinkSerializer(serializers.Serializer[None]):
    token = serializers.CharField(max_length=100)
    password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)


class AddContactRequestSerializer(serializers.Serializer[None]):
    contact = serializers.CharField(max_length=254)
    lang = serializers.ChoiceField(choices=["bn", "en"], required=False, default="bn")


class AddContactConfirmSerializer(serializers.Serializer[None]):
    contact = serializers.CharField(max_length=254)
    code = serializers.CharField(max_length=12)


# ---------------------------------------------------------------- administration (P1.2)

from rest_framework import serializers as s  # noqa: E402

from .enums import OfficeType, ScopeType  # noqa: E402
from .models import (  # noqa: E402
    LoginEvent,
    Office,
    Organisation,
    Permission,
    Role,
    UserRole,
)
from .selectors import assignment_status  # noqa: E402


class OrganisationBriefSerializer(s.ModelSerializer[Organisation]):
    class Meta:
        model = Organisation
        fields = ["id", "code", "kind", "name_bn", "name_en"]
        read_only_fields = fields


class OrganisationSerializer(s.ModelSerializer[Organisation]):
    user_count = s.IntegerField(read_only=True, default=0)

    class Meta:
        model = Organisation
        fields = [
            "id",
            "code",
            "kind",
            "name_bn",
            "name_en",
            "header_text_bn",
            "header_text_en",
            "logo_file",
            "parent",
            "is_active",
            "user_count",
        ]
        read_only_fields = ["id", "user_count"]


class OrganisationUpdateSerializer(s.Serializer[Organisation]):
    name_bn = s.CharField(max_length=150, required=False)
    name_en = s.CharField(max_length=150, required=False)
    header_text_bn = s.CharField(max_length=200, required=False, allow_blank=True)
    header_text_en = s.CharField(max_length=200, required=False, allow_blank=True)
    logo_file = s.UUIDField(required=False, allow_null=True)
    is_active = s.BooleanField(required=False)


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
        fields = ["id", "code", "name_bn", "name_en", "rank", "is_active"]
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
    organisation = OrganisationBriefSerializer(read_only=True)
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
            "rank_bn",
            "rank_en",
            "organisation",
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


class StaffMobileField(s.CharField):
    """An officer's own number: messages go to it as SMS, so it is a mobile or empty (B-138)."""

    def to_internal_value(self, data: Any) -> str:
        try:
            number = normalise_mobile(super().to_internal_value(data))
        except ContactError as exc:
            raise s.ValidationError("CONTACT_INVALID", code="CONTACT_INVALID") from exc
        return local_mobile(number) if number else ""


class UserCreateSerializer(s.Serializer[User]):
    email = s.EmailField(max_length=254)
    full_name_bn = s.CharField(max_length=150)
    full_name_en = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    phone = StaffMobileField(max_length=20, required=False, allow_blank=True, default="")
    job_role = s.CharField(max_length=100, required=False, allow_blank=True, default="")
    designation_bn = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    designation_en = s.CharField(max_length=150, required=False, allow_blank=True, default="")
    rank_bn = s.CharField(max_length=100, required=False, allow_blank=True, default="")
    rank_en = s.CharField(max_length=100, required=False, allow_blank=True, default="")
    posting_office_id = s.UUIDField(required=False, allow_null=True, default=None)
    organisation_id = s.UUIDField(required=False, allow_null=True, default=None)
    roles = AssignmentInputSerializer(many=True, required=False, default=list)
    password_mode = s.ChoiceField(choices=["temporary", "email_link"], default="temporary")
    temporary_password = s.CharField(
        max_length=128, required=False, allow_blank=True, write_only=True, default=""
    )


class UserUpdateSerializer(s.Serializer[User]):
    full_name_bn = s.CharField(max_length=150, required=False)
    full_name_en = s.CharField(max_length=150, required=False, allow_blank=True)
    phone = StaffMobileField(max_length=20, required=False, allow_blank=True)
    job_role = s.CharField(max_length=100, required=False, allow_blank=True)
    designation_bn = s.CharField(max_length=150, required=False, allow_blank=True)
    designation_en = s.CharField(max_length=150, required=False, allow_blank=True)
    rank_bn = s.CharField(max_length=100, required=False, allow_blank=True)
    rank_en = s.CharField(max_length=100, required=False, allow_blank=True)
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
            "organisation_kind",
            "is_org_admin",
            "default_scope_type",
            "default_scope_ids",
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
    organisation_kind = s.ChoiceField(
        choices=["DSCC", "POLICE", "MANUFACTURER", "COMMITTEE", "SYSTEM"], required=False
    )
    copy_from = s.UUIDField(required=False, allow_null=True, default=None)
    # absent: a copy takes the source's permissions; present: exactly these (X10.1)
    permissions = s.ListField(child=s.CharField(max_length=80), required=False)
    # X10.1: the zones the role usually works in (pre-fill a new assignment)
    default_scope_type = s.ChoiceField(choices=ScopeType.choices, default=ScopeType.ALL)
    default_scope_ids = s.ListField(child=s.UUIDField(), required=False, default=list)


class RoleUpdateSerializer(s.Serializer[Role]):
    name_bn = s.CharField(max_length=150, required=False)
    name_en = s.CharField(max_length=150, required=False)
    description_bn = s.CharField(allow_blank=True, required=False)
    description_en = s.CharField(allow_blank=True, required=False)
    rank = s.IntegerField(min_value=0, max_value=100, required=False)
    is_active = s.BooleanField(required=False)
    default_scope_type = s.ChoiceField(choices=ScopeType.choices, required=False)
    default_scope_ids = s.ListField(child=s.UUIDField(), required=False)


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
