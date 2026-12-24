"""Shared helpers for the administration services (Keycloak calls, guard rails, access cache)."""

import logging
import re
import secrets
import string
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair

from .. import access, selectors
from ..enums import OrganisationKind, RoleKind, ScopeType
from ..exceptions import ServiceUnavailable
from ..keycloak_admin import KeycloakAdminError
from ..models import Organisation, Role, User, UserRole, organisation_kind_of, role_fits
from ..scoping import validate_ids

logger = logging.getLogger(__name__)

PROTECTED_ROLES = ("super_admin", "dscc_admin")
SELF_PERMISSIONS = frozenset({"user.manage", "role.manage"})
PASSWORD_MIN = 12
_SYMBOLS = "!@#$%^&*-_=+"


def keycloak[T](call: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    """Run a Keycloak admin call; any failure becomes a 503 without leaking details."""
    try:
        return call(*args, **kwargs)
    except KeycloakAdminError as exc:
        logger.warning(
            "keycloak %s failed (status %s)", getattr(call, "__name__", "call"), exc.status
        )
        raise ServiceUnavailable() from exc


def generate_temporary_password() -> str:
    """16 characters satisfying the realm policy (upper, lower, digit). Never stored or logged."""
    rng = secrets.SystemRandom()
    chars = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(_SYMBOLS),
    ]
    pool = string.ascii_letters + string.digits
    chars += [secrets.choice(pool) for _ in range(12)]
    rng.shuffle(chars)
    return "".join(chars)


def validate_password(password: str, email: str) -> None:
    ok = (
        len(password) >= PASSWORD_MIN
        and re.search(r"[A-Z]", password)
        and re.search(r"[a-z]", password)
        and re.search(r"\d", password)
        and password.lower() != email.split("@")[0].lower()
    )
    if not ok:
        raise BusinessRuleError.from_code("PASSWORD_POLICY")


@dataclass(frozen=True)
class AssignmentInput:
    role_id: Any
    scope_type: str = ScopeType.ALL
    scope_ids: Sequence[Any] = ()
    valid_from: date | None = None
    valid_to: date | None = None


def validate_scope(scope_type: str, scope_ids: Sequence[Any]) -> None:
    if scope_type not in ScopeType.values:
        raise BusinessRuleError.from_code("SCOPE_INVALID")
    if (scope_type == ScopeType.ALL) != (len(scope_ids) == 0):
        raise BusinessRuleError.from_code("SCOPE_INVALID")
    if scope_ids and not validate_ids(scope_type, scope_ids):
        raise BusinessRuleError.from_code("SCOPE_INVALID")


def assert_scope_within(actor: User, scope_type: str, scope_ids: Sequence[Any]) -> None:
    """A role assignment made or changed by ``actor`` stays inside the zones or offices where
    they hold ``user.manage`` themselves: nobody widens a scope, their own included."""
    if is_system_owner(actor):
        return
    held = selectors.effective_access(actor).scopes_for("user.manage")
    if selectors.ALL_SCOPE in held:
        return
    allowed = {i for scope in held if scope.type == scope_type for i in scope.ids}
    if scope_type == ScopeType.ALL or not {str(i) for i in scope_ids} <= allowed:
        raise BusinessRuleError.from_code("SCOPE_CEILING")


def assert_may_touch_account(actor: User, user: User) -> None:
    """A super administrator's password, set-password link and role assignment are handled only
    by a super administrator: otherwise whoever manages the organisation could take the account."""
    if actor.pk == user.pk or is_system_owner(actor):
        return
    if selectors.is_super_admin(user):
        raise BusinessRuleError.from_code("SUPER_ADMIN_ACCOUNT")


def validate_period(valid_from: date | None, valid_to: date | None) -> None:
    if valid_from and valid_to and valid_to < valid_from:
        raise BusinessRuleError.from_code("VALIDITY_INVALID")


def active_role(role_id: Any) -> Role:
    role = Role.objects.filter(pk=role_id, is_active=True).first()
    if role is None:
        raise BusinessRuleError.from_code("ROLE_NOT_FOUND")
    return role


def org_forbidden() -> BusinessRuleError:
    """HTTP 403: acting across organisations (an object of another organisation that the actor
    could not even list is a 404 at the API; this is for direct service calls)."""
    bn, en = message_pair("ORG_FORBIDDEN")
    return BusinessRuleError("ORG_FORBIDDEN", bn, en, status=403)


def is_system_owner(actor: User) -> bool:
    """Super admin: manages every organisation (W1.1)."""
    return selectors.is_super_admin(actor)


def can_manage_organisation(actor: User, organisation_id: Any) -> bool:
    """May ``actor`` create, edit or deactivate users of this organisation? The super admin
    across organisations; every other administrator inside their own, and the City
    Corporation's also in the Committee organisation (``selectors.shared_organisation_ids``)."""
    return (
        is_system_owner(actor)
        or (actor.organisation_id is not None and actor.organisation_id == organisation_id)
        or organisation_id in selectors.shared_organisation_ids(actor)
    )


def _holds_org_user_manage(actor: User) -> bool:
    return is_system_owner(actor) or selectors.effective_access(actor).has("org.user_manage")


def assert_can_manage_user(actor: User, user: User) -> None:
    """Acting on another account needs ``org.user_manage`` and the same organisation (the super
    admin: any). Your own account is always in your own organisation."""
    if actor.pk == user.pk:
        return
    if not can_manage_organisation(actor, user.organisation_id) or not _holds_org_user_manage(
        actor
    ):
        raise org_forbidden()


