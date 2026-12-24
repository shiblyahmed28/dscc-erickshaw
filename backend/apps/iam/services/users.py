"""Staff user administration, backed by the Keycloak Admin API (docs/RBAC.md §7, ADR-003).

Keycloak holds the credentials and sessions; Django holds the profile and the authorisation.
Create runs Keycloak first and undoes it if the Django part fails. Passwords handed out by these
functions are returned once to the caller and never stored, logged or written to the audit log.
"""

import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core import audit, links
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError

from .. import keycloak_admin, selectors, super_admin
from ..enums import OrganisationKind, UserType
from ..models import Office, Role, User, UserRole
from . import _common as c
from ._common import AssignmentInput

logger = logging.getLogger(__name__)

SETUP_ACTIONS = ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]
MODE_TEMPORARY = "temporary"
MODE_EMAIL_LINK = "email_link"
COMPANY_ADMIN_ROLE = "manufacturer_admin"
PROFILE_FIELDS = (
    "full_name_bn",
    "full_name_en",
    "phone",
    "job_role",
    "designation_bn",
    "designation_en",
    "rank_bn",
    "rank_en",
)
AUDIT_FIELDS = (
    "email",
    "user_type",
    "is_active",
    "posting_office_id",
    "organisation_id",
    "keycloak_sub",
    *PROFILE_FIELDS,
)


@dataclass(frozen=True)
class UserResult:
    user: User
    temporary_password: str | None = None


def _kc_names(full_name_bn: str, full_name_en: str) -> str:
    return full_name_en or full_name_bn


def _snapshot_user(user: User) -> dict[str, Any]:
    return audit.snapshot(user, AUDIT_FIELDS)


def _snapshot_assignment(a: UserRole) -> dict[str, Any]:
    return {
        **audit.snapshot(
            a, ["user_id", "role_id", "scope_type", "scope_ids", "valid_from", "valid_to"]
        ),
        "role": a.role.code,
    }


def _staff(user: User) -> User:
    if user.user_type != UserType.STAFF:
        raise BusinessRuleError.from_code("USER_NOT_STAFF")
    return user


def _office(office_id: Any) -> Office | None:
    if office_id in (None, ""):
        return None
    office = Office.objects.filter(pk=office_id, is_active=True).first()
    if office is None:
        raise BusinessRuleError("OFFICE_NOT_FOUND", "অফিসটি পাওয়া যায়নি।", "Office not found.")
    return office


def _undo_keycloak_create(kc_id: str) -> None:
    try:
        keycloak_admin.delete_user(kc_id)
    except keycloak_admin.KeycloakAdminError:
        # nothing more can be done here; the orphan has no Django row and cannot log in to the app
        logger.error("could not remove the Keycloak user created for a failed create (%s)", kc_id)


def _send_setup_email(kc_id: str, actions: list[str]) -> None:
    c.keycloak(
        keycloak_admin.execute_actions_email,
        kc_id,
        actions,
        client_id=settings.KEYCLOAK_OFFICER_CLIENT_ID,
        redirect_uri=f"{links.officer_base()}/officer/",
    )


# ------------------------------------------------------------------ create / update


