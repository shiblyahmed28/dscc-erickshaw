"""Effective access: which permissions a user holds today and on which scopes (docs/RBAC.md §1).

``effective_access`` is cached for 60 s under a key that carries per-user and global versions
(``apps.iam.access``), so services that change roles or assignments invalidate it immediately.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from . import access
from .enums import OrganisationKind, RoleKind, ScopeType, UserType
from .models import (
    Organisation,
    Permission,
    RolePermission,
    UserRole,
    organisation_kind_of,
)

CACHE_SECONDS = 60
SUPER_ADMIN = "super_admin"


@dataclass(frozen=True)
class Scope:
    """One grant of a permission: all of DSCC, or a set of zone/ward/office ids of one type."""

    type: str
    ids: frozenset[str] = frozenset()

    def as_dict(self) -> dict[str, Any]:
        return {"type": self.type, "ids": sorted(self.ids)}


ALL_SCOPE = Scope(ScopeType.ALL)


@dataclass(frozen=True)
class Access:
    permissions: frozenset[str] = frozenset()
    scopes: dict[str, tuple[Scope, ...]] = field(default_factory=dict)

    def has(self, code: str) -> bool:
        return code in self.permissions

    def scopes_for(self, code: str) -> tuple[Scope, ...]:
        return self.scopes.get(code, ())

    def is_all(self, code: str) -> bool:
        return ALL_SCOPE in self.scopes_for(code)


EMPTY = Access()


def _valid_today(today: date) -> Q:
    return (Q(valid_from__isnull=True) | Q(valid_from__lte=today)) & (
        Q(valid_to__isnull=True) | Q(valid_to__gte=today)
    )


def _compute(user: Any, today: date, *, exclude_assignment: Any = None) -> Access:
    assignments: list[dict[str, Any]] = [
        dict(row)
        for row in UserRole.objects.filter(user=user, role__is_active=True)
        .filter(_valid_today(today))
        .exclude(pk=exclude_assignment)
        .values("id", "role_id", "role__code", "role__organisation_kind", "scope_type", "scope_ids")
    ]
    if not assignments:
        return EMPTY
    if any(a["role__code"] == SUPER_ADMIN for a in assignments):
        codes = frozenset(Permission.objects.filter(is_active=True).values_list("code", flat=True))
        return Access(codes, {c: (ALL_SCOPE,) for c in codes})

    by_role: dict[Any, list[dict[str, Any]]] = {}
    for a in assignments:
        by_role.setdefault(a["role_id"], []).append(a)
    grants = RolePermission.objects.filter(
        role_id__in=by_role, permission__is_active=True
    ).values_list("role_id", "permission__code")

    collected: dict[str, dict[str, set[str] | None]] = {}  # code -> type -> ids (None = ALL)
    for role_id, code in grants:
        per_type = collected.setdefault(code, {})
        # X3.4 (ADR-X34): a committee seat gives the right, never a reach over the city's records:
        # what its holder may open comes from the committee itself (rounds, visits)
        if by_role[role_id][0]["role__organisation_kind"] == RoleKind.COMMITTEE:
            continue
        for a in by_role[role_id]:
            if a["scope_type"] == ScopeType.ALL:
                per_type[ScopeType.ALL] = None
            else:
                ids = per_type.setdefault(a["scope_type"], set())
                if ids is not None:
                    ids.update(str(i) for i in a["scope_ids"])
    scopes: dict[str, tuple[Scope, ...]] = {}
    for code, per_type in collected.items():
        if ScopeType.ALL in per_type:  # ALL dominates every narrower scope
            scopes[code] = (ALL_SCOPE,)
        else:
            scopes[code] = tuple(
                Scope(t, frozenset(ids or ())) for t, ids in sorted(per_type.items())
            )
    return Access(frozenset(collected), scopes)


def effective_access(user: Any, *, today: date | None = None) -> Access:
    """Permissions and scopes of ``user`` today. Anonymous, inactive and citizen users get none."""
    if (
        not getattr(user, "is_authenticated", False)
        or not getattr(user, "is_active", False)
        or getattr(user, "user_type", None) != UserType.STAFF
    ):
        return EMPTY
    if today is not None:  # an explicit date is for tests and reports: never cached
        return _compute(user, today)
    key = access.cache_key(user.pk)
    cached = cache.get(key)
    if cached is None:
        cached = _compute(user, timezone.localdate())
        cache.set(key, cached, CACHE_SECONDS)
    return cached


def has_permission(user: Any, code: str) -> bool:
    return effective_access(user).has(code)


def access_without(user: Any, assignment_id: Any, *, today: date | None = None) -> Access:
    """What ``user`` would hold if one assignment were removed (uncached; for guard rails)."""
    return _compute(user, today or timezone.localdate(), exclude_assignment=assignment_id)


def shared_organisation_ids(user: Any) -> list[Any]:
    """Organisations without an administrator of their own that the user's organisation looks
    after. The City Corporation runs the committees, so its administrators manage the Committee
    organisation's accounts as their own (X3.4, ADR-X34)."""
    if organisation_kind_of(user) != OrganisationKind.DSCC:
        return []
    rows = Organisation.objects.filter(kind=OrganisationKind.COMMITTEE)
    return list(rows.values_list("pk", flat=True))


def listed_role_kinds(user: Any) -> list[str]:
    """The kinds of role an organisation administrator sees: their own organisation's, and for
    the City Corporation the committee roles, which it grants but does not edit."""
    kind = organisation_kind_of(user)
    if kind is None:
        return []
    return [kind, RoleKind.COMMITTEE] if kind == OrganisationKind.DSCC else [kind]


def is_super_admin(user: Any) -> bool:
    return (
        UserRole.objects.filter(user=user, role__code=SUPER_ADMIN, role__is_active=True)
        .filter(_valid_today(timezone.localdate()))
        .exists()
    )


def fresh_access(user: Any) -> Access:
    """Uncached access of an active staff user (used inside transactions by guard rails)."""
    if getattr(user, "user_type", None) != UserType.STAFF or not getattr(user, "is_active", False):
        return EMPTY
    return _compute(user, timezone.localdate())


def valid_today_q(prefix: str = "") -> Q:
    """Filter for assignments whose period covers today (``prefix`` for related lookups)."""
    today = timezone.localdate()
    p = prefix
    return (Q(**{f"{p}valid_from__isnull": True}) | Q(**{f"{p}valid_from__lte": today})) & (
        Q(**{f"{p}valid_to__isnull": True}) | Q(**{f"{p}valid_to__gte": today})
    )


def assignment_status(assignment: UserRole, today: date | None = None) -> str:
    today = today or timezone.localdate()
    if not assignment.role.is_active:
        # X10.1: a deactivated (or retired, merged) role gives nothing, so its assignment is over
        return "ENDED"
    if assignment.valid_from and assignment.valid_from > today:
        return "FUTURE"
    if assignment.valid_to and assignment.valid_to < today:
        return "ENDED"
    return "ACTIVE"