def staff_organisation(actor: User, organisation_id: Any = None) -> Organisation:
    """The organisation a new staff user joins: the actor's own unless the super admin names
    another. Only organisations that can have staff (not citizens, not the treasury)."""
    org = (
        Organisation.objects.filter(pk=organisation_id, is_active=True).first()
        if organisation_id not in (None, "")
        else actor.organisation
    )
    if org is None or org.kind in ("CITIZEN", "TREASURY"):
        raise BusinessRuleError.from_code("ORGANISATION_NOT_FOUND")
    if not can_manage_organisation(actor, org.pk) or not _holds_org_user_manage(actor):
        raise org_forbidden()
    return org


def assert_can_see_role(actor: User, role: Role) -> None:
    """Only the super admin reaches roles of any kind; an organisation admin those of their own
    organisation kind (a SYSTEM role is never theirs)."""
    if is_system_owner(actor):
        return
    kind = organisation_kind_of(actor)
    # manufacturer roles are shared by every manufacturer, so only the super admin edits them
    if role.organisation_kind in ("SYSTEM", "MANUFACTURER") or role.organisation_kind != kind:
        raise org_forbidden()


def assert_can_manage_role(actor: User, role: Role) -> None:
    """Edit a role: what ``assert_can_see_role`` allows, except that only the super admin edits
    the super admin and the DSCC admin roles (X10.1), so an administrator cannot widen their own
    role."""
    if is_system_owner(actor):
        return
    if role.code in PROTECTED_ROLES:
        raise org_forbidden()
    assert_can_see_role(actor, role)


def assert_permission_ceiling(actor: User, codes: Any) -> None:
    """An organisation admin cannot hand out permissions they do not hold themselves (the super
    admin holds all). A right held only through a committee seat has no scope (X3.4) and does not
    count: handing it on in an ordinary role would give it one (audit X3)."""
    if is_system_owner(actor):
        return
    access = selectors.effective_access(actor)
    held = {code for code in access.permissions if access.scopes_for(code)}
    missing = sorted(set(codes) - held)
    if missing:
        bn, en = message_pair("PERMISSION_CEILING")
        raise BusinessRuleError("PERMISSION_CEILING", bn, en, data={"codes": missing})


def assert_may_handle_role(actor: User, role: Role) -> None:
    """A committee role is given, changed and ended only by the super admin and the City
    Corporation's administrators (X3.4, ADR-X34), even though a police user may hold one."""
    if role.organisation_kind != RoleKind.COMMITTEE or is_system_owner(actor):
        return
    if organisation_kind_of(actor) != OrganisationKind.DSCC:
        raise org_forbidden()


def check_can_grant(actor: User, role: Role, target: User | Organisation | None = None) -> None:
    """May ``actor`` give ``role`` to ``target``? The role's kind must fit the target's
    organisation, and an organisation admin may only hand out roles of their own kind."""
    if role.code == "super_admin" and not selectors.is_super_admin(actor):
        raise ConflictError.from_code("SUPER_ADMIN_ONLY")
    assert_may_handle_role(actor, role)
    if target is not None:
        org = target.organisation if isinstance(target, User) else target
        if org is None or not role_fits(role.organisation_kind, org.kind):
            raise BusinessRuleError.from_code("ROLE_KIND_MISMATCH")
    if not is_system_owner(actor) and (
        actor.organisation is None
        or not role_fits(role.organisation_kind, actor.organisation.kind)
        or role.organisation_kind == "SYSTEM"
    ):
        raise org_forbidden()
    if not is_system_owner(actor):
        # the same ceiling as when editing a role: nobody hands out permissions they do not hold
        assert_permission_ceiling(
            actor, role.role_permissions.values_list("permission__code", flat=True)
        )


def bump_user(user_id: Any) -> None:
    """Invalidate a user's cached access now and again after commit (a concurrent request could
    otherwise re-cache the old state between the bump and the commit)."""
    access.bump_user_version(user_id)
    transaction.on_commit(lambda: access.bump_user_version(user_id))


def bump_all() -> None:
    access.bump_global_version()
    transaction.on_commit(access.bump_global_version)


def _valid_today() -> Q:
    today = timezone.localdate()
    return (Q(valid_from__isnull=True) | Q(valid_from__lte=today)) & (
        Q(valid_to__isnull=True) | Q(valid_to__gte=today)
    )


def assert_not_last_holder(
    *, role_code: str, excluding_user: Any = None, excluding_assignment: Any = None
) -> None:
    """Refuse a change that would leave a protected role without an active holder.

    Rows are locked (``select_for_update``) so two admins cannot each remove "the other" one.
    """
    holders = (
        UserRole.objects.select_for_update()
        .filter(role__code=role_code, role__is_active=True, user__is_active=True)
        .filter(_valid_today())
    )
    if excluding_user is not None:
        holders = holders.exclude(user=excluding_user)
    if excluding_assignment is not None:
        holders = holders.exclude(pk=excluding_assignment)
    if not list(holders.values_list("pk", flat=True)):
        raise ConflictError.from_code("LAST_ADMIN")


def protected_codes_held(user: Any, *, assignment: UserRole | None = None) -> list[str]:
    qs = UserRole.objects.filter(user=user, role__code__in=PROTECTED_ROLES).filter(_valid_today())
    if assignment is not None:
        qs = qs.filter(pk=assignment.pk)
    return sorted(set(qs.values_list("role__code", flat=True)))


def assert_no_self_lockout(actor: User, before: selectors.Access) -> None:
    """After a change (inside its transaction) the actor must still hold the management codes
    they held before; otherwise the whole change is rolled back."""
    needed = SELF_PERMISSIONS & before.permissions
    if needed and not needed <= selectors.fresh_access(actor).permissions:
        raise ConflictError.from_code("SELF_LOCKOUT")