def create_staff_user(
    *,
    actor: User,
    email: str,
    full_name_bn: str,
    full_name_en: str = "",
    phone: str = "",
    job_role: str = "",
    designation_bn: str = "",
    designation_en: str = "",
    rank_bn: str = "",
    rank_en: str = "",
    posting_office_id: Any = None,
    organisation_id: Any = None,
    roles: list[AssignmentInput] | None = None,
    password_mode: str = MODE_TEMPORARY,
    temporary_password: str | None = None,
) -> UserResult:
    email = email.strip().lower()
    roles = roles or []
    if User.objects.filter(email__iexact=email).exists():
        raise ConflictError.from_code("USER_EMAIL_EXISTS")
    office = _office(posting_office_id)
    organisation = c.staff_organisation(actor, organisation_id)
    prepared = []
    for item in roles:  # validate everything before touching Keycloak
        role = c.active_role(item.role_id)
        c.check_can_grant(actor, role, organisation)
        c.validate_scope(item.scope_type, item.scope_ids)
        c.assert_scope_within(actor, item.scope_type, item.scope_ids)
        c.validate_period(item.valid_from, item.valid_to)
        prepared.append((role, item))
    if password_mode not in (MODE_TEMPORARY, MODE_EMAIL_LINK):
        raise BusinessRuleError("VALIDATION", "পাসওয়ার্ড পদ্ধতি সঠিক নয়।", "Invalid password mode.")
    password: str | None = None
    if password_mode == MODE_TEMPORARY:
        password = temporary_password or c.generate_temporary_password()
        if temporary_password:
            c.validate_password(temporary_password, email)

    if c.keycloak(keycloak_admin.find_user_by_email, email) is not None:
        raise ConflictError.from_code("USER_EMAIL_EXISTS")
    kc_id = c.keycloak(
        keycloak_admin.create_user,
        email=email,
        first_name=_kc_names(full_name_bn, full_name_en),
        enabled=True,
        email_verified=True,
        required_actions=SETUP_ACTIONS,
        temporary_password=password,
    )
    try:
        if password_mode == MODE_EMAIL_LINK:
            _send_setup_email(kc_id, SETUP_ACTIONS)
        with transaction.atomic():
            user = User(
                email=email,
                keycloak_sub=kc_id,
                user_type=UserType.STAFF,
                full_name_bn=full_name_bn,
                full_name_en=full_name_en,
                phone=phone,
                job_role=job_role,
                designation_bn=designation_bn,
                designation_en=designation_en,
                rank_bn=rank_bn,
                rank_en=rank_en,
                posting_office=office,
                organisation=organisation,
            )
            user.set_unusable_password()
            user.save()
            assignments = [_add_assignment(actor, user, role, item) for role, item in prepared]
            audit.record(
                actor=actor,
                action=AuditAction.CREATE,
                entity="iam.user",
                entity_id=user.pk,
                after={
                    **_snapshot_user(user),
                    "roles": [_snapshot_assignment(a) for a in assignments],
                    "password_mode": password_mode,
                },
            )
    except Exception:
        _undo_keycloak_create(kc_id)
        raise
    return UserResult(user, password if password_mode == MODE_TEMPORARY else None)


def login_exists(email: str) -> bool:
    """Whether the address already signs in, here or at Keycloak."""
    email = email.strip().lower()
    if User.objects.filter(email__iexact=email).exists():
        return True
    return c.keycloak(keycloak_admin.find_user_by_email, email) is not None


def create_company_admin(
    *, actor: User | None, organisation: Any, email: str, full_name: str, phone: str = ""
) -> User:
    """X5.2: the first login of a company that has just been licensed.

    Whoever issues the licence holds no ``user.manage`` over manufacturer organisations (and the
    automatic issue has no actor), so this narrow path stands in for ``check_can_grant``: only the
    ``manufacturer_admin`` role, only for a manufacturer organisation that has no user yet. The
    account sets its password and TOTP from the e-mailed link; no password exists here. Call it
    last in the caller's transaction: a failure after it would leave the Keycloak account behind.
    """
    email = email.strip().lower()
    if organisation.kind != OrganisationKind.MANUFACTURER or organisation.users.exists():
        raise c.org_forbidden()
    role = Role.objects.filter(code=COMPANY_ADMIN_ROLE, is_active=True).first()
    if role is None:
        raise BusinessRuleError.from_code("ROLE_NOT_FOUND")
    if User.objects.filter(email__iexact=email).exists():
        raise ConflictError.from_code("USER_EMAIL_EXISTS")
    if c.keycloak(keycloak_admin.find_user_by_email, email) is not None:
        raise ConflictError.from_code("USER_EMAIL_EXISTS")
    kc_id = c.keycloak(
        keycloak_admin.create_user,
        email=email,
        first_name=full_name,
        enabled=True,
        email_verified=True,
        required_actions=SETUP_ACTIONS,
        temporary_password=None,
    )
    try:
        with transaction.atomic():
            user = User(
                email=email,
                keycloak_sub=kc_id,
                user_type=UserType.STAFF,
                full_name_bn=full_name,
                full_name_en=full_name,
                phone=phone,
                organisation=organisation,
            )
            user.set_unusable_password()
            user.save()
            assignment = _add_assignment(actor, user, role, AssignmentInput(role_id=role.pk))
            audit.record(
                actor=actor,
                action=AuditAction.CREATE,
                entity="iam.user",
                entity_id=user.pk,
                after={
                    **_snapshot_user(user),
                    "roles": [_snapshot_assignment(assignment)],
                    "password_mode": MODE_EMAIL_LINK,
                },
            )
            _send_setup_email(kc_id, SETUP_ACTIONS)
    except Exception:
        _undo_keycloak_create(kc_id)
        raise
    return user


_UNSET: Any = object()


