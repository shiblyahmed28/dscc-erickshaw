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

from .. import access, selectors
from ..enums import ScopeType
from ..exceptions import ServiceUnavailable
from ..keycloak_admin import KeycloakAdminError
from ..models import Role, User, UserRole
from ..scoping import validate_ids

logger = logging.getLogger(__name__)

PROTECTED_ROLES = ("super_admin", "admin")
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


def validate_period(valid_from: date | None, valid_to: date | None) -> None:
    if valid_from and valid_to and valid_to < valid_from:
        raise BusinessRuleError.from_code("VALIDITY_INVALID")


def active_role(role_id: Any) -> Role:
    role = Role.objects.filter(pk=role_id, is_active=True).first()
    if role is None:
        raise BusinessRuleError.from_code("ROLE_NOT_FOUND")
    return role


def check_can_grant(actor: User, role: Role) -> None:
    if role.code == "super_admin" and not selectors.is_super_admin(actor):
        raise ConflictError.from_code("SUPER_ADMIN_ONLY")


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
