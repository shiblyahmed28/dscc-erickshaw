"""Enforcement permissions (W10.1)."""

from rest_framework.permissions import BasePermission

from apps.iam import selectors as iam_selectors
from apps.iam.enums import ScopeType


class EnforcementPermission(BasePermission):
    """Division-scoped access: a police officer sees only their division's cases."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        # obj is an EnfCase: check POLICE_DIVISION scope
        access = iam_selectors.effective_access(request.user)
        for scope in access.scopes_for("case.manage"):
            if scope.type == ScopeType.POLICE_DIVISION and str(obj.police_division_id) in {
                str(i) for i in scope.ids
            }:
                return True
        return bool(iam_selectors.is_super_admin(request.user))