def update_user(*, actor: User, user: User, changes: dict[str, Any]) -> User:
    """Change profile fields and the posting office (``changes`` holds only what was sent)."""
    _staff(user)
    c.assert_can_manage_user(actor, user)
    allowed = {*PROFILE_FIELDS, "posting_office_id"}
    unknown = set(changes) - allowed
    if unknown:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        before = _snapshot_user(user)
        if "posting_office_id" in changes:
            user.posting_office = _office(changes["posting_office_id"])
        for field in PROFILE_FIELDS:
            if field in changes:
                setattr(user, field, changes[field])
        user.save()
        if {"full_name_bn", "full_name_en"} & set(changes) and user.keycloak_sub:
            c.keycloak(
                keycloak_admin.update_user,
                user.keycloak_sub,
                first_name=_kc_names(user.full_name_bn, user.full_name_en),
            )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=user.pk,
            before=before,
            after=_snapshot_user(user),
        )
    return user


# ------------------------------------------------------------------ enable / disable


def set_active(*, actor: User, user: User, active: bool, reason: str = "") -> User:
    _staff(user)
    c.assert_can_manage_user(actor, user)
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=user.pk)
        if not active:
            if super_admin.is_designated(user):
                raise ConflictError.from_code("SUPER_ADMIN_PROTECTED")
            if user.pk == actor.pk:
                raise ConflictError.from_code("SELF_DISABLE")
            for code in c.protected_codes_held(user):
                c.assert_not_last_holder(role_code=code, excluding_user=user)
        before = _snapshot_user(user)
        user.is_active = active
        user.save(update_fields=["is_active", "updated_at"])
        if user.keycloak_sub:
            c.keycloak(keycloak_admin.set_enabled, user.keycloak_sub, active)
            if not active:
                c.keycloak(keycloak_admin.logout_user, user.keycloak_sub)  # end live sessions
        c.bump_user(user.pk)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.user",
            entity_id=user.pk,
            before=before,
            after={
                **_snapshot_user(user),
                "action": "enable" if active else "disable",
                "reason": reason,
            },
        )
    return user


# ------------------------------------------------------------------ passwords


def reset_password(
    *, actor: User, user: User, mode: str = MODE_TEMPORARY, temporary_password: str | None = None
) -> str | None:
    """Temporary password (returned once) or an emailed set-password link."""
    _staff(user)
    c.assert_can_manage_user(actor, user)
    c.assert_may_touch_account(actor, user)
    if not user.keycloak_sub:
        raise BusinessRuleError(
            "USER_NOT_LINKED",
            "অ্যাকাউন্টটি লগইন সেবার সাথে যুক্ত নয়।",
            "The account is not linked to the login service.",
        )
    result: str | None = None
    if mode == MODE_TEMPORARY:
        result = temporary_password or c.generate_temporary_password()
        if temporary_password:
            c.validate_password(temporary_password, user.email)
        c.keycloak(keycloak_admin.reset_password, user.keycloak_sub, result, temporary=True)
    elif mode == MODE_EMAIL_LINK:
        _send_setup_email(user.keycloak_sub, ["UPDATE_PASSWORD"])
    else:
        raise BusinessRuleError("VALIDATION", "পাসওয়ার্ড পদ্ধতি সঠিক নয়।", "Invalid password mode.")
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="iam.user",
        entity_id=user.pk,
        after={"action": "reset_password", "mode": mode},
    )
    return result


def resend_setup(*, actor: User, user: User) -> None:
    _staff(user)
    c.assert_can_manage_user(actor, user)
    c.assert_may_touch_account(actor, user)
    if not user.keycloak_sub:
        raise BusinessRuleError(
            "USER_NOT_LINKED",
            "অ্যাকাউন্টটি লগইন সেবার সাথে যুক্ত নয়।",
            "The account is not linked to the login service.",
        )
    _send_setup_email(user.keycloak_sub, SETUP_ACTIONS)
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="iam.user",
        entity_id=user.pk,
        after={"action": "resend_setup"},
    )


# ------------------------------------------------------------------ role assignments


def _add_assignment(actor: User | None, user: User, role: Any, item: AssignmentInput) -> UserRole:
    assignment = UserRole(
        user=user,
        role=role,
        scope_type=item.scope_type,
        scope_ids=[str(i) for i in item.scope_ids],
        valid_from=item.valid_from,
        valid_to=item.valid_to,
        granted_by=actor,
    )
    assignment.stamp(actor)
    assignment.save()
    c.bump_user(user.pk)
    return assignment


