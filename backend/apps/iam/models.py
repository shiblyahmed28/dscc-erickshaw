"""Identity & access: users, offices, roles, permissions, scopes, Keycloak sync."""

import uuid
from typing import Any, ClassVar

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import F, Q
from django.utils.translation import get_language

from apps.core.models import BaseModel, MasterModel

from .enums import (
    Language,
    LoginResult,
    LoginSource,
    OfficeType,
    OrganisationKind,
    OtpChannel,
    OtpPurpose,
    PermissionKind,
    RoleKind,
    ScopeType,
    Theme,
    UserType,
)


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def _create(self, email: str, password: str | None, **extra: Any) -> User:
        if not email:
            raise ValueError("An email address is required")
        user = self.model(email=self.normalize_email(email), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> User:
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra: Any) -> User:
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("user_type", UserType.STAFF)
        if not extra["is_staff"] or not extra["is_superuser"]:
            raise ValueError("Superuser must have is_staff=True and is_superuser=True")
        return self._create(email, password, **extra)


class Organisation(MasterModel):
    """An organisation users belong to (REVISION_W §1, ADR-W-001): DSCC, Bangladesh Police,
    the Government treasury (payee only), one per manufacturer, and the citizens. Branding and
    the header text come from here."""

    code = models.CharField(max_length=40, unique=True)
    kind = models.CharField(max_length=14, choices=OrganisationKind.choices)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    logo_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    header_text_bn = models.CharField(max_length=200, blank=True)
    header_text_en = models.CharField(max_length=200, blank=True)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )

    class Meta:
        ordering = ["kind", "code"]
        indexes = [models.Index(fields=["kind"], name="iam_org_kind_idx")]

    def __str__(self) -> str:
        return self.code


class Office(MasterModel):
    """A DSCC office (HQ, zonal, ward, counter, inspection). Zone links arrive in P1.3."""

    code = models.CharField(max_length=30, unique=True)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    office_type = models.CharField(max_length=12, choices=OfficeType.choices)
    address_bn = models.TextField(blank=True)
    address_en = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    # zone links (string references: iam never imports geo)
    op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="offices"
    )
    admin_zone = models.ForeignKey(
        "geo.AdminZone", null=True, blank=True, on_delete=models.PROTECT, related_name="offices"
    )
    is_sample = models.BooleanField(default=False)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.name_en


class User(AbstractBaseUser, PermissionsMixin):
    """Application user (AUTH_USER_MODEL), table ``iam_user`` (DATABASE.md §4).

    Keycloak authenticates; Django authorises (ADR-003). Django's built-in ``Permission`` and
    ``Group`` tables are NOT used for application RBAC; ``is_staff``/``is_superuser`` only gate
    the Django admin. ``person`` / ``person_link_verified`` link an account to its person (P2.1).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    keycloak_sub = models.CharField(max_length=64, unique=True, null=True, blank=True)
    user_type = models.CharField(max_length=10, choices=UserType.choices, default=UserType.STAFF)
    email = models.EmailField(max_length=254, unique=True)
    phone = models.CharField(max_length=20, blank=True)
    full_name_bn = models.CharField(max_length=150, blank=True)
    full_name_en = models.CharField(max_length=150, blank=True)
    job_role = models.CharField(max_length=100, blank=True)
    designation_bn = models.CharField(max_length=150, blank=True)
    designation_en = models.CharField(max_length=150, blank=True)
    preferred_language = models.CharField(
        max_length=2, choices=Language.choices, default=Language.BN
    )
    preferred_theme = models.CharField(max_length=5, choices=Theme.choices, default=Theme.DSCC)
    # X12.1: the UI style the user chose; empty means the default of the Appearance settings
    ui_style = models.CharField(max_length=10, blank=True, default="")
    posting_office = models.ForeignKey(
        Office, null=True, blank=True, on_delete=models.PROTECT, related_name="staff"
    )
    # W1.1: every user belongs to one organisation (citizens to CITIZEN). ``save`` fills in the
    # default of the user type (DSCC for staff) when none is given.
    organisation = models.ForeignKey(
        "Organisation", on_delete=models.PROTECT, related_name="users", null=True, blank=True
    )
    rank_bn = models.CharField(max_length=100, blank=True)  # the real rank, e.g. "ইন্সপেক্টর"
    rank_en = models.CharField(max_length=100, blank=True)
    # string reference: iam never imports person (layering). Set for citizen accounts (P3.1) and
    # staff who are also owners/drivers; verified by NID match, never trusted from the client.
    person = models.OneToOneField(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="user"
    )
    person_link_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        ordering = ["email"]
        constraints = [
            models.CheckConstraint(
                condition=Q(organisation__isnull=False), name="iam_user_has_organisation"
            ),
            # W2.1: one citizen account per mobile number (staff phones are free text)
            models.UniqueConstraint(
                fields=["phone"],
                condition=Q(user_type="CITIZEN") & ~Q(phone=""),
                name="iam_user_citizen_phone_unique",
            ),
        ]

    def __str__(self) -> str:
        return self.email

    @property
    def shown_name(self) -> str:
        """The name in the language of the request, the other one when it is missing; never the
        email address. For a field that carries one name, not a ``_bn``/``_en`` pair."""
        first, second = self.full_name_bn, self.full_name_en
        if (get_language() or "bn").startswith("en"):
            first, second = second, first
        return first or second

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.organisation_id is None:
            self.organisation = default_organisation(self.user_type)
            update_fields = kwargs.get("update_fields")
            if update_fields is not None and "organisation" not in update_fields:
                kwargs["update_fields"] = [*update_fields, "organisation"]
        super().save(*args, **kwargs)


# who may sit on a licence committee (REVISION_X §8.1)
COMMITTEE_SEAT_KINDS = (OrganisationKind.COMMITTEE, OrganisationKind.DSCC, OrganisationKind.POLICE)


def role_fits(role_kind: str, org_kind: str) -> bool:
    """May a role of ``role_kind`` be held by a user of an organisation of ``org_kind``? SYSTEM
    roles (super admin) belong to the system owner, DSCC. A COMMITTEE role is a seat on a
    committee, which DSCC and Police users may take too (X3.4, ADR-X34). Mirrors the database
    trigger."""
    if role_kind == RoleKind.COMMITTEE:
        return org_kind in COMMITTEE_SEAT_KINDS
    return role_kind == org_kind or (
        role_kind == RoleKind.SYSTEM and org_kind == OrganisationKind.DSCC
    )


def organisation_kind_of(user: Any) -> str | None:
    """The kind of the user's organisation, or None for a user without one."""
    org = getattr(user, "organisation", None)
    return org.kind if org is not None else None


