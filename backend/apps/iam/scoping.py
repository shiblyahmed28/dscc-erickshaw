"""Zone / ward / office scoping for querysets (AGENTS.md hard rule 3, docs/RBAC.md §6).

Scope narrows *data*, not features: a permission held under ``OP_ZONE=[Z3]`` applies only to
records of zone Z3. Out-of-scope rows are filtered out of the queryset, so an object outside the
scope is a 404, never a 403. Anything unmapped fails closed (empty queryset).
"""

from collections.abc import Iterable, Mapping
from typing import Any

from django.db.models import Q, QuerySet
from rest_framework import exceptions

from apps.core.permissions import permission_code_for

from .enums import ScopeType
from .selectors import effective_access


def validate_ids(scope_type: str, ids: Iterable[Any]) -> bool:
    """Do the ids exist for this scope type? Zones and wards exist from P1.3 on."""
    # TODO(P1.3): check op zones, wards and offices against their tables
    return True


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
        code = permission_code_for(self, self.request)  # type: ignore[attr-defined]
        if code is None:
            raise exceptions.PermissionDenied()
        return scope_queryset(
            qs,
            self.request.user,  # type: ignore[attr-defined]
            code,
            scope_field=self.scope_field,
            scope_paths=self.scope_paths,
        )