def add_assignment(*, actor: User, user: User, item: AssignmentInput) -> UserRole:
    _staff(user)
    c.assert_can_manage_user(actor, user)
    role = c.active_role(item.role_id)
    c.check_can_grant(actor, role, user)
    c.validate_scope(item.scope_type, item.scope_ids)
    c.assert_scope_within(actor, item.scope_type, item.scope_ids)
    c.validate_period(item.valid_from, item.valid_to)
    with transaction.atomic():
        assignment = _add_assignment(actor, user, role, item)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="iam.user_role",
            entity_id=assignment.pk,
            after=_snapshot_assignment(assignment),
        )
    return assignment


def update_assignment(*, actor: User, assignment: UserRole, changes: dict[str, Any]) -> UserRole:
    c.assert_can_manage_user(actor, assignment.user)
    c.assert_may_handle_role(actor, assignment.role)
    allowed = {"scope_type", "scope_ids", "valid_from", "valid_to"}
    if set(changes) - allowed:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    scope_type = changes.get("scope_type", assignment.scope_type)
    scope_ids = changes.get("scope_ids", assignment.scope_ids)
    valid_from = changes.get("valid_from", assignment.valid_from)
    valid_to = changes.get("valid_to", assignment.valid_to)
    c.check_can_grant(actor, assignment.role, assignment.user)
    c.validate_scope(scope_type, scope_ids)
    c.assert_scope_within(actor, scope_type, scope_ids)
    c.validate_period(valid_from, valid_to)
    with transaction.atomic():
        assignment = (
            UserRole.objects.select_for_update()
            .select_related("role", "user")
            .get(pk=assignment.pk)
        )
        if assignment.role.code == super_admin.SUPER_ADMIN_ROLE and super_admin.is_designated(
            assignment.user
        ):
            raise ConflictError.from_code("SUPER_ADMIN_PROTECTED")
        before_access = selectors.effective_access(actor)
        before = _snapshot_assignment(assignment)
        assignment.scope_type = scope_type
        assignment.scope_ids = [str(i) for i in scope_ids]
        assignment.valid_from, assignment.valid_to = valid_from, valid_to
        assignment.stamp(actor)
        assignment.save()
        today = timezone.localdate()
        inactive_now = (valid_to is not None and valid_to < today) or (
            valid_from is not None and valid_from > today
        )
        if assignment.role.code in c.PROTECTED_ROLES and inactive_now:
            # a period that no longer covers today switches the role off: last-holder rule applies
            c.assert_not_last_holder(
                role_code=assignment.role.code, excluding_assignment=assignment.pk
            )
        c.bump_user(assignment.user_id)
        if assignment.user_id == actor.pk:
            c.assert_no_self_lockout(actor, before_access)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="iam.user_role",
            entity_id=assignment.pk,
            before=before,
            after=_snapshot_assignment(assignment),
        )
    return assignment


def remove_assignment(*, actor: User, assignment: UserRole) -> UserRole:
    """End an assignment (history is never deleted: its period is closed yesterday)."""
    c.assert_can_manage_user(actor, assignment.user)
    c.assert_may_handle_role(actor, assignment.role)
    c.assert_may_touch_account(actor, assignment.user)
    yesterday = timezone.localdate() - timedelta(days=1)
    with transaction.atomic():
        assignment = (
            UserRole.objects.select_for_update()
            .select_related("role", "user")
            .get(pk=assignment.pk)
        )
        if assignment.role.code == super_admin.SUPER_ADMIN_ROLE and super_admin.is_designated(
            assignment.user
        ):
            raise ConflictError.from_code("SUPER_ADMIN_PROTECTED")
        before_access = selectors.effective_access(actor)
        for code in c.protected_codes_held(assignment.user, assignment=assignment):
            c.assert_not_last_holder(role_code=code, excluding_assignment=assignment.pk)
        before = _snapshot_assignment(assignment)
        assignment.valid_to = yesterday
        if assignment.valid_from is None or assignment.valid_from > yesterday:
            assignment.valid_from = yesterday  # it never took effect
        assignment.stamp(actor)
        assignment.save()
        c.bump_user(assignment.user_id)
        if assignment.user_id == actor.pk:
            c.assert_no_self_lockout(actor, before_access)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="iam.user_role",
            entity_id=assignment.pk,
            before=before,
            after={**_snapshot_assignment(assignment), "action": "end"},
        )
    return assignment


__all__ = [
    "AssignmentInput",
    "UserResult",
    "add_assignment",
    "create_staff_user",
    "remove_assignment",
    "resend_setup",
    "reset_password",
    "set_active",
    "update_assignment",
    "update_user",
]