def organisation_of_kind(kind: str) -> Organisation:
    """The single organisation of a kind that has exactly one (DSCC, POLICE, TREASURY, COMMITTEE,
    CITIZEN);
    created if missing. Manufacturers have one organisation each: pass it explicitly."""
    names = {
        "DSCC": ("ঢাকা দক্ষিণ সিটি কর্পোরেশন", "Dhaka South City Corporation"),
        "POLICE": ("বাংলাদেশ পুলিশ (ট্রাফিক)", "Bangladesh Police (Traffic)"),
        "TREASURY": ("সরকারি কোষাগার", "Government treasury"),
        "COMMITTEE": ("কমিটি", "Committee"),
        "CITIZEN": ("নাগরিক", "Citizens"),
    }
    bn, en = names[kind]
    org, _ = Organisation.objects.get_or_create(
        code=kind, defaults={"kind": kind, "name_bn": bn, "name_en": en}
    )
    return org


def default_organisation(user_type: str) -> Organisation:
    """The organisation a user gets when none is given: DSCC for staff, CITIZEN for citizens.
    Created on first use so a fresh database and the tests never lack it."""
    return organisation_of_kind(
        OrganisationKind.CITIZEN if user_type == UserType.CITIZEN else OrganisationKind.DSCC
    )


class LoginEvent(models.Model):
    """Append-only login history synced from Keycloak events (DATABASE.md §4 `iam_login_event`).

    Keycloak events carry no id, so `kc_event_id` is a SHA-256 over the event's identifying
    fields; it makes the periodic sync idempotent.
    """

    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    at = models.DateTimeField()
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    result = models.CharField(max_length=12, choices=LoginResult.choices)
    source = models.CharField(
        max_length=16, choices=LoginSource.choices, default=LoginSource.KEYCLOAK_EVENT
    )
    kc_event_id = models.CharField(max_length=64, unique=True, null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "at"]), models.Index(fields=["at"])]
        ordering = ["-at"]

    def __str__(self) -> str:
        return f"{self.at:%Y-%m-%d %H:%M} {self.result} {self.user_id or '-'}"


