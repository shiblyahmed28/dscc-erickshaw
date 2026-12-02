"""Zone / ward / office scoping for querysets (AGENTS.md hard rule 3, docs/RBAC.md §6).

Scope narrows *data*, not features: a permission held under ``OP_ZONE=[Z3]`` applies only to
records of zone Z3. Out-of-scope rows are filtered out of the queryset, so an object outside the
scope is a 404, never a 403. Anything unmapped fails closed (empty queryset).
"""

from collections.abc import Callable, Iterable, Mapping
from typing import Any

from django.db.models import Q, QuerySet
from rest_framework import exceptions

from apps.core.permissions import permission_codes_for

from .enums import ScopeType
from .selectors import effective_access
from .selectors import is_super_admin as selectors_is_super_admin

_validators: dict[str, Callable[[list[Any]], bool]] = {}


def register_scope_validator(scope_type: str, validator: Callable[[list[Any]], bool]) -> None:
    """Install the check that ids of a scope type exist (``geo`` registers OP_ZONE and WARD, so
    ``iam`` never imports ``geo``)."""
    _validators[scope_type] = validator


def validate_ids(scope_type: str, ids: Iterable[Any]) -> bool:
    """Do all ids exist (and are active) for this scope type? No validator installed: refuse."""
    unique = list({str(i) for i in ids})
    validator = _validators.get(scope_type)
    return bool(unique) and validator is not None and validator(unique)


def scope_queryset(
    qs: QuerySet[Any],
    user: Any,
    permission: str,
    *,
    scope_field: str | None = None,
    scope_paths: Mapping[str, str] | None = None,
) -> QuerySet[Any]:
    """Rows of ``qs`` the user may touch through ``permission``.

    ``scope_field`` is shorthand for ``{"OP_ZONE": scope_field}``; ``scope_paths`` maps scope types
    (``OP_ZONE``, ``WARD``, ``OFFICE``) to ORM lookups such as ``registration__op_zone_id``.
    """
    scopes = effective_access(user).scopes_for(permission)
    if not scopes:
        return qs.none()
    if any(s.type == ScopeType.ALL for s in scopes):
        return qs
    paths = dict(scope_paths or {})
    if scope_field and ScopeType.OP_ZONE not in paths:
        paths[ScopeType.OP_ZONE] = scope_field
    condition = Q()
    usable = False
    for scope in scopes:
        path = paths.get(scope.type)
        if path is None:  # no way to apply this scope to the model: contributes nothing
            continue
        condition |= Q(**{f"{path}__in": scope.ids})
        usable = True
    return qs.filter(condition) if usable else qs.none()


class ScopedQuerySetMixin:
    """Viewset mixin: filters ``get_queryset()`` by the scope of the permission the current action
    needs (``permission_map``). Put it before the DRF base class."""

    scope_field: str | None = None
    scope_paths: Mapping[str, str] | None = None

    def get_queryset(self) -> QuerySet[Any]:
        qs: QuerySet[Any] = super().get_queryset()  # type: ignore[misc]
        codes = permission_codes_for(self, self.request)  # type: ignore[attr-defined]
        if not codes:
            raise exceptions.PermissionDenied()
        user = self.request.user  # type: ignore[attr-defined]
        access = effective_access(user)
        held = [c for c in codes if access.has(c)] or list(codes[:1])
        result: QuerySet[Any] = qs.none()
        for code in held:  # several codes may grant the view: the user sees the union
            part = scope_queryset(
                qs, user, code, scope_field=self.scope_field, scope_paths=self.scope_paths
            )
            result = result | part
        return result


def own_organisation(qs: QuerySet[Any], user: Any, field: str = "organisation_id") -> QuerySet[Any]:
    """Administration views (W1.1): the super admin sees every organisation, any other
    administrator only their own. What is filtered out is a 404, never a 403."""
    if selectors_is_super_admin(user):
        return qs
    if getattr(user, "organisation_id", None) is None:
        return qs.none()
    return qs.filter(**{field: user.organisation_id})


def administration_queryset(
    qs: QuerySet[Any], user: Any, field: str = "organisation_id"
) -> QuerySet[Any]:
    """The accounts a user administers or sees in Administration: ``own_organisation``, and for
    the City Corporation the Committee organisation too (X3.4, ADR-X34)."""
    from .selectors import shared_organisation_ids

    own = own_organisation(qs, user, field)
    shared = shared_organisation_ids(user)
    if not shared or selectors_is_super_admin(user):
        return own
    return own | qs.filter(**{f"{field}__in": shared})


def organisation_queryset(
    qs: QuerySet[Any],
    user: Any,
    organisation_field: str,
    *,
    see_all_kinds: Iterable[str] = ("DSCC",),
) -> QuerySet[Any]:
    """Data owned by an organisation (a manufacturer's chassis lists, police tasks): the super
    admin and the organisations in ``see_all_kinds`` (DSCC oversees every organisation's data)
    see all of it, any other user only their own organisation's rows (W1.1)."""
    if getattr(user, "organisation_id", None) is None:
        return qs.none()
    if selectors_is_super_admin(user) or user.organisation.kind in set(see_all_kinds):
        return qs
    return qs.filter(**{organisation_field: user.organisation_id})