class Otp(models.Model):
    """A one-time code or link token sent to a citizen contact (W2.1, DATABASE.md §4 ``iam_otp``).

    Only hashes are stored: the target (so a code can be found without keeping the mobile number
    or email here) and the code itself. A row is used once: ``consumed_at`` closes it; rows are
    never deleted (they are the rate-limit and audit trail)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purpose = models.CharField(max_length=12, choices=OtpPurpose.choices)
    channel = models.CharField(max_length=5, choices=OtpChannel.choices)
    target_hash = models.CharField(max_length=64)
    target_hint = models.CharField(max_length=254, blank=True)  # the contact, in full (ADR-X01)
    code_hash = models.CharField(max_length=64)
    user = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    ip = models.GenericIPAddressField(null=True, blank=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["target_hash", "created_at"], name="iam_otp_target"),
            models.Index(fields=["ip", "created_at"], name="iam_otp_ip"),
        ]
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.purpose} {self.target_hint}"


class Role(MasterModel):
    """A named bundle of permissions (docs/RBAC.md §4). System roles keep their code forever."""

    code = models.CharField(max_length=50, unique=True)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    description_bn = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    rank = models.SmallIntegerField(default=0)
    is_system = models.BooleanField(default=False)
    # W1.1: a role can only be granted to users of its kind (service check + database trigger)
    organisation_kind = models.CharField(
        max_length=14, choices=RoleKind.choices, default=RoleKind.DSCC
    )
    is_org_admin = models.BooleanField(default=False)  # may manage the users of its organisation
    # X10.1 (ADR-X82): the zones a role usually works in. Only a default that pre-fills a new
    # assignment; what a user may reach is always the assignment's own scope (UserRole)
    default_scope_type = models.CharField(
        max_length=16, choices=ScopeType.choices, default=ScopeType.ALL
    )
    default_scope_ids = ArrayField(models.UUIDField(), default=list, blank=True)
    permissions: models.ManyToManyField[Permission, RolePermission] = models.ManyToManyField(
        "Permission", through="RolePermission", related_name="roles"
    )

    class Meta:
        ordering = ["-rank", "code"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(default_scope_type=ScopeType.ALL, default_scope_ids__len=0)
                    | (~Q(default_scope_type=ScopeType.ALL) & Q(default_scope_ids__len__gte=1))
                ),
                name="iam_role_default_scope_consistent",
            ),
        ]

    def __str__(self) -> str:
        return self.code


class Permission(BaseModel):
    """One entry of the catalogue in ``apps/iam/registry.py``; never deleted, only deactivated."""

    code = models.CharField(max_length=80, unique=True)
    module = models.CharField(max_length=40)
    kind = models.CharField(max_length=8, choices=PermissionKind.choices)
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    description_bn = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["module", "kind", "code"]

    def __str__(self) -> str:
        return self.code


class RolePermission(BaseModel):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_permissions")
    permission = models.ForeignKey(
        Permission, on_delete=models.PROTECT, related_name="role_permissions"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "permission"], name="iam_role_permission_uniq")
        ]


class UserRole(BaseModel):
    """A role granted to a user with a scope and an optional validity period."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="role_assignments")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="assignments")
    scope_type = models.CharField(max_length=16, choices=ScopeType.choices, default=ScopeType.ALL)
    scope_ids = ArrayField(models.UUIDField(), default=list, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    granted_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user"]), models.Index(fields=["role"])]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(scope_type=ScopeType.ALL, scope_ids__len=0)
                    | (~Q(scope_type=ScopeType.ALL) & Q(scope_ids__len__gte=1))
                ),
                name="iam_user_role_scope_consistent",
            ),
            models.CheckConstraint(
                condition=Q(valid_to__isnull=True)
                | Q(valid_from__isnull=True)
                | Q(valid_to__gte=F("valid_from")),
                name="iam_user_role_valid_period",
            ),
        ]


class StaffProfile(BaseModel):
    """The staff member's profile (R2.1, 1:1 with a STAFF user). Name, mobile, email, designation
    and office stay on ``iam_user``; this holds the rest. Self-service may change only the
    contact, address, emergency contact and photo; everything else needs ``staff.manage_profiles``
    (the signature is admin-only: it prints on legal documents)."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="staff_profile")
    employee_id = models.CharField(max_length=30, blank=True)
    joining_date = models.DateField(null=True, blank=True)
    blood_group = models.CharField(max_length=3, blank=True)
    emergency_contact_name = models.CharField(max_length=150, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    photo_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    signature_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    # optional NID, protected exactly like a person's (hard rule 2)
    nid_encrypted = models.BinaryField(null=True, blank=True)
    nid_hash = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001
    nid_last4 = models.CharField(max_length=4, blank=True, default="")
    # structured present address (R1.3); strings/FKs only, resolved by geo.address
    present_area = models.ForeignKey(
        "geo.Area", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    present_area_other_text = models.CharField(max_length=150, blank=True)
    present_ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    present_ward_overridden = models.BooleanField(default=False)
    present_op_zone = models.ForeignKey(
        "geo.OpZone", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    present_address_line = models.CharField(max_length=200, blank=True)
    present_address = models.TextField(blank=True)  # the computed display string

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["employee_id"],
                condition=~Q(employee_id=""),
                name="iam_staffprofile_employee_id_unique",
            ),
            models.UniqueConstraint(
                fields=["nid_hash"],
                condition=Q(nid_hash__isnull=False),
                name="iam_staffprofile_nid_hash_unique",
            ),
        ]

    def __str__(self) -> str:
        return f"profile of {self.user_id}"


class Posting(BaseModel):
    """One posting of a staff member (history is append/close-period only, hard rule 6)."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="postings")
    office = models.ForeignKey(Office, on_delete=models.PROTECT, related_name="+")
    designation_bn = models.CharField(max_length=150, blank=True)
    designation_en = models.CharField(max_length=150, blank=True)
    from_date = models.DateField()
    to_date = models.DateField(null=True, blank=True)
    order_no = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-from_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(to_date__isnull=True) | Q(to_date__gte=F("from_date")),
                name="iam_posting_period_valid",
            )
        ]
